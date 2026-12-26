-- Mercado do site: itens entre jogadores, pagos em Joia da Bênção, Joia da Alma e Fenrir Coins. Idempotente, roda logo depois do preparo.sql.
-- Um item nunca é copiado: a mesma linha de data."Item" troca de depósito (baú do jogo, custódia do mercado, custódia de quem comprou).
--   mercado.*       tabelas e funções internas. mercado.mover mexe no baú do jogo e só pode rodar com a conta fora do jogo:
--                   quem chama é o plugin do servidor (publico/jogo/mercado), que segura o login da conta enquanto isso.
--   site.mercado_*  o que o usuário de banco do site pode chamar. Nada aqui toca no baú, então vale com o jogador online.
set client_min_messages = warning;
create schema if not exists mercado;
revoke all on schema mercado from public;

create table if not exists mercado.contas (
  conta uuid primary key,
  deposito uuid not null unique,  -- data."ItemStorage" da custódia
  bencao int not null default 0 check (bencao >= 0),
  alma int not null default 0 check (alma >= 0),
  coins int not null default 0 check (coins >= 0));
create table if not exists mercado.anuncios (
  id bigint generated always as identity primary key,
  vendedor uuid not null, vendedor_nome text not null, item uuid not null, dados jsonb not null,
  bencao int not null check (bencao between 0 and 10000), alma int not null check (alma between 0 and 10000),
  coins int not null check (coins between 0 and 1000000), check (bencao + alma + coins > 0),
  estado text not null default 'aberto' check (estado in ('aberto', 'vendido', 'cancelado')),
  criado timestamptz not null default now(), fechado timestamptz, comprador uuid, comprador_nome text);
create unique index if not exists anuncio_aberto_por_item on mercado.anuncios (item) where estado = 'aberto';
create index if not exists anuncios_do_vendedor on mercado.anuncios (vendedor, id desc);
-- Todo saldo que muda deixa uma linha aqui, na mesma transação. A soma do extrato é sempre igual ao saldo.
create table if not exists mercado.extrato (
  id bigint generated always as identity primary key, quando timestamptz not null default now(),
  conta uuid not null, tipo text not null, bencao int not null default 0, alma int not null default 0, coins int not null default 0,
  anuncio bigint, detalhe text, autor text, personagem text);
create index if not exists extrato_da_conta on mercado.extrato (conta, id desc);

create or replace function mercado.erro(texto text) returns void language plpgsql as
$$ begin raise exception using errcode = 'P0001', message = texto; end $$;

-- Quem usa o mercado: conta normal. Cria a custódia na primeira vez e trava a linha até o fim da transação.
create or replace function mercado.abrir(u text) returns mercado.contas language plpgsql set search_path = pg_catalog as $$
declare a data."Account"; r mercado.contas; novo uuid; begin
  select * into a from data."Account" where "LoginName" = u;
  if a."Id" is null then perform mercado.erro('Conta não encontrada.'); end if;
  -- Itens criados por comando da equipe não podem virar mercadoria.
  if a."State" in (2, 3) then perform mercado.erro('Contas da equipe não compram nem vendem no mercado.'); end if;
  if a."State" <> 0 then perform mercado.erro('Esta conta está bloqueada.'); end if;
  select * into r from mercado.contas where conta = a."Id" for update;
  if r.conta is null then
    perform pg_advisory_xact_lock(hashtextextended(a."Id"::text, 0));
    select * into r from mercado.contas where conta = a."Id" for update;
    if r.conta is null then
      novo := gen_random_uuid();
      insert into data."ItemStorage" ("Id", "Money") values (novo, 0);
      insert into mercado.contas (conta, deposito) values (a."Id", novo) returning * into r;
    end if;
  end if;
  return r;
end $$;

-- O nome que aparece para os outros é o do personagem mais forte, nunca o usuário da conta.
create or replace function mercado.apelido(c uuid) returns text language sql stable set search_path = pg_catalog as $$
  select p.nome from site.personagens_todos p join data."Account" a on a."LoginName" = p.usuario
  where a."Id" = c order by p.resets desc, p.nivel desc, p.master desc, p.nome limit 1 $$;

create or replace function mercado.lancar(c uuid, t text, b int, a int, f int, an bigint, d text, por text, pers text) returns void
language plpgsql set search_path = pg_catalog as $$ begin
  if b = 0 and a = 0 and f = 0 then return; end if;
  update mercado.contas set bencao = bencao + b, alma = alma + a, coins = coins + f where conta = c;
  insert into mercado.extrato (conta, tipo, bencao, alma, coins, anuncio, detalhe, autor, personagem) values (c, t, b, a, f, an, d, por, pers);
end $$;

-- Quantas joias um item vale no banco: soltas valem 1, os pacotes 10, 20 ou 30, conforme o nível.
create or replace function mercado.joias(grupo int, numero int, nivel int, out bencao int, out alma int) language sql immutable as $$
  select case when grupo = 14 and numero = 13 then 1 when grupo = 12 and numero = 30 then 10 * (nivel + 1) else 0 end,
         case when grupo = 14 and numero = 14 then 1 when grupo = 12 and numero = 31 then 10 * (nivel + 1) else 0 end $$;

create or replace function mercado.descrever(i uuid) returns jsonb language sql stable set search_path = pg_catalog as $$
  with o as (
    select split_part(t."Name", '||', 1) tipo, split_part(od."Name", '||', 1) grupo, x."Number" n,
      split_part(att."Designation", '||', 1) efeito, v."Value" valor
    from data."ItemOptionLink" l join config."IncreasableItemOption" x on x."Id" = l."ItemOptionId"
    join config."ItemOptionType" t on t."Id" = x."OptionTypeId" left join config."ItemOptionDefinition" od on od."Id" = x."ItemOptionDefinitionId"
    left join config."PowerUpDefinition" p on p."Id" = x."PowerUpDefinitionId" left join config."AttributeDefinition" att on att."Id" = p."TargetAttributeId"
    left join config."ItemOptionOfLevel" ol on ol."IncreasableItemOptionId" = x."Id" and ol."Level" = l."Level"
    left join config."PowerUpDefinition" p2 on p2."Id" = ol."PowerUpDefinitionId" left join config."PowerUpDefinitionValue" v on v."Id" = coalesce(p2."BoostId", p."BoostId")
    where l."ItemId" = i)
  select jsonb_build_object(
    'nome', split_part(d."Name", '||', 1), 'grupo', d."Group", 'numero', d."Number", 'nivel', it."Level",
    'categoria', case when s.lugar = 'Wings' then 'asa' when d."Group" <= 5 then 'arma' when d."Group" = 6 then 'escudo' when d."Group" = 7 then 'elmo'
      when d."Group" = 8 then 'armadura' when d."Group" = 9 then 'calca' when d."Group" = 10 then 'luva' when d."Group" = 11 then 'bota'
      when s.lugar in ('Ring', 'Pendant') then 'anel' when s.lugar in ('Pet', 'Right Hand') then 'montaria' else 'outro' end,
    'pacote', case when exists (select from config."JewelMix" m where m."MixedJewelId" = d."Id") then 10 * (it."Level" + 1) end,
    'quantidade', case when d."ItemSlotId" is null and d."Durability" > 1 and it."Durability" > 1 then it."Durability"::int end,
    'habilidade', it."HasSkill", 'sorte', exists (select from o where tipo like 'Luck%'),
    'adicional', (select case when valor < 1 then '+' || round(valor * 100) || '% de vida' else '+' || valor end from o where tipo = 'Option' and valor is not null limit 1),
    'excelentes', (select coalesce(jsonb_agg(case when grupo like '%Defense%'
        then (array['Mais Zen dos monstros', 'Mais taxa de defesa', 'Reflete dano', 'Reduz o dano recebido', 'Mais mana máxima', 'Mais vida máxima'])[n]
        else (array['Mana ao matar monstro', 'Vida ao matar monstro', 'Mais velocidade de ataque', 'Mais dano em porcentagem', 'Mais dano por nível', 'Chance de dano excelente'])[n] end
      order by n desc), '[]') from o where tipo = 'Excellent Option'),
    'asa', (select coalesce(jsonb_agg(case efeito when 'Maximum Health' then 'Mais vida máxima' when 'Maximum Mana' then 'Mais mana máxima'
        when 'Defense Ignore Chance' then 'Ignora a defesa' when 'Chance to fully reflect damage when getting hit' then 'Devolve o dano'
        when 'Chance to fully recover health when getting hit' then 'Recupera a vida' when 'Chance to fully recover mana when getting hit' then 'Recupera a mana'
        when 'Total Leadership' then 'Mais comando' else efeito end order by n), '[]') from o where tipo = 'Wing Option'),
    'conjunto', (select split_part(g."Name", '||', 1) from data."ItemItemOfItemSet" j join config."ItemOfItemSet" k on k."Id" = j."ItemOfItemSetId"
      join config."ItemSetGroup" g on g."Id" = k."ItemSetGroupId" where j."ItemId" = i and k."AncientSetDiscriminator" > 0 limit 1),
    'harmonia', exists (select from o where tipo = 'Jewel of Harmony Option'), 'guardiao', exists (select from o where tipo = 'Guardian Option'),
    'fenrir', (select case tipo when 'Black Fenrir Option' then 'preto' when 'Blue Fenrir Option' then 'azul' else 'dourado' end from o where tipo like '% Fenrir Option' limit 1),
    'sockets', it."SocketCount", 'sockets_usados', (select count(*) from o where tipo = 'Socket Option'))
  from data."Item" it join config."ItemDefinition" d on d."Id" = it."DefinitionId"
  left join lateral (select split_part(z."Description", '||', 1) lugar from config."ItemSlotType" z where z."Id" = d."ItemSlotId") s on true
  where it."Id" = i $$;

-- Por que um item não pode ser vendido, ou nulo se pode.
create or replace function mercado.recusa(i uuid) returns text language sql stable set search_path = pg_catalog as $$
  select case when d."IsBoundToCharacter" or d."IsQuestItem" or not d."IsTradable" or not d."IsStorable" or not d."IsPersonalStoreSellable"
    then 'Este item não pode ser vendido.' when j.bencao + j.alma > 0 then 'Joias da Bênção e da Alma vão para o banco, não para a vitrine.' end
  from data."Item" it join config."ItemDefinition" d on d."Id" = it."DefinitionId"
  cross join lateral mercado.joias(d."Group", d."Number", it."Level") j where it."Id" = i $$;

-- Primeira casa livre do baú (8 colunas, um ou dois blocos de 15 linhas) para um item de l x a.
create or replace function mercado.casa(bau uuid, extenso boolean, l int, a int) returns int language plpgsql set search_path = pg_catalog as $$
declare ocupadas boolean[] := array_fill(false, array[240]); r record; ok boolean; begin
  for r in select i."ItemSlot" s, d."Width" larg, d."Height" alt from data."Item" i join config."ItemDefinition" d on d."Id" = i."DefinitionId" where i."ItemStorageId" = bau loop
    for y in 0..r.alt - 1 loop for x in 0..r.larg - 1 loop
      if r.s + y * 8 + x < 240 then ocupadas[r.s + y * 8 + x + 1] := true; end if;
    end loop; end loop;
  end loop;
  for bloco in 0..case when extenso then 1 else 0 end loop
    for lin in 0..15 - a loop for col in 0..8 - l loop
      ok := true;
      for y in 0..a - 1 loop for x in 0..l - 1 loop
        ok := ok and not ocupadas[(bloco * 15 + lin + y) * 8 + col + x + 1];
      end loop; end loop;
      if ok then return (bloco * 15 + lin) * 8 + col; end if;
    end loop; end loop;
  end loop;
  perform mercado.erro('Não há espaço no baú do jogo. Libere espaço e tente de novo.');
end $$;

create or replace function mercado.anunciar(c mercado.contas, i uuid, b int, a int, f int) returns bigint language plpgsql set search_path = pg_catalog as $$
declare nome text; motivo text; r bigint; begin
  if b is null or a is null or f is null or b not between 0 and 10000 or a not between 0 and 10000 or f not between 0 and 1000000 or b + a + f = 0 then
    perform mercado.erro('Confira o preço: use pelo menos uma moeda, até 10.000 de cada joia.');
  end if;
  if not exists (select from data."Item" where "Id" = i and "ItemStorageId" = c.deposito) then perform mercado.erro('Este item não está mais guardado no site.'); end if;
  if exists (select from mercado.anuncios where item = i and estado = 'aberto') then perform mercado.erro('Este item já está à venda.'); end if;
  -- Quem já tinha mais que o limite, ou deixou de ser VIP, fica com os anúncios que abriu: só não abre outros.
  if (select count(*) from mercado.anuncios where vendedor = c.conta and estado = 'aberto') >= (case when vip.ativo(c.conta) then 20 else 10 end) then
    perform mercado.erro('O limite é de 10 itens à venda por conta, ou 20 com VIP.');
  end if;
  motivo := mercado.recusa(i);
  if motivo is not null then perform mercado.erro(motivo); end if;
  nome := mercado.apelido(c.conta);
  if nome is null then perform mercado.erro('Crie um personagem no jogo antes de vender.'); end if;
  insert into mercado.anuncios (vendedor, vendedor_nome, item, dados, bencao, alma, coins) values (c.conta, nome, i, mercado.descrever(i), b, a, f) returning id into r;
  return r;
end $$;

-- Tudo que mexe no baú do jogo. Só o plugin do servidor chama, com o login da conta travado.
create or replace function mercado.mover(operacao text, u text, dados jsonb) returns jsonb language plpgsql set search_path = pg_catalog as $$
declare c mercado.contas; a data."Account"; it record; ids uuid[]; b int := 0; al int := 0; n int := 0; falta int; peso int; def config."ItemDefinition"; motivo text;
begin
  c := mercado.abrir(u);
  select * into a from data."Account" where "Id" = c.conta;
  if a."VaultId" is null then
    a."VaultId" := gen_random_uuid();
    insert into data."ItemStorage" ("Id", "Money") values (a."VaultId", 0);
    update data."Account" set "VaultId" = a."VaultId" where "Id" = a."Id";
  end if;

  if operacao in ('guardar', 'vender') then
    -- Quem trancou o baú no jogo com senha precisa dela aqui também.
    if btrim(a."VaultPassword") <> '' and a."VaultPassword" is distinct from dados ->> 'pin' then
      perform mercado.erro('O baú tem senha no jogo. Confira a senha do baú.');
    end if;
    ids := case operacao when 'vender' then array[(dados ->> 'item')::uuid] else array(select distinct x::uuid from jsonb_array_elements_text(dados -> 'itens') x) end;
    for it in select i."Id" id, i."Level" nivel, d."Group" g, d."Number" num from data."Item" i join config."ItemDefinition" d on d."Id" = i."DefinitionId"
        where i."ItemStorageId" = a."VaultId" and i."Id" = any(ids) for update of i loop
      n := n + 1;
      select b + j.bencao, al + j.alma, j.bencao + j.alma into b, al, peso from mercado.joias(it.g, it.num, it.nivel) j;
      if peso > 0 and operacao = 'guardar' then
        delete from data."Item" where "Id" = it.id;
      else
        motivo := mercado.recusa(it.id);
        if motivo is not null then perform mercado.erro(motivo); end if;
        update data."Item" set "ItemStorageId" = c.deposito, "ItemSlot" = 0, "StorePrice" = null, "StorePriceCoinType" = null, "StorePriceItemDefinitionId" = null where "Id" = it.id;
      end if;
    end loop;
    if n = 0 or n <> cardinality(ids) then perform mercado.erro('O baú mudou. Atualize a página e escolha de novo.'); end if;
    perform mercado.lancar(c.conta, 'deposito', b, al, 0, null, null, null, null);
    if operacao = 'vender' then
      return jsonb_build_object('anuncio', mercado.anunciar(c, ids[1], (dados ->> 'bencao')::int, (dados ->> 'alma')::int, (dados ->> 'coins')::int));
    end if;
    return jsonb_build_object('itens', n, 'bencao', b, 'alma', al);

  elsif operacao = 'sacar_item' then
    select i."Id" id, d."Width" larg, d."Height" alt into it from data."Item" i join config."ItemDefinition" d on d."Id" = i."DefinitionId"
      where i."Id" = (dados ->> 'item')::uuid and i."ItemStorageId" = c.deposito for update of i;
    if it.id is null then perform mercado.erro('Este item não está mais guardado no site.'); end if;
    if exists (select from mercado.anuncios where item = it.id and estado = 'aberto') then perform mercado.erro('Tire o item da venda antes de levar para o jogo.'); end if;
    update data."Item" set "ItemSlot" = mercado.casa(a."VaultId", a."IsVaultExtended", it.larg, it.alt), "ItemStorageId" = a."VaultId" where "Id" = it.id;
    return jsonb_build_object('itens', 1);

  elsif operacao = 'sacar_joias' then
    b := (dados ->> 'bencao')::int; al := (dados ->> 'alma')::int;
    if b is null or al is null or b < 0 or al < 0 or b + al = 0 then perform mercado.erro('Diga quantas joias quer sacar.'); end if;
    if b > c.bencao or al > c.alma then perform mercado.erro('Você não tem essa quantidade no banco.'); end if;
    perform mercado.lancar(c.conta, 'saque', -b, -al, 0, null, null, null, null);
    -- Pacotes de 30, 20 e 10 primeiro, soltas no fim: ocupam o mínimo de casas.
    for t in 0..1 loop
      falta := case t when 0 then b else al end;
      while falta > 0 loop
        peso := case when falta >= 30 then 30 when falta >= 20 then 20 when falta >= 10 then 10 else 1 end;
        select * into strict def from config."ItemDefinition" where "Group" = case peso when 1 then 14 else 12 end and "Number" = case peso when 1 then 13 else 30 end + t;
        insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
          values (gen_random_uuid(), a."VaultId", def."Id", mercado.casa(a."VaultId", a."IsVaultExtended", def."Width", def."Height"), def."Durability",
            case peso when 1 then 0 else peso / 10 - 1 end, false, 0, 0);
        falta := falta - peso;
      end loop;
    end loop;
    return jsonb_build_object('bencao', b, 'alma', al);
  end if;
  perform mercado.erro('Operação desconhecida.');
end $$;

-- Fenrir Coins entregues pela equipe, pelo comando /coins no jogo. Quantidade negativa corrige um engano.
create or replace function mercado.premiar(por text, u text, nome text, qtd int, motivo text) returns int language plpgsql set search_path = pg_catalog as $$
declare c mercado.contas; begin
  if qtd is null or qtd = 0 or abs(qtd::bigint) > 10000 then perform mercado.erro('A quantidade vai de 1 a 10.000. Cada Fenrir Coin vale R$ 1.'); end if;
  if btrim(coalesce(motivo, '')) = '' then perform mercado.erro('Diga o motivo, por exemplo: vencedor do evento.'); end if;
  c := mercado.abrir(u);
  if c.coins + qtd < 0 then perform mercado.erro(nome || ' só tem ' || c.coins || ' Fenrir Coins.'); end if;
  perform mercado.lancar(c.conta, 'premio', 0, 0, qtd, null, left(btrim(motivo), 120), por, nome);
  return c.coins + qtd;
end $$;

-- Pelo jogo (/coins), com o nome do personagem.
create or replace function mercado.entregar(por text, pers text, qtd int, motivo text) returns text language plpgsql set search_path = pg_catalog as $$
declare u text; nome text; begin
  select a."LoginName", p."Name" into u, nome from data."Character" p join data."Account" a on a."Id" = p."AccountId" where lower(p."Name") = lower(pers);
  if u is null then perform mercado.erro('Personagem não encontrado: ' || coalesce(pers, '')); end if;
  perform mercado.premiar(por, u, nome, qtd, motivo);
  return nome;
end $$;

-- Pela tela "Moedas" do painel do OpenMU, com a conta. Devolve o saldo novo. Conta sem personagem aparece no registro pelo usuário.
create or replace function mercado.entregar_conta(por text, u text, qtd int, motivo text) returns int language sql set search_path = pg_catalog as $$
  select mercado.premiar(por, u, coalesce((select mercado.apelido(a."Id") from data."Account" a where a."LoginName" = u), u), qtd, motivo) $$;

-- As últimas entregas, uma por linha, para o comando /coinsregistro. Sem personagem, as de todos.
create or replace function mercado.registro(pers text) returns text language sql stable set search_path = pg_catalog as $$
  select coalesce(string_agg(to_char(quando at time zone 'America/Sao_Paulo', 'DD/MM HH24:MI') || ' ' || personagem || ' ' || to_char(coins, 'FMSG999999')
    || ', ' || detalhe || ' (' || autor || ')', E'\n' order by id), 'Nenhuma entrega de Fenrir Coins.')
  from (select * from mercado.extrato where tipo = 'premio' and (pers = '' or lower(personagem) = lower(pers)) order by id desc limit 10) e $$;

-- ---------- o que o site pode chamar ----------
create or replace function site.mercado_vitrine() returns table (id bigint, vendedor text, dados jsonb, bencao int, alma int, coins int, criado timestamptz)
language sql stable security definer set search_path = pg_catalog as $$
  select a.id, a.vendedor_nome, a.dados, a.bencao, a.alma, a.coins, a.criado from mercado.anuncios a
  join data."Account" c on c."Id" = a.vendedor and c."State" = 0 where a.estado = 'aberto' order by a.id desc limit 1000 $$;

create or replace function site.mercado_resumo() returns table (vendidos int, novos int) language sql stable security definer set search_path = pg_catalog as $$
  select (select count(*)::int from mercado.anuncios where estado = 'vendido' and fechado > now() - interval '1 day'),
         (select count(*)::int from mercado.anuncios where criado > now() - interval '1 day') $$;

create or replace function site.mercado_carteira(u text) returns table (bencao int, alma int, coins int, tem_pin boolean)
language sql stable security definer set search_path = pg_catalog as $$
  select coalesce(m.bencao, 0), coalesce(m.alma, 0), coalesce(m.coins, 0), btrim(a."VaultPassword") <> ''
  from data."Account" a left join mercado.contas m on m.conta = a."Id" where a."LoginName" = u $$;

-- Os itens da conta: no baú do jogo (como estava na última vez que o jogo salvou), guardados no site ou à venda.
create or replace function site.mercado_itens(u text) returns table (id uuid, lugar text, dados jsonb, bencao int, alma int, recusa text)
language sql stable security definer set search_path = pg_catalog as $$
  select i."Id", case when i."ItemStorageId" = a."VaultId" then 'bau' when n.id is not null then 'venda' else 'guardado' end,
    mercado.descrever(i."Id"), j.bencao, j.alma, mercado.recusa(i."Id")
  from data."Account" a left join mercado.contas m on m.conta = a."Id"
  join data."Item" i on i."ItemStorageId" in (a."VaultId", m.deposito) join config."ItemDefinition" d on d."Id" = i."DefinitionId"
  cross join lateral mercado.joias(d."Group", d."Number", i."Level") j
  left join mercado.anuncios n on n.item = i."Id" and n.estado = 'aberto'
  where a."LoginName" = u order by i."ItemSlot", i."Id" $$;

create or replace function site.mercado_vendas(u text)
returns table (id bigint, dados jsonb, bencao int, alma int, coins int, estado text, criado timestamptz, fechado timestamptz, comprador text)
language sql stable security definer set search_path = pg_catalog as $$
  select n.id, n.dados, n.bencao, n.alma, n.coins, n.estado, n.criado, n.fechado, n.comprador_nome
  from mercado.anuncios n join data."Account" a on a."Id" = n.vendedor where a."LoginName" = u order by n.estado = 'aberto' desc, n.id desc limit 100 $$;

drop function if exists site.mercado_extrato(text);
create function site.mercado_extrato(u text)
returns table (quando timestamptz, tipo text, bencao int, alma int, coins int, detalhe text, item jsonb) language sql stable security definer set search_path = pg_catalog as $$
  select e.quando, e.tipo, e.bencao, e.alma, e.coins, e.detalhe, n.dados from mercado.extrato e join data."Account" a on a."Id" = e.conta
  left join mercado.anuncios n on n.id = e.anuncio where a."LoginName" = u order by e.id desc limit 100 $$;

create or replace function site.mercado_anunciar(u text, i uuid, b int, a int, f int) returns bigint
language plpgsql security definer set search_path = pg_catalog as $$ begin return mercado.anunciar(mercado.abrir(u), i, b, a, f); end $$;

create or replace function site.mercado_cancelar(u text, n bigint) returns void language plpgsql security definer set search_path = pg_catalog as $$ begin
  update mercado.anuncios set estado = 'cancelado', fechado = now()
    where id = n and estado = 'aberto' and vendedor = (select "Id" from data."Account" where "LoginName" = u);
  if not found then perform mercado.erro('Este anúncio já foi vendido ou retirado.'); end if;
end $$;

-- A compra inteira em uma transação. O preço que o comprador viu vem junto: se for outro, nada acontece.
create or replace function site.mercado_comprar(u text, n bigint, b int, a int, f int) returns void
language plpgsql security definer set search_path = pg_catalog as $$
declare x mercado.anuncios; eu uuid; c mercado.contas; nome text; begin
  -- O segundo comprador espera aqui e encontra o anúncio já vendido.
  select * into x from mercado.anuncios where id = n for update;
  if x.id is null or x.estado <> 'aberto' or not exists (select from data."Account" where "Id" = x.vendedor and "State" = 0) then
    perform mercado.erro('Este item já foi vendido ou retirado.');
  end if;
  if (x.bencao, x.alma, x.coins) is distinct from (b, a, f) then perform mercado.erro('O preço mudou. Atualize a página.'); end if;
  select "Id" into eu from data."Account" where "LoginName" = u;
  if eu = x.vendedor then perform mercado.erro('Este anúncio é seu.'); end if;
  -- As duas carteiras sempre na mesma ordem, para duas compras cruzadas não travarem uma à outra. Depois, abrir confere a conta.
  perform from mercado.contas where conta in (eu, x.vendedor) order by conta for update;
  c := mercado.abrir(u);
  if c.bencao < b or c.alma < a or c.coins < f then perform mercado.erro('Seu saldo não chega para este item.'); end if;
  nome := mercado.apelido(eu);
  if nome is null then perform mercado.erro('Crie um personagem no jogo antes de comprar.'); end if;
  update data."Item" set "ItemStorageId" = c.deposito where "Id" = x.item and "ItemStorageId" = (select deposito from mercado.contas where conta = x.vendedor);
  if not found then perform mercado.erro('Este item não está mais disponível.'); end if;
  perform mercado.lancar(eu, 'compra', -b, -a, -f, n, x.dados ->> 'nome', null, null);
  perform mercado.lancar(x.vendedor, 'venda', b, a, f, n, x.dados ->> 'nome', null, null);
  update mercado.anuncios set estado = 'vendido', fechado = now(), comprador = eu, comprador_nome = nome where id = n;
end $$;

do $$ declare f regprocedure; begin
  for f in select p.oid::regprocedure from pg_proc p join pg_namespace s on s.oid = p.pronamespace
      where s.nspname = 'mercado' or s.nspname = 'site' and p.proname like 'mercado\_%' loop
    execute format('revoke all on function %s from public', f);
    if f::text like 'site.%' then execute format('grant execute on function %s to site', f); end if;
  end loop;
end $$;
