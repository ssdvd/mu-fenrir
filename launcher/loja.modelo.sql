-- Loja do jogo e doações. GERADO por launcher/loja.py a partir de launcher/textos/loja.json: mude lá, não aqui.
-- Roda depois do mercado.sql, na mesma transação. O catálogo só é trocado quando a versão muda, e vale na próxima subida do jogo.
set client_min_messages = warning;
create schema if not exists loja;
revoke all on schema loja from public;

-- Selos e pergaminhos em uso. O prazo corre mesmo com o jogador fora (publico/jogo/trava/Loja.cs).
create table if not exists loja.efeitos (
  personagem uuid not null, efeito smallint not null, ate timestamptz not null, primary key (personagem, efeito));
delete from loja.efeitos where ate < now() - interval '1 day';

-- Cada real doado vale 1 Fenrir Coin, mais o bônus da faixa, em %. Vale a primeira faixa que alcança o valor, sobre o total; a fração cai.
create table if not exists loja.bonus (ate_reais int primary key, bonus int not null check (bonus between 0 and 100));
insert into loja.bonus select * from (values (49, 0), (99, 10), (199, 15), (10000, 20)) f where not exists (select from loja.bonus);

-- O jogador abre a doação e recebe o Pix com o valor; ao pagar, avisa. A equipe confere e confirma com /doacao no jogo, e só aí
-- as Fenrir Coins entram. A quantidade fica combinada na abertura: mudar as faixas depois não muda quem já abriu.
create table if not exists loja.doacoes (
  id bigint generated always as identity primary key,
  conta uuid not null, personagem text not null, centavos int not null check (centavos between 100 and 1000000), coins int not null check (coins > 0),
  situacao text not null default 'aberta' check (situacao in ('aberta', 'aguardando', 'confirmada', 'recusada')),
  criado timestamptz not null default now(), fechado timestamptz, equipe text);
create index if not exists doacoes_da_conta on loja.doacoes (conta, id desc);
-- Pelo Mercado Pago: o pedido de lá, quanto foi pago e, no estorno, quantas Fenrir Coins já tinham sido gastas.
alter table loja.doacoes add column if not exists pedido text unique, add column if not exists pago int, add column if not exists faltou int not null default 0;
alter table loja.doacoes drop constraint if exists doacoes_situacao_check;
alter table loja.doacoes add constraint doacoes_situacao_check
  check (situacao in ('aberta', 'aguardando', 'confirmada', 'recusada', 'vencida', 'estornada'));
-- O VIP vendido no site usa a mesma linha, com os dias no lugar das Fenrir Coins.
alter table loja.doacoes add column if not exists dias int not null default 0;
alter table loja.doacoes drop constraint if exists doacoes_coins_check, drop constraint if exists doacoes_da_moeda_ou_vip;
alter table loja.doacoes add constraint doacoes_da_moeda_ou_vip check (coins > 0 and dias = 0 or coins = 0 and dias > 0);
delete from loja.doacoes where (situacao = 'aberta' and pedido is null or situacao = 'vencida') and criado < now() - interval '7 days';

-- A moeda passou a valer R$ 1 (antes, R$ 1 comprava de 10 a 14): tudo que está em Fenrir Coins é dividido por 10, uma vez só, e a fração
-- sobe. Os pacotes guardados no Baú da loja mudam pelo catálogo, na mesma transação. O valor de antes fica em loja.moeda_antiga.
create schema if not exists preparo;
create table if not exists preparo.aplicado (lote text primary key, quando timestamptz not null default now());
select not exists (select from preparo.aplicado where lote = 'moeda-de-um-real') as falta_moeda \gset
\if :falta_moeda
create table if not exists loja.moeda_antiga (onde text not null, id text not null, coins int not null, faltou int, primary key (onde, id));
lock table mercado.contas, mercado.anuncios, loja.doacoes in share row exclusive mode;
insert into loja.moeda_antiga select 'conta', conta::text, coins from mercado.contas where coins > 0;
insert into loja.moeda_antiga select 'anuncio', id::text, coins from mercado.anuncios where estado = 'aberto' and coins > 0;
insert into loja.moeda_antiga select 'doacao', id::text, coins, faltou from loja.doacoes where coins > 0;
select mercado.lancar(conta, 'troca', 0, 0, ceil(coins / 10.0)::int - coins, null, 'Moeda nova: 1 Fenrir Coin vale R$ 1', null, null) from mercado.contas where coins > 0 \g /dev/null
update mercado.anuncios set coins = ceil(coins / 10.0)::int where estado = 'aberto' and coins > 0;
update loja.doacoes set coins = ceil(coins / 10.0)::int, faltou = ceil(faltou / 10.0)::int where coins > 0; -- o estorno tira daqui
insert into preparo.aplicado (lote) values ('moeda-de-um-real');
\endif

-- Põe Fenrir Coins numa conta, criando a linha dela no mercado se faltar. Não recusa conta nenhuma: roda dentro da gravação do jogador, e
-- um erro o impediria de salvar.
create or replace function loja.creditar(c uuid, qtd int, detalhe text) returns void language plpgsql set search_path = pg_catalog as $$
declare novo uuid; begin
  if qtd is null or qtd < 1 or not exists (select from data."Account" where "Id" = c) then return; end if;
  perform pg_advisory_xact_lock(hashtextextended(c::text, 0));
  if not exists (select from mercado.contas where conta = c) then
    novo := gen_random_uuid();
    insert into data."ItemStorage" ("Id", "Money") values (novo, 0);
    insert into mercado.contas (conta, deposito) values (c, novo);
  end if;
  perform mercado.lancar(c, 'troca', 0, 0, qtd, null, detalhe, null, null);
end $$;

-- Os W Coin de antes da moeda única, uma vez só por conta. Cada Fenrir Coin de R$ 1 vale 100 W Coin (C) ou 120 W Coin (P); a fração sobe.
-- O jogo chama na primeira entrada e depois zera os dois saldos: se ele cair antes de gravar, a conta volta com o saldo antigo, mas a linha
-- daqui impede converter de novo.
create table if not exists loja.convertidas (conta uuid primary key, w_coin_c int not null, w_coin_p int not null, coins int not null, quando timestamptz not null default now());
create or replace function loja.converter_w_coin(conta_id uuid, c int, p int) returns int language plpgsql set search_path = pg_catalog as $$
declare ganho int := ceil(greatest(c, 0) / 100.0 + greatest(p, 0) / 120.0)::int; begin
  insert into loja.convertidas (conta, w_coin_c, w_coin_p, coins) values (conta_id, c, p, ganho) on conflict do nothing;
  if not found then return 0; end if;
  perform loja.creditar(conta_id, ganho, 'W Coin convertidos');
  return ganho;
end $$;

-- Usar um pacote de Fenrir Coins (item 14, 120, nível 3) é apagar a linha dele: o saldo entra nessa mesma exclusão, então os dois valem
-- juntos ou nenhum vale. Mesmo desenho do Baú Extra (baus.sql).
create or replace function loja.usar_moeda() returns trigger language plpgsql security definer set search_path = pg_catalog as $$
declare qtd int; begin
  select p."Quantity" into qtd from config."CashShopProduct" p join config."ItemDefinition" d on d."Id" = p."ItemDefinitionId"
    where p."PriceSequence" = old."PriceSequence" and p."ProductSequence" = old."ProductSequence" and d."Group" = 14 and d."Number" = 120 and p."ItemLevel" = 3 limit 1;
  if qtd is not null then perform loja.creditar(old."AccountId", qtd, case when old."IsGift" then 'Enviadas por ' || coalesce(old."GiftSenderName", '?') else 'Pacote da loja' end); end if;
  return null;
end $$;
create or replace trigger usar_moeda after delete on data."CashShopStorageItem" for each row execute function loja.usar_moeda();

-- Cobrança da loja do jogo. Devolve quanto sobrou, ou recusa com o texto que o jogador vê. O jogo guarda os preços na memória e só os relê ao
-- subir: se o catálogo dele não é o do banco, recusa, para ninguém pagar um preço de antes. A de três argumentos é a do jogo de antes disto.
create or replace function loja.cobrar_fenrir_coins(u text, qtd int, detalhe text) returns int language plpgsql set search_path = pg_catalog as $$
begin perform mercado.erro('A loja está sendo atualizada. Volte em alguns minutos.'); return 0; end $$;
create or replace function loja.cobrar_fenrir_coins(u text, qtd int, detalhe text, catalogo text) returns int language plpgsql set search_path = pg_catalog as $$
declare c mercado.contas; begin
  if catalogo is distinct from (select concat_ws('.', "ScriptSaleZone", "ScriptYear", "ScriptYearId") from config."CashShopConfiguration" limit 1) then
    perform mercado.erro('A loja está sendo atualizada. Volte em alguns minutos.');
  end if;
  c := mercado.abrir(u);
  if qtd is null or qtd < 1 then perform mercado.erro('Quantidade inválida.'); end if;
  if c.coins < qtd then perform mercado.erro('Isto custa ' || qtd || ' Fenrir Coins e você tem ' || c.coins || '.'); end if;
  perform mercado.lancar(c.conta, 'troca', 0, 0, -qtd, null, detalhe, null, null);
  return c.coins - qtd;
end $$;

drop function if exists site.doacao_faixas(); -- a coluna mudou de nome
create function site.doacao_faixas() returns table (ate int, bonus int) language sql stable security definer set search_path = pg_catalog as $$
  select b.ate_reais, b.bonus from loja.bonus b order by b.ate_reais $$;

drop function if exists site.doacao_minhas(text); -- ganhou uma coluna, e o Postgres não muda a resposta de uma função que já existe
create function site.doacao_minhas(u text) returns table (id bigint, centavos int, situacao text, coins int, dias int, criado timestamptz)
language sql stable security definer set search_path = pg_catalog as $$
  select d.id, d.centavos, d.situacao, d.coins, d.dias, d.criado from loja.doacoes d join data."Account" a on a."Id" = d.conta
  where a."LoginName" = u and d.situacao not in ('aberta', 'vencida') order by d.id desc limit 10 $$;

create or replace function site.doacao_abrir(u text, reais int, out numero bigint, out ganho int) language plpgsql security definer set search_path = pg_catalog as $$
declare c mercado.contas; nome text; mais int; begin
  select f.bonus into mais from loja.bonus f where f.ate_reais >= reais order by f.ate_reais limit 1;
  if reais is null or reais < 1 or mais is null then perform mercado.erro('O valor vai de R$ 1 a R$ ' || (select max(ate_reais) from loja.bonus) || '.'); end if;
  c := mercado.abrir(u);
  nome := mercado.apelido(c.conta);
  if nome is null then perform mercado.erro('Crie um personagem no jogo antes de doar.'); end if;
  if (select count(*) from loja.doacoes d where d.conta = c.conta and d.situacao = 'aguardando') >= 3 then
    perform mercado.erro('Você já tem 3 doações esperando a equipe.');
  end if;
  ganho := reais + reais * mais / 100;
  -- Trocar o valor antes de pagar aproveita o mesmo número, menos quando ele já virou pedido no Mercado Pago, que ainda pode ser pago.
  update loja.doacoes d set centavos = reais * 100, coins = ganho, personagem = nome, criado = now()
    where d.id = (select max(id) from loja.doacoes where conta = c.conta and situacao = 'aberta' and pedido is null and dias = 0) returning d.id into numero;
  if numero is null then
    insert into loja.doacoes (conta, personagem, centavos, coins) values (c.conta, nome, reais * 100, ganho) returning id into numero;
  end if;
end $$;

-- O VIP de `dias` por `reais`. O preço é do site (SITE_VIP_REAIS) e fica combinado aqui, na abertura.
create or replace function site.vip_abrir(u text, reais int, dias_ int) returns bigint language plpgsql security definer set search_path = pg_catalog as $$
declare c mercado.contas; nome text; numero bigint; begin
  if coalesce(reais, 0) not between 1 and 10000 or coalesce(dias_, 0) not between 1 and 366 then perform mercado.erro('O VIP não está à venda agora.'); end if;
  c := mercado.abrir(u);
  nome := mercado.apelido(c.conta);
  if nome is null then perform mercado.erro('Crie um personagem no jogo antes de comprar o VIP.'); end if;
  if (select sem_prazo from site.vip_ate(u)) then perform mercado.erro('O VIP desta conta não tem prazo: não precisa comprar.'); end if;
  if (select count(*) from loja.doacoes d where d.conta = c.conta and d.situacao = 'aguardando') >= 3 then
    perform mercado.erro('Você já tem 3 pagamentos esperando a equipe.');
  end if;
  update loja.doacoes d set centavos = reais * 100, dias = dias_, personagem = nome, criado = now()
    where d.id = (select max(id) from loja.doacoes where conta = c.conta and situacao = 'aberta' and pedido is null and dias > 0) returning d.id into numero;
  if numero is null then
    insert into loja.doacoes (conta, personagem, centavos, coins, dias) values (c.conta, nome, reais * 100, 0, dias_) returning id into numero;
  end if;
  return numero;
end $$;

create or replace function site.vip_ate(u text) returns table (ate timestamptz, sem_prazo boolean) language sql stable security definer set search_path = pg_catalog as $$
  select max(g."ValidUntil") filter (where g."ValidUntil" > now()), coalesce(bool_or(g."ValidUntil" is null and g."Value" >= 1), false)
  from data."AccountAttributeGrant" g join data."Account" a on a."Id" = g."AccountId"
  where a."LoginName" = u and g."AttributeId" = '195474d6-59a2-4033-9c30-8628ecc0097e' $$;

create or replace function site.doacao_paguei(u text, n bigint) returns void language plpgsql security definer set search_path = pg_catalog as $$ begin
  update loja.doacoes d set situacao = 'aguardando' from data."Account" a where d.id = n and d.situacao = 'aberta' and a."Id" = d.conta and a."LoginName" = u;
  if not found then perform mercado.erro('Este pagamento já foi avisado.'); end if;
end $$;

-- Mercado Pago. O site cria o pedido lá, anota aqui e só então mostra o Pix. O valor entra junto porque outra aba pode ter trocado o da doação.
create or replace function site.doacao_pedido(n bigint, reais int, codigo text) returns void language plpgsql security definer set search_path = pg_catalog as $$ begin
  update loja.doacoes set pedido = codigo where id = n and situacao = 'aberta' and pedido is null and centavos = reais * 100;
  if not found then perform mercado.erro('O valor mudou em outra janela. Gere o Pix de novo.'); end if;
end $$;

create or replace function site.doacao_situacao(u text, n bigint) returns table (situacao text, pedido text) language sql stable security definer set search_path = pg_catalog as $$
  select d.situacao, d.pedido from loja.doacoes d join data."Account" a on a."Id" = d.conta where a."LoginName" = u and d.id = n $$;

-- Pedidos dos últimos 2 dias ainda sem pagamento, para conferir de novo se o aviso não chegou.
create or replace function site.doacao_pendentes(u text) returns table (pedido text) language sql stable security definer set search_path = pg_catalog as $$
  select d.pedido from loja.doacoes d join data."Account" a on a."Id" = d.conta
  where a."LoginName" = u and d.situacao = 'aberta' and d.pedido is not null and d.criado > now() - interval '2 days' order by d.id desc limit 3 $$;

-- Entrega o que foi pago: Fenrir Coins, ou os dias de VIP. Quem chama já travou a linha e muda a situação dela, então acontece uma vez só.
create or replace function loja.entregar(d loja.doacoes, por text) returns void language plpgsql set search_path = pg_catalog as $$ begin
  if d.dias > 0 then
    perform vip.somar(d.conta, d.dias);
  else
    perform 1 from mercado.contas where conta = d.conta for update;
    perform mercado.lancar(d.conta, 'doacao', 0, 0, d.coins, null, 'Doação nº ' || d.id, por, d.personagem);
  end if;
end $$;

-- O que o Mercado Pago respondeu sobre um pedido: 'pago', 'estornado' ou 'vencido'. Pode chegar repetido e fora de ordem: a linha fica
-- travada e cada passo só acontece uma vez. Devolve a situação nova, ou nulo se nada mudou.
create or replace function site.doacao_mercado_pago(n bigint, codigo text, evento text, centavos_pagos int) returns text
language plpgsql security definer set search_path = pg_catalog as $$
declare d loja.doacoes; saldo int; nova text; tira int := 0; begin
  select * into d from loja.doacoes x where x.id = n and x.pedido = codigo for update;
  if d.id is null then return null; end if;
  if evento = 'pago' and d.situacao in ('aberta', 'vencida', 'aguardando', 'recusada') then
    if centavos_pagos = d.centavos then
      nova := 'confirmada';
      perform loja.entregar(d, 'Mercado Pago');
    elsif d.situacao in ('aberta', 'vencida') then
      nova := 'aguardando'; -- valor diferente do combinado: quem decide é a equipe
    end if;
  elsif evento = 'estornado' and d.situacao <> 'estornada' then
    nova := 'estornada';
    if d.situacao = 'confirmada' and d.dias > 0 then
      perform vip.somar(d.conta, -d.dias);
    elsif d.situacao = 'confirmada' then
      select coins into saldo from mercado.contas where conta = d.conta for update;
      tira := least(saldo, d.coins);
      perform mercado.lancar(d.conta, 'doacao', 0, 0, -tira, null, 'Estorno da doação nº ' || n, 'Mercado Pago', d.personagem);
    end if;
  elsif evento = 'vencido' and d.situacao = 'aberta' then
    nova := 'vencida';
  end if;
  if nova is null then return null; end if;
  update loja.doacoes x set situacao = nova, fechado = now(), equipe = case when nova = 'aguardando' then null else 'Mercado Pago' end,
    pago = coalesce(centavos_pagos, x.pago), faltou = case when nova = 'estornada' and d.situacao = 'confirmada' and d.dias = 0 then d.coins - tira else 0 end where x.id = n;
  return nova;
end $$;

create or replace function loja.doacoes_abertas() returns text language sql stable set search_path = pg_catalog as $$
  select coalesce(string_agg('Nº ' || id || ': R$ ' || replace(to_char(centavos / 100.0, 'FM999990.00'), '.', ',') || ' de ' || personagem || ' por ' || case when dias > 0 then 'VIP de ' || dias || ' dias' else coins::text end
    || ', ' || to_char(criado at time zone 'America/Sao_Paulo', 'DD/MM HH24:MI')
    || case when situacao = 'estornada' then '. Estornada, e ' || faltou || ' já tinham sido gastas'
      when pago is not null then '. Pagou R$ ' || replace(to_char(pago / 100.0, 'FM999990.00'), '.', ',') || ' no Mercado Pago' else '' end, E'\n' order by id), 'Nenhuma doação esperando.')
  from (select * from loja.doacoes where situacao = 'aguardando' or situacao = 'estornada' and faltou > 0 and fechado > now() - interval '7 days' order by id limit 10) d $$;

create or replace function loja.doacao_fechar(n bigint, aceita boolean, por text) returns text language plpgsql set search_path = pg_catalog as $$
declare d loja.doacoes; begin
  select * into d from loja.doacoes where id = n for update;
  if d.id is null then perform mercado.erro('Não existe a doação nº ' || n || '.'); end if;
  if d.situacao not in ('aberta', 'aguardando') then perform mercado.erro('A doação nº ' || n || ' já foi ' || d.situacao || '.'); end if;
  if aceita then perform loja.entregar(d, por); end if;
  update loja.doacoes set situacao = case when aceita then 'confirmada' else 'recusada' end, fechado = now(), equipe = por where id = n;
  return d.personagem || '|' || case when aceita then d.coins else 0 end || '|' || case when aceita then d.dias else 0 end;
end $$;

revoke all on all functions in schema loja from public;
revoke all on function site.doacao_faixas(), site.doacao_minhas(text), site.doacao_abrir(text, int), site.vip_abrir(text, int, int), site.vip_ate(text), site.doacao_paguei(text, bigint),
  site.doacao_pedido(bigint, int, text), site.doacao_situacao(text, bigint), site.doacao_pendentes(text), site.doacao_mercado_pago(bigint, text, text, int) from public;
grant execute on function site.doacao_faixas(), site.doacao_minhas(text), site.doacao_abrir(text, int), site.vip_abrir(text, int, int), site.vip_ate(text), site.doacao_paguei(text, bigint),
  site.doacao_pedido(bigint, int, text), site.doacao_situacao(text, bigint), site.doacao_pendentes(text), site.doacao_mercado_pago(bigint, text, text, int) to site;

-- ---------- catálogo ----------
-- Sem a loja no banco (jogo ainda criando), falha e a rotina tenta de novo.
do $$ begin
  if not exists (select from config."CashShopConfiguration") or not exists (select from config."ItemDefinition" where "Group" = 14 and "Number" = 162) then
    raise exception 'loja: o jogo ainda não criou a loja no banco';
  end if;
end $$;

select not exists (select from config."CashShopConfiguration" where ("ScriptSaleZone", "ScriptYear", "ScriptYearId") = (@ZONA@, @ANO@, @NUMERO@)) as troca_loja \gset
\if :troca_loja

-- Itens que o OpenMU não conhece. Nunca caem de monstro. A Mochila Mágica serve de molde para os campos que não importam aqui.
create temp table loja_item (grupo int, numero int, nome text, pilha int) on commit drop;
insert into loja_item values
@ITENS@;
insert into config."ItemDefinition"
select n.* from loja_item l
join config."ItemDefinition" m on m."Group" = 14 and m."Number" = 162
cross join lateral jsonb_populate_record(m, jsonb_build_object('Id', '00000080-' || lpad(to_hex(l.grupo), 4, '0') || '-' || lpad(to_hex(l.numero), 4, '0') || '-0000-000000000000',
  'Group', l.grupo, 'Number', l.numero, 'Name', l.nome, 'Durability', l.pilha)) n
where not exists (select from config."ItemDefinition" i where i."Group" = l.grupo and i."Number" = l.numero);

-- O catálogo antigo sai da venda, mas fica: quem comprou e ainda não usou precisa dele para receber.
update config."CashShopPackage" set "IsForSale" = false;
delete from config."CashShopPackage" where "PackageSequence" >= 3000;

create temp table loja_pacote (seq int, nome text, moeda int, presente boolean) on commit drop;
insert into loja_pacote values
@PACOTES@;
create temp table loja_produto (pacote int, produto int, opcao int, preco int, grupo int, numero int, nivel int, qtd int, dias int) on commit drop;
insert into loja_produto values
@PRODUTOS@;

insert into config."CashShopPackage" ("Id", "CashShopConfigurationId", "PackageSequence", "Name", "Price", "CoinType", "IsForSale", "IsGiftable", "IsBundle")
select ('f3e41701-0001-4000-8000-' || lpad(p.seq::text, 12, '0'))::uuid, c."Id", p.seq, p.nome, (select min(preco) from loja_produto where pacote = p.seq), p.moeda, p.seq < 9000, p.presente, false
from loja_pacote p cross join config."CashShopConfiguration" c;
insert into config."CashShopProduct" ("Id", "ItemDefinitionId", "CashShopPackageId", "ProductSequence", "PriceSequence", "Price", "ItemLevel", "Quantity", "Duration")
select ('f3e41702-' || lpad(p.pacote::text, 4, '0') || '-4000-8000-' || lpad(p.opcao::text, 12, '0'))::uuid, i."Id",
  ('f3e41701-0001-4000-8000-' || lpad(p.pacote::text, 12, '0'))::uuid, p.produto, p.opcao, p.preco, p.nivel, p.qtd, make_interval(days => p.dias)
from loja_produto p left join config."ItemDefinition" i on i."Group" = p.grupo and i."Number" = p.numero;
do $$ begin
  if exists (select from config."CashShopProduct" p join config."CashShopPackage" k on k."Id" = p."CashShopPackageId"
      where k."IsForSale" and p."ItemDefinitionId" is null) then raise exception 'loja: item à venda que não existe no jogo'; end if;
end $$;

-- Pontos Goblin por tempo de jogo: 100 por hora, com o personagem online.
update config."PlugInConfiguration" set "IsActive" = true, "CustomConfiguration" = replace("CustomConfiguration", '"Points": 10,', '"Points": 100,')
  where "TypeId" = '29a6d015-a94b-4f96-a638-6134ddc9ed0c' and not "IsActive";

update config."CashShopConfiguration" set "ScriptSaleZone" = @ZONA@, "ScriptYear" = @ANO@, "ScriptYearId" = @NUMERO@, "BannerSaleZone" = 583, "BannerYear" = @ANO@, "BannerYearId" = @NUMERO@;
\endif
