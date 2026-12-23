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

create or replace function baus.liberados(c uuid) returns int language sql stable set search_path = pg_catalog as $$
  select coalesce((select liberados from baus.contas where conta = c), 2) $$;

-- Libera o próximo baú e devolve quantos ficaram. No limite, recusa.
create or replace function baus.liberar(c uuid) returns int language plpgsql set search_path = pg_catalog as $$
declare n int; begin
  insert into baus.contas as b (conta, liberados) values (c, 3) on conflict (conta) do update set liberados = b.liberados + 1 where b.liberados < 10 returning liberados into n;
  if n is null then raise exception using errcode = 'P0001', message = 'Esta conta já tem os 10 baús.'; end if;
  return n;
end $$;

-- O Baú Extra (item 14, 144 da loja). Usar um item da loja é apagar a linha dele: a liberação acontece dentro dessa mesma exclusão, então
-- as duas valem juntas ou nenhuma vale, e uma linha só libera uma vez. Apagar a conta também apaga as linhas dela: aí não há o que liberar.
create or replace function baus.usar_da_loja() returns trigger language plpgsql set search_path = pg_catalog as $$ begin
  if exists (select from config."CashShopProduct" p join config."ItemDefinition" d on d."Id" = p."ItemDefinitionId"
      where p."PriceSequence" = old."PriceSequence" and p."ProductSequence" = old."ProductSequence" and d."Group" = 14 and d."Number" = 144)
    and exists (select from data."Account" where "Id" = old."AccountId") then
    -- A compra e o uso já recusam no limite. Se mesmo assim chegar aqui, não dá erro: um erro impediria o jogador de salvar qualquer coisa.
    if baus.liberados(old."AccountId") < 10 then perform baus.liberar(old."AccountId"); end if;
  end if;
  return null;
end $$;
create or replace trigger liberar_bau after delete on data."CashShopStorageItem" for each row execute function baus.usar_da_loja();

-- O depósito do baú n da conta. Cria vazio se ainda não existe; duas chamadas juntas recebem o mesmo. Baú trancado não abre.
create or replace function baus.abrir(c uuid, n int) returns uuid language plpgsql set search_path = pg_catalog as $$
declare d uuid; begin
  if n > baus.liberados(c) then raise exception using errcode = 'P0001', message = 'O baú ' || n || ' está trancado.'; end if;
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
