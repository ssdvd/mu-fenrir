-- Baús extras da conta. Idempotente, roda junto com o preparo.sql.
-- O baú 1 é o de sempre (data."Account"."VaultId") e não é tocado aqui: nada é movido nem copiado. Cada baú extra é mais uma linha de
-- data."ItemStorage", criada vazia na primeira vez que o jogador abre. O jogo lê e grava por publico/jogo/trava/Baus.cs.
set client_min_messages = warning;
create schema if not exists baus;
revoke all on schema baus from public;

create table if not exists baus.baus (
  conta uuid not null references data."Account" ("Id") on delete cascade,
  numero int not null check (numero between 2 and 10),
  -- Sem cascade de propósito: apagar um depósito em uso dá erro em vez de levar os itens junto.
  deposito uuid not null unique references data."ItemStorage" ("Id"),
  criado timestamptz not null default now(),
  primary key (conta, numero));

-- Quantos baús a conta pode abrir. Sem linha aqui, valem os 2 de todo mundo. Só aumenta, até 10, com o Baú Extra da loja do jogo.
create table if not exists baus.contas (
  conta uuid primary key references data."Account" ("Id") on delete cascade,
  liberados int not null check (liberados between 2 and 10));

-- Os que são da conta para sempre.
create or replace function baus.comprados(c uuid) returns int language sql stable set search_path = pg_catalog as $$
  select coalesce((select liberados from baus.contas where conta = c), 2) $$;

-- Os que ela pode usar agora: com VIP, 3 a mais que os dela, até 10. O VIP é do OpenMU (atributo "Is VIP" com validade).
create or replace function baus.liberados(c uuid) returns int language sql stable set search_path = pg_catalog as $$
  select least(10, baus.comprados(c) + case when exists (select from data."AccountAttributeGrant" g where g."AccountId" = c
    and g."AttributeId" = '195474d6-59a2-4033-9c30-8628ecc0097e' and g."Value" >= 1 and (g."ValidUntil" is null or g."ValidUntil" > now())) then 3 else 0 end) $$;

-- Libera o próximo baú e devolve quantos ficaram. No limite, recusa.
create or replace function baus.liberar(c uuid) returns int language plpgsql set search_path = pg_catalog as $$
declare n int; begin
  insert into baus.contas as b (conta, liberados) values (c, 3) on conflict (conta) do update set liberados = b.liberados + 1 where b.liberados < 10 returning liberados into n;
  if n is null then raise exception using errcode = 'P0001', message = 'Esta conta já tem os 10 baús.'; end if;
  return n;
end $$;

-- Baús com a parte de baixo aberta. Cada Expansão do Baú da loja vale para um baú: o primeiro liberado, de I a X, que ainda não tem.
create table if not exists baus.expandidos (
  conta uuid not null references data."Account" ("Id") on delete cascade,
  numero int not null check (numero between 1 and 10),
  primary key (conta, numero));
-- Quem já tinha a expansão da conta fica com ela no baú 1, e um baú extra com item na parte de baixo também fica: nada some.
insert into baus.expandidos select "Id", 1 from data."Account" where "IsVaultExtended" on conflict do nothing;
insert into baus.expandidos select distinct b.conta, b.numero from baus.baus b join data."Item" i on i."ItemStorageId" = b.deposito where i."ItemSlot" >= 120 on conflict do nothing;

-- O próximo baú que uma expansão abriria, ou nulo se todos os da conta já estão expandidos. Os do VIP não contam. A loja só vende a
-- expansão para quem já tem os 10 (Baus.cs); quem comprou antes dessa regra e ainda não usou, usa.
create or replace function baus.a_expandir(c uuid) returns int language sql stable set search_path = pg_catalog as $$
  select min(n) from generate_series(1, baus.comprados(c)) n where not exists (select from baus.expandidos where conta = c and numero = n) $$;

create or replace function baus.expandir(c uuid) returns int language plpgsql set search_path = pg_catalog as $$
declare n int; begin
  perform pg_advisory_xact_lock(hashtextextended('expandir' || c::text, 0));
  n := baus.a_expandir(c);
  if n is null then raise exception using errcode = 'P0001', message = 'Todos os seus baús liberados já estão expandidos.'; end if;
  insert into baus.expandidos (conta, numero) values (c, n);
  return n;
end $$;

-- Os dois itens da loja do jogo: Baú Extra (14, 144) e Expansão do Baú (14, 163). Usar um item da loja é apagar a linha dele: o efeito
-- acontece dentro dessa mesma exclusão, então os dois valem juntos ou nenhum vale, e uma linha só vale uma vez. Apagar a conta também
-- apaga as linhas dela: aí não há o que fazer. A compra e o uso já recusam o que não cabe; se mesmo assim chegar aqui, não dá erro, porque
-- um erro impediria o jogador de salvar qualquer coisa. Roda com o dono do banco (security definer): o usuário com que o jogo salva o
-- jogador não lê o esquema config.
create or replace function baus.usar_da_loja() returns trigger language plpgsql security definer set search_path = pg_catalog as $$
declare item int; begin
  select d."Number" into item from config."CashShopProduct" p join config."ItemDefinition" d on d."Id" = p."ItemDefinitionId"
    where p."PriceSequence" = old."PriceSequence" and p."ProductSequence" = old."ProductSequence" and d."Group" = 14 and d."Number" in (144, 163) limit 1;
  if item is null or not exists (select from data."Account" where "Id" = old."AccountId") then return null; end if;
  if item = 144 and baus.comprados(old."AccountId") < 10 then perform baus.liberar(old."AccountId"); end if;
  if item = 163 and baus.a_expandir(old."AccountId") is not null then perform baus.expandir(old."AccountId"); end if;
  return null;
end $$;
create or replace trigger liberar_bau after delete on data."CashShopStorageItem" for each row execute function baus.usar_da_loja();
-- A entrega original da expansão valia para a conta inteira. Desligada, entra a de publico/jogo/trava/Baus.cs. Vale na próxima subida do jogo.
update config."PlugInConfiguration" set "IsActive" = false where "TypeId" = '1f7f1a32-63de-429d-96a5-2eeb1b0f2b5b' and "IsActive";

-- 'livre', 'retirada' ou 'trancado'. Quando o VIP vence, os baús dele com alguma coisa dentro seguem abrindo, só para retirar.
create or replace function baus.situacao(c uuid, n int) returns text language sql stable set search_path = pg_catalog as $$
  select case when n <= baus.liberados(c) then 'livre' when exists (select from baus.baus b join data."ItemStorage" s on s."Id" = b.deposito
    where b.conta = c and b.numero = n and (s."Money" > 0 or exists (select from data."Item" i where i."ItemStorageId" = b.deposito))) then 'retirada' else 'trancado' end $$;

-- Quantas abas a janela mostra: até o último baú que abre.
create or replace function baus.a_mostrar(c uuid) returns int language sql stable set search_path = pg_catalog as $$
  select max(n) from generate_series(1, 10) n where baus.situacao(c, n) <> 'trancado' $$;

-- O depósito do baú n da conta. Cria vazio se ainda não existe; duas chamadas juntas recebem o mesmo. Baú trancado não abre.
create or replace function baus.abrir(c uuid, n int) returns uuid language plpgsql set search_path = pg_catalog as $$
declare d uuid; begin
  if baus.situacao(c, n) = 'trancado' then raise exception using errcode = 'P0001', message = 'O baú ' || n || ' está trancado.'; end if;
  select deposito into d from baus.baus where conta = c and numero = n;
  if d is null then
    perform pg_advisory_xact_lock(hashtextextended('baus' || c::text, 0));
    select deposito into d from baus.baus where conta = c and numero = n;
    if d is null then
      d := gen_random_uuid();
      insert into data."ItemStorage" ("Id", "Money") values (d, 0);
      insert into baus.baus (conta, numero, deposito) values (c, n, d);
    end if;
  end if;
  return d;
end $$;
revoke all on all functions in schema baus from public;
