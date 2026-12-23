-- Baús extras da conta. Idempotente, roda junto com o preparo.sql.
-- O baú 1 é o de sempre (data."Account"."VaultId") e não é tocado aqui: nada é movido nem copiado. Cada baú extra é mais uma linha de
-- data."ItemStorage", criada vazia na primeira vez que o jogador abre. O jogo lê e grava por publico/jogo/trava/Baus.cs.
set client_min_messages = warning;
create schema if not exists baus;
revoke all on schema baus from public;

create table if not exists baus.baus (
  conta uuid not null references data."Account" ("Id") on delete cascade,
  numero int not null check (numero between 2 and 20),
  -- Sem cascade de propósito: apagar um depósito em uso dá erro em vez de levar os itens junto.
  deposito uuid not null unique references data."ItemStorage" ("Id"),
  criado timestamptz not null default now(),
  primary key (conta, numero));

-- O depósito do baú n da conta. Cria vazio se ainda não existe; duas chamadas juntas recebem o mesmo.
create or replace function baus.abrir(c uuid, n int) returns uuid language plpgsql set search_path = pg_catalog as $$
declare d uuid; begin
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
revoke all on function baus.abrir(uuid, int) from public;
