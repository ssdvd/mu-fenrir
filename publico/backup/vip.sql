-- VIP, bônus inicial, chances da máquina do caos e os NPCs de reset e de PK. Roda junto com o preparo.sql, na mesma transação, depois do
-- pocoes.sql, que cria preparo.aplicado. O que mexe no que o painel edita entra uma vez só. Vale na próxima subida do jogo.
set client_min_messages = warning;

-- 1. Horas de MU Helper usadas no dia, por conta (publico/jogo/trava/HorasDoHelper.cs). O VIP em si é do OpenMU: data."AccountAttributeGrant".
create table if not exists vip.helper (
  conta uuid primary key references data."Account" ("Id") on delete cascade, dia date not null, segundos int not null check (segundos >= 0));
-- Abaixo de que porcentagem de vida ou de mana o VIP bebe poção sozinho (PocaoAutomatica.cs). Sem linha, vale 50; 0 é desligado.
create table if not exists vip.pocao (conta uuid primary key references data."Account" ("Id") on delete cascade, limite int not null check (limite between 0 and 90));

-- VIP dado pela equipe, pelo /darvip no jogo ou pela tela "Moedas" do painel. Dias negativos corrigem um engano. As regras de somar e de
-- avisar o jogo são as da venda (vip.somar, no preparo.sql).
create table if not exists vip.entregas (id bigint generated always as identity primary key, conta uuid not null, personagem text not null, dias int not null,
  ate timestamptz not null, motivo text not null, autor text not null, quando timestamptz not null default now());
create index if not exists entregas_da_conta on vip.entregas (conta, id desc);
create or replace function vip.dar(por text, c uuid, nome text, qtd int, porque text) returns text language plpgsql set search_path = pg_catalog as $$
declare fim timestamptz; begin
  if qtd is null or qtd = 0 or abs(qtd::bigint) > 366 then perform mercado.erro('Os dias vão de 1 a 366, ou com sinal de menos para tirar.'); end if;
  if btrim(coalesce(porque, '')) = '' then perform mercado.erro('Diga o motivo, por exemplo: vencedor do evento.'); end if;
  if exists (select from data."AccountAttributeGrant" where "AccountId" = c and "AttributeId" = '195474d6-59a2-4033-9c30-8628ecc0097e' and "ValidUntil" is null and "Value" >= 1) then
    perform mercado.erro(nome || ' já é VIP sem prazo.');
  end if;
  if qtd < 0 and not vip.ativo(c) then perform mercado.erro(nome || ' não é VIP.'); end if;
  perform vip.somar(c, qtd);
  select max("ValidUntil") into fim from data."AccountAttributeGrant" where "AccountId" = c and "AttributeId" = '195474d6-59a2-4033-9c30-8628ecc0097e';
  insert into vip.entregas (conta, personagem, dias, ate, motivo, autor) values (c, nome, qtd, fim, left(btrim(porque), 120), por);
  return nome || ': ' || to_char(qtd, 'FMSG999') || case when abs(qtd) = 1 then ' dia' else ' dias' end || ' de VIP. '
    || case when fim > now() then 'Vale até ' || to_char(fim at time zone 'America/Sao_Paulo', 'DD/MM/YYYY "às" HH24:MI') || '.' else 'O VIP acabou.' end;
end $$;
-- Pelo jogo, com o nome do personagem, e pelo painel, com a conta.
create or replace function vip.dar_personagem(por text, pers text, qtd int, porque text) returns text language plpgsql set search_path = pg_catalog as $$
declare c uuid; nome text; begin
  select "AccountId", "Name" into c, nome from data."Character" where lower("Name") = lower(pers);
  if c is null then perform mercado.erro('Personagem não encontrado: ' || coalesce(pers, '')); end if;
  return vip.dar(por, c, nome, qtd, porque);
end $$;
create or replace function vip.dar_conta(por text, u text, qtd int, porque text) returns text language plpgsql set search_path = pg_catalog as $$
declare c uuid; begin
  select "Id" into c from data."Account" where "LoginName" = u;
  if c is null then perform mercado.erro('Conta não encontrada: ' || coalesce(u, '')); end if;
  return vip.dar(por, c, coalesce(mercado.apelido(c), u), qtd, porque);
end $$;
create or replace function vip.registro(pers text) returns text language sql stable set search_path = pg_catalog as $$
  select coalesce(string_agg(to_char(quando at time zone 'America/Sao_Paulo', 'DD/MM HH24:MI') || ' ' || personagem || ' ' || to_char(dias, 'FMSG999')
    || ' dias, ' || motivo || ' (' || autor || ')', E'\n' order by id), 'Nenhum VIP dado pela equipe.')
  from (select * from vip.entregas where pers = '' or lower(personagem) = lower(pers) order by id desc limit 10) e $$;
revoke all on all functions in schema vip from public;

-- 2. O atributo com os pontos que o personagem tem além da tabela de resets (publico/jogo/trava/Reset.cs). O jogo cria a linha de cada
--    personagem na primeira entrada dele, junto com o bônus: ninguém recebe duas vezes, e nenhuma conta é mudada por aqui.
insert into config."AttributeDefinition" ("Id", "GameConfigurationId", "Designation", "Description")
select '7c0c1e52-54d3-4c0b-9e9e-4d5552505045', "Id", 'Pontos a mais no reset', 'Bônus inicial e pontos do VIP, devolvidos a cada reset.'
  from config."GameConfiguration" limit 1
on conflict ("Id") do nothing;

-- 3. Chances da máquina do caos para o jogador normal. Do +10 ao +15 é uma escada, 60, 55, 50, 45, 40 e 35: a sorte soma 10 e mais nada muda
--    (o excelente, o conjunto antigo, o encaixe e a opção de guardião tiravam pontos). As outras têm 10 a menos que as de fábrica. O que o
--    VIP soma está em MaquinaDoCaos.cs, e o que a janela do jogo mostra, no gerar-pacote.py (CHANCES e APRIMORAR): os três andam juntos.
--    "teto" é para as asas, em que a chance cresce com o valor dos itens. Só muda o que ainda está de fábrica.
select not exists (select from preparo.aplicado where lote = 'chances-1') as faltam_chances \gset
\if :faltam_chances
create temp table chance (numero int, npc int, teto boolean, de int, para int) on commit drop;
insert into chance values
  (3, 238, false, 60, 60), (4, 238, false, 60, 55), (22, 238, false, 55, 50), (23, 238, false, 55, 45), (49, 238, false, 50, 40), (50, 238, false, 50, 35), -- +10 a +15
  (5, 238, false, 70, 60), (6, 238, false, 90, 80),                              -- Dinorant e frutas
  (25, 238, false, 70, 60), (26, 238, false, 50, 40), (27, 238, false, 30, 20),  -- Fenrir, etapas 1 a 3
  (7, 238, true, 90, 80), (24, 238, true, 90, 80), (38, 238, true, 60, 50), (39, 238, true, 40, 30), -- asas nível 2, capa e asas nível 3
  (13, 226, false, 60, 50), (14, 226, false, 60, 50);                            -- cavalo e corvo
do $$ declare n int; begin
  update config."SimpleCraftingSettings" s
    set "SuccessPercent" = case when c.teto then s."SuccessPercent" else c.para end, "MaximumSuccessPercent" = case when c.teto then c.para else s."MaximumSuccessPercent" end
    from chance c join config."MonsterDefinition" m on m."Number" = c.npc join config."ItemCrafting" i on i."MonsterDefinitionId" = m."Id" and i."Number" = c.numero
    where s."Id" = i."SimpleCraftingSettingsId" and case when c.teto then s."MaximumSuccessPercent" else s."SuccessPercent" end = c.de;
  get diagnostics n = row_count;
  if n = 0 then raise exception 'vip: o jogo ainda não criou as combinações'; end if;
end $$;
update config."SimpleCraftingSettings" s set "SuccessPercentageAdditionForLuck" = 10, "SuccessPercentageAdditionForExcellentItem" = 0,
    "SuccessPercentageAdditionForAncientItem" = 0, "SuccessPercentageAdditionForSocketItem" = 0, "SuccessPercentageAdditionForGuardianItem" = 0
  from config."ItemCrafting" i join config."MonsterDefinition" m on m."Id" = i."MonsterDefinitionId" and m."Number" = 238
  where s."Id" = i."SimpleCraftingSettingsId" and i."Number" in (3, 4, 22, 23, 49, 50);
insert into preparo.aplicado (lote) values ('chances-1');
\endif

-- 4. Leo, do reset, também em Devias, Noria e Elvenland, e o Confessor, que limpa PK por Zen (publico/jogo/trava/Confessor.cs), nas quatro
--    cidades. O Confessor é o monstro 372, que o jogo não usava; no cliente, a aparência dele e o Leo fora de Lorencia vêm do
--    Monsters.json (npcs_novos() em launcher/gerar-pacote.py).
select not exists (select from preparo.aplicado where lote = 'npcs-de-reset-e-pk') as faltam_npcs \gset
\if :faltam_npcs
do $$ begin
  if (select count(*) from config."GameMapDefinition" where "Number" in (0, 2, 3, 51)) < 4 or (select count(*) from config."MonsterDefinition" where "Number" in (371, 372)) < 2 then
    raise exception 'vip: falta uma cidade, o Leo ou o monstro 372 no banco';
  end if;
end $$;
update config."MonsterDefinition" set "Designation" = 'Confessor' where "Number" = 372;
insert into config."MonsterSpawnArea" ("Id", "MonsterDefinitionId", "GameMapId", "X1", "Y1", "X2", "Y2", "Direction", "Quantity", "SpawnTrigger", "WaveNumber")
select ('f3e41701-0004-4000-8000-' || lpad((p.npc * 1000 + p.mapa)::text, 12, '0'))::uuid, n."Id", m."Id", p.x, p.y, p.x, p.y, 3, 1, 0, 0
from (values
  (372, 0, 133, 126),                      -- Lorencia, ao lado do Leo que já existe
  (371, 2, 214, 58), (372, 2, 218, 58),    -- Devias
  (371, 3, 176, 103), (372, 3, 170, 104),  -- Noria
  (371, 51, 48, 222), (372, 51, 52, 222)   -- Elvenland
) p(npc, mapa, x, y)
join config."GameMapDefinition" m on m."Number" = p.mapa and m."Discriminator" = 0
join config."MonsterDefinition" n on n."Number" = p.npc;
insert into preparo.aplicado (lote) values ('npcs-de-reset-e-pk');
\endif

-- Pontos Goblin só para quem está caçando (publico/jogo/trava/PontosPorCaca.cs). O do OpenMU, que conta o tempo parado, fica sempre desligado: o
-- loja.sql o liga a cada catálogo novo, e este arquivo roda depois dele. A nossa linha só entra se faltar. Vale na próxima subida do jogo.
update config."PlugInConfiguration" set "IsActive" = false where "TypeId" = '29a6d015-a94b-4f96-a638-6134ddc9ed0c' and "IsActive";
insert into config."PlugInConfiguration" ("Id", "GameConfigurationId", "TypeId", "IsActive", "ExternalAssemblyName", "CustomConfiguration")
select '7c0c1e52-54d3-4c0b-9e9e-474f424c494e', "Id", '7c0c1e52-54d3-4c0b-9e9e-474f424c494e', true, 'Fenrir.Trava.dll', '{"Pontos": 100, "Minutos": 60, "SemMatar": 5}'
  from config."GameConfiguration" where not exists (select from config."PlugInConfiguration" where "TypeId" = '7c0c1e52-54d3-4c0b-9e9e-474f424c494e') limit 1;

-- Full e duas opções no excelente que cai de monstro (publico/jogo/trava/ExcelenteDaCaca.cs), com as chances das caixas. Só entra se faltar.
insert into config."PlugInConfiguration" ("Id", "GameConfigurationId", "TypeId", "IsActive", "ExternalAssemblyName", "CustomConfiguration")
select '7c0c1e52-54d3-4c0b-9e9e-455843414341', "Id", '7c0c1e52-54d3-4c0b-9e9e-455843414341', true, 'Fenrir.Trava.dll', '{"Full": 2, "DuasOpcoes": 5}'
  from config."GameConfiguration" where not exists (select from config."PlugInConfiguration" where "TypeId" = '7c0c1e52-54d3-4c0b-9e9e-455843414341') limit 1;

-- Quem fica parado sai do jogo (publico/jogo/trava/Inatividade.cs): a linha põe os minutos no painel. Só entra se faltar.
insert into config."PlugInConfiguration" ("Id", "GameConfigurationId", "TypeId", "IsActive", "ExternalAssemblyName", "CustomConfiguration")
select '7c0c1e52-54d3-4c0b-9e9e-494e41544956', "Id", '7c0c1e52-54d3-4c0b-9e9e-494e41544956', true, 'Fenrir.Trava.dll', '{"Minutos": 15, "Aviso": 2}'
  from config."GameConfiguration" where not exists (select from config."PlugInConfiguration" where "TypeId" = '7c0c1e52-54d3-4c0b-9e9e-494e41544956') limit 1;
