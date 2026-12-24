-- Fenrir Coins pelo hub do David (publico/equipe). Roda depois do mercado.sql, na mesma transação.
-- O papel "equipe" só executa as três funções daqui: não lê tabela nenhuma. Sem EQUIPE_DB_PW ele fica sem entrar, e o jogo segue normal.
set client_min_messages = warning;
\set senha_equipe ''
\getenv senha_equipe EQUIPE_DB_PW
select 'create role equipe nologin' where not exists (select from pg_roles where rolname = 'equipe') \gexec
select :'senha_equipe' <> '' as com_senha \gset
\if :com_senha
  alter role equipe with login password :'senha_equipe' connection limit 5;
\else
  alter role equipe with nologin;
\endif
alter role equipe set statement_timeout = '5s';
create schema if not exists equipe;
revoke all on schema equipe from public;
grant usage on schema equipe to equipe;

-- Um pedido por linha. A chave é o que impede o mesmo clique, ou uma nova tentativa depois de a rede cair, de creditar duas vezes.
create table if not exists equipe.creditos (
  pedido uuid primary key, personagem text not null, coins int not null, motivo text not null, quando timestamptz not null default now());

create or replace function equipe.buscar(t text) returns table (personagem text, conta text, nivel int, resets int, coins int, recusa text)
language sql stable security definer set search_path = pg_catalog as $$
  select p.nome, p.usuario, p.nivel, p.resets, coalesce(m.coins, 0),
    case when a."State" in (2, 3) then 'Conta da equipe' when a."State" <> 0 then 'Conta bloqueada' end
  from site.personagens_todos p join data."Account" a on a."LoginName" = p.usuario left join mercado.contas m on m.conta = a."Id"
  where length(btrim(t)) >= 2 and (strpos(lower(p.nome), lower(btrim(t))) > 0 or strpos(lower(p.usuario), lower(btrim(t))) > 0)
  order by lower(btrim(t)) in (lower(p.nome), lower(p.usuario)) desc, p.resets desc, p.nivel desc, p.nome limit 8 $$;

-- A entrega é a mesma do /coins (mercado.entregar): mesmas regras e mesmo extrato. Uma recusa desfaz tudo, inclusive a linha do pedido.
create or replace function equipe.creditar(n uuid, pers text, qtd int, texto text, out personagem text, out coins int, out saldo int, out repetido boolean)
language plpgsql security definer set search_path = pg_catalog as $$
declare antes equipe.creditos; begin
  if n is null then perform mercado.erro('Pedido sem número.'); end if;
  insert into equipe.creditos values (n, coalesce(pers, ''), coalesce(qtd, 0), coalesce(texto, '')) on conflict do nothing;
  repetido := not found;
  if repetido then
    select * into antes from equipe.creditos c where c.pedido = n;
    if (lower(antes.personagem), antes.coins) is distinct from (lower(pers), qtd) then perform mercado.erro('Este pedido já foi usado em outro crédito.'); end if;
    personagem := antes.personagem;
  else
    personagem := mercado.entregar('Hub', pers, qtd, texto);
    update equipe.creditos c set personagem = creditar.personagem where c.pedido = n;
  end if;
  coins := qtd;
  select m.coins into saldo from data."Character" p join mercado.contas m on m.conta = p."AccountId" where p."Name" = creditar.personagem;
end $$;

-- As últimas entregas da equipe, tanto pelo hub quanto pelos comandos do jogo.
create or replace function equipe.registro() returns table (quando timestamptz, personagem text, coins int, motivo text, autor text)
language sql stable security definer set search_path = pg_catalog as $$
  select e.quando, e.personagem, e.coins, e.detalhe, e.autor from mercado.extrato e where e.tipo = 'premio' order by e.id desc limit 20 $$;

revoke all on function equipe.buscar(text), equipe.creditar(uuid, text, int, text), equipe.registro() from public;
grant execute on function equipe.buscar(text), equipe.creditar(uuid, text, int, text), equipe.registro() to equipe;
