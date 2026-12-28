-- Rankings da semana: resets, PK, Herói e monstros de evento, com prêmio para os 3 primeiros de cada um. Roda depois do loja.sql, na mesma transação.
-- Quem conta e quem entrega é o jogo (publico/jogo/trava/RankingSemanal.cs); aqui ficam os pontos, a ordem, o fechamento e o que o site mostra.
-- A semana vai de segunda, 00:00, a domingo, 23:59, em Brasília, e é guardada pela data da segunda.
set client_min_messages = warning;
create schema if not exists ranking;
revoke all on schema ranking from public;

create table if not exists ranking.pontos (
  semana date not null, tipo text not null check (tipo in ('reset', 'pk', 'heroi', 'evento')), personagem uuid not null,
  pontos int not null check (pontos > 0), ultimo timestamptz not null, primary key (semana, tipo, personagem));
-- Quem uma conta já derrubou no dia: a mesma vítima vale uma vez. É por conta, para trocar de personagem não render de novo.
create table if not exists ranking.abates (
  dia date not null, tipo text not null, matador uuid not null, vitima uuid not null, primary key (dia, tipo, matador, vitima));
create table if not exists ranking.semanas (semana date primary key, fechada timestamptz not null default now());
-- Os Pontos Goblin moram na conta, que o jogo tem na memória: só ele pode somar, com o jogador dentro. "recebido" é quando isso aconteceu.
create table if not exists ranking.premios (
  semana date not null, tipo text not null, lugar int not null check (lugar between 1 and 3), conta uuid not null, personagem uuid not null, nome text not null,
  pontos int not null, goblin int not null, coins int not null, recebido timestamptz, primary key (semana, tipo, lugar));
create index if not exists premios_por_receber on ranking.premios (conta) where recebido is null;
delete from ranking.abates where dia < now() - interval '15 days';

create or replace function ranking.semana(quando timestamptz) returns date language sql stable set search_path = pg_catalog as $$
  select date_trunc('week', quando at time zone 'America/Sao_Paulo')::date $$;

-- Os prêmios ficam no painel do OpenMU, na linha do plugin. Só entra se faltar: o que for mudado lá fica.
insert into config."PlugInConfiguration" ("Id", "GameConfigurationId", "TypeId", "IsActive", "ExternalAssemblyName", "CustomConfiguration")
select '7c0c1e52-54d3-4c0b-9e9e-52414e4b0001', "Id", '7c0c1e52-54d3-4c0b-9e9e-52414e4b0001', true, 'Fenrir.Trava.dll',
    '{"Goblin1": 5000, "Goblin2": 3000, "Goblin3": 1500, "Coins1": 0, "Coins2": 0, "Coins3": 0}'
  from config."GameConfiguration" where not exists (select from config."PlugInConfiguration" where "TypeId" = '7c0c1e52-54d3-4c0b-9e9e-52414e4b0001') limit 1;
create or replace view ranking.tabela_de_premios as
select l lugar, greatest(coalesce((c.j ->> ('Goblin' || l))::int, 0), 0) goblin, least(greatest(coalesce((c.j ->> ('Coins' || l))::int, 0), 0), 10000) coins
from (select "CustomConfiguration"::jsonb j from config."PlugInConfiguration" where "TypeId" = '7c0c1e52-54d3-4c0b-9e9e-52414e4b0001') c cross join generate_series(1, 3) l;

-- Soma de uma vez o que o jogo juntou nos últimos segundos.
create or replace function ranking.somar(tipos text[], personagens uuid[], quantos int[]) returns void language sql set search_path = pg_catalog as $$
  insert into ranking.pontos (semana, tipo, personagem, pontos, ultimo)
  select ranking.semana(now()), t, p, sum(q)::int, now() from unnest(tipos, personagens, quantos) x(t, p, q) group by t, p
  on conflict (semana, tipo, personagem) do update set pontos = pontos.pontos + excluded.pontos, ultimo = excluded.ultimo $$;

-- Uma morte entre jogadores. Devolve se valeu.
create or replace function ranking.abate(t text, matador uuid, conta_matador uuid, conta_vitima uuid) returns boolean language plpgsql set search_path = pg_catalog as $$ begin
  insert into ranking.abates values ((now() at time zone 'America/Sao_Paulo')::date, t, conta_matador, conta_vitima) on conflict do nothing;
  if not found then return false; end if;
  perform ranking.somar(array[t], array[matador], array[1]);
  return true;
end $$;

-- A ordem de cada semana. Só o melhor personagem de cada conta entra, sem a equipe e sem quem está bloqueado. No empate, vale quem chegou antes.
create or replace view ranking.placar as
select semana, tipo, row_number() over (partition by semana, tipo order by pontos desc, ultimo, nome)::int lugar, conta, personagem, nome, classe, guilda, pontos
from (
  select distinct on (p.semana, p.tipo, a."Id") p.semana, p.tipo, a."Id" conta, c."Id" personagem, c."Name" nome, split_part(cc."Name", '||', 1) classe,
    g."Name" guilda, p.pontos, p.ultimo
  from ranking.pontos p
  join data."Character" c on c."Id" = p.personagem and c."CharacterStatus" = 0
  join data."Account" a on a."Id" = c."AccountId" and a."State" = 0
  join config."CharacterClass" cc on cc."Id" = c."CharacterClassId"
  left join guild."GuildMember" gm on gm."Id" = c."Id"
  left join guild."Guild" g on g."Id" = gm."GuildId"
  order by p.semana, p.tipo, a."Id", p.pontos desc, p.ultimo) melhores;

-- Fecha as semanas que já acabaram e ainda não fecharam, tenha o servidor ficado no ar na virada ou não. Espera 5 minutos: o jogo grava os
-- últimos pontos em segundos. As Fenrir Coins entram na hora. Devolve só o que fechou agora, para o jogo anunciar.
create or replace function ranking.fechar(agora timestamptz default now()) returns setof ranking.premios language plpgsql set search_path = pg_catalog as $$
declare s date; r record; begin
  perform pg_advisory_xact_lock(hashtextextended('ranking.fechar', 0)); -- Odin e Thor perguntam ao mesmo tempo
  for s in select distinct p.semana from ranking.pontos p where p.semana < ranking.semana(agora - interval '5 minutes')
      and not exists (select from ranking.semanas f where f.semana = p.semana) order by 1 loop
    insert into ranking.semanas (semana) values (s);
    for r in insert into ranking.premios (semana, tipo, lugar, conta, personagem, nome, pontos, goblin, coins)
        select p.semana, p.tipo, p.lugar, p.conta, p.personagem, p.nome, p.pontos, t.goblin, t.coins
        from ranking.placar p join ranking.tabela_de_premios t on t.lugar = p.lugar where p.semana = s returning * loop
      if r.coins > 0 then
        perform mercado.premiar('Ranking', (select a."LoginName" from data."Account" a where a."Id" = r.conta), r.nome, r.coins, r.lugar || 'º no ranking da semana');
      end if;
    end loop;
    return query select * from ranking.premios p where p.semana = s order by p.tipo, p.lugar;
  end loop;
end $$;

-- Marca como recebidos e devolve os prêmios da conta. Cada um sai daqui uma vez só.
create or replace function ranking.receber(c uuid) returns setof ranking.premios language sql set search_path = pg_catalog as $$
  update ranking.premios set recebido = now() where conta = c and recebido is null returning * $$;
revoke all on all functions in schema ranking from public;

-- ---------- o que o site pode ler ----------
create or replace view site.semana as
select tipo, lugar, nome, classe, guilda, pontos from ranking.placar where semana = ranking.semana(now()) and lugar <= 50;
create or replace view site.semana_vencedores as
select tipo, lugar, nome, pontos, goblin, coins, semana from ranking.premios where semana = (select max(semana) from ranking.semanas);
create or replace view site.semana_premios as
select lugar, goblin, coins, (ranking.semana(now()) + 7)::timestamp at time zone 'America/Sao_Paulo' fim from ranking.tabela_de_premios;
grant select on site.semana, site.semana_vencedores, site.semana_premios to site;
-- A visão lê as tabelas com os direitos do dono, mas chama a função com os de quem consulta.
grant execute on function ranking.semana(timestamptz) to site;
