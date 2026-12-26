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

select not exists (select from config."CashShopConfiguration" where ("ScriptSaleZone", "ScriptYear", "ScriptYearId") = (512, 2026, 12)) as troca_loja \gset
\if :troca_loja

-- Itens que o OpenMU não conhece. Nunca caem de monstro. A Mochila Mágica serve de molde para os campos que não importam aqui.
create temp table loja_item (grupo int, numero int, nome text, pilha int) on commit drop;
insert into loja_item values
  (13, 43, 'Selo da Ascensão', 1),
  (13, 44, 'Selo da Riqueza', 1),
  (13, 46, 'Devil Square', 1),
  (13, 47, 'Blood Castle', 1),
  (13, 54, 'Reset de Força', 1),
  (13, 55, 'Reset de Agilidade', 1),
  (13, 56, 'Reset de Vitalidade', 1),
  (13, 57, 'Reset de Energia', 1),
  (13, 58, 'Reset de Comando', 1),
  (13, 62, 'Selo da Cura', 1),
  (13, 63, 'Selo da Divindade', 1),
  (13, 64, 'Demônio', 1),
  (13, 65, 'Espírito do Guardião', 1),
  (13, 76, 'Anel do Panda', 1),
  (13, 80, 'Mascote Panda', 1),
  (13, 93, 'Selo Mestre Ascensão', 1),
  (13, 94, 'Selo Mestre Riqueza', 1),
  (13, 104, 'Aura de AG Máximo', 1),
  (13, 105, 'Aura de SD Máximo', 1),
  (13, 106, 'Mascote Unicórnio', 1),
  (13, 121, 'Chaos Castle', 1),
  (13, 122, 'Anel do Esqueleto', 1),
  (13, 123, 'Mascote Esqueleto', 1),
  (13, 124, 'VIP 30 dias', 1),
  (14, 11, 'Caixa de Kundun +1', 1),
  (14, 70, 'Poção de Cura Elite', 255),
  (14, 71, 'Poção de Mana Elite', 255),
  (14, 72, 'Pergaminho Rapidez', 1),
  (14, 73, 'Pergaminho Defesa', 1),
  (14, 74, 'Pergaminho Ira', 1),
  (14, 75, 'Pergaminho Magia', 1),
  (14, 76, 'Pergaminho Vida', 1),
  (14, 77, 'Pergaminho Mana', 1),
  (14, 85, 'Vinho de Cerejeira', 1),
  (14, 86, 'Bolo de Cerejeira', 1),
  (14, 87, 'Pétala de Cerejeira', 1),
  (14, 97, 'Pergaminho Batalha', 1),
  (14, 98, 'Pergaminho Força', 1),
  (14, 120, 'Moeda da loja', 1),
  (14, 133, 'Poção de SD Elite', 255),
  (14, 144, 'Baú Extra', 1),
  (14, 162, 'Mochila Mágica', 1),
  (14, 163, 'Expansão do Baú', 1),
  (14, 169, 'Lutador da Fúria', 1);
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
  (3000, 'Mochila Mágica', 0, false),
  (3001, 'Expansão do Baú', 0, false),
  (3002, 'Baú Extra', 0, false),
  (3003, 'Reset de Pontos', 0, true),
  (3004, 'Selo da Ascensão', 0, true),
  (3005, 'Selo da Riqueza', 0, true),
  (3006, 'Selo da Cura', 0, true),
  (3007, 'Selo da Divindade', 0, true),
  (3008, 'Selo Mestre Ascensão', 0, true),
  (3009, 'Selo Mestre Riqueza', 0, true),
  (3010, 'Aura de AG Máximo', 0, true),
  (3011, 'Aura de SD Máximo', 0, true),
  (3012, 'Kit PvP', 0, true),
  (3013, 'Pergaminho Rapidez', 0, true),
  (3014, 'Pergaminho Defesa', 0, true),
  (3015, 'Pergaminho Ira', 0, true),
  (3016, 'Pergaminho Magia', 0, true),
  (3017, 'Pergaminho Vida', 0, true),
  (3018, 'Pergaminho Mana', 0, true),
  (3019, 'Pergaminho Batalha', 0, true),
  (3020, 'Pergaminho Força', 0, true),
  (3021, 'Demônio', 0, true),
  (3022, 'Espírito do Guardião', 0, true),
  (3023, 'Mascote Panda', 0, true),
  (3024, 'Mascote Unicórnio', 0, true),
  (3025, 'Mascote Esqueleto', 0, true),
  (3026, 'Anel do Panda', 0, true),
  (3027, 'Anel do Esqueleto', 0, true),
  (3028, 'Kit Kundun +1', 0, true),
  (3029, 'Kit Kundun +2', 0, true),
  (3030, 'Kit Kundun +3', 0, true),
  (3031, 'Kit Kundun +4', 0, true),
  (3032, 'Kit Kundun +5', 0, true),
  (3033, 'Devil Square', 0, true),
  (3034, 'Blood Castle', 0, true),
  (3035, 'Chaos Castle', 0, true),
  (3036, 'Poção de Cura Elite', 0, true),
  (3037, 'Poção de Mana Elite', 0, true),
  (3038, 'Poção de SD Elite', 0, true),
  (5000, '30 Joias da Bênção', 2, false),
  (5001, '30 Joias da Alma', 2, false),
  (5002, '10 Joias do Caos', 2, false),
  (5003, '10 Joias da Vida', 2, false),
  (5004, '10 Joias da Harmonia', 2, false),
  (5005, 'Kit Kundun +1', 2, false),
  (5006, 'Kit Kundun +2', 2, false),
  (5007, 'Kit Kundun +3', 2, false),
  (5008, 'Kit Kundun +4', 2, false),
  (5009, 'Kit Kundun +5', 2, false),
  (5010, 'Selo da Ascensão', 2, false),
  (5011, 'Selo da Riqueza', 2, false),
  (5012, 'Selo da Cura', 2, false),
  (5013, 'Selo da Divindade', 2, false),
  (5014, 'Selo Mestre Ascensão', 2, false),
  (5015, 'Selo Mestre Riqueza', 2, false),
  (5016, 'Aura de AG Máximo', 2, false),
  (5017, 'Aura de SD Máximo', 2, false),
  (5018, 'Kit PvP', 2, false),
  (5019, 'Pergaminho Rapidez', 2, false),
  (5020, 'Pergaminho Defesa', 2, false),
  (5021, 'Pergaminho Ira', 2, false),
  (5022, 'Pergaminho Magia', 2, false),
  (5023, 'Pergaminho Vida', 2, false),
  (5024, 'Pergaminho Mana', 2, false),
  (5025, 'Pergaminho Batalha', 2, false),
  (5026, 'Pergaminho Força', 2, false),
  (5027, 'Demônio', 2, false),
  (5028, 'Espírito do Guardião', 2, false),
  (5029, 'Mascote Panda', 2, false),
  (5030, 'Mascote Unicórnio', 2, false),
  (5031, 'Mascote Esqueleto', 2, false),
  (5032, 'Anel do Panda', 2, false),
  (5033, 'Anel do Esqueleto', 2, false),
  (5034, 'Pétala de Cerejeira', 2, false),
  (5035, 'Vinho de Cerejeira', 2, false),
  (5036, 'Bolo de Cerejeira', 2, false),
  (6000, '1 Fenrir Coin', 0, true),
  (6001, '5 Fenrir Coins', 0, true),
  (6002, '10 Fenrir Coins', 0, true),
  (6003, '50 Fenrir Coins', 0, true),
  (6004, '100 Fenrir Coins', 0, true),
  (7000, '50 Pontos Goblin', 0, false),
  (7001, '250 Pontos Goblin', 0, false),
  (7002, '500 Pontos Goblin', 0, false),
  (7003, '2.500 Pontos Goblin', 0, false),
  (7004, '5.000 Pontos Goblin', 0, false),
  (9000, 'Fora da venda', 0, false);
create temp table loja_produto (pacote int, produto int, opcao int, preco int, grupo int, numero int, nivel int, qtd int, dias int) on commit drop;
insert into loja_produto values
  (3000, 281, 349, 5, 14, 162, 0, 1, 0),
  (3001, 282, 350, 10, 14, 163, 0, 1, 0),
  (3002, 3069, 3690, 10, 14, 144, 0, 1, 0),
  (3003, 3083, 3830, 5, 13, 54, 1, 1, 0),
  (3004, 3008, 3080, 2, 13, 43, 0, 1, 1),
  (3005, 3009, 3090, 3, 13, 44, 0, 1, 1),
  (3006, 3010, 3100, 2, 13, 62, 0, 1, 1),
  (3007, 3011, 3110, 2, 13, 63, 0, 1, 1),
  (3008, 3012, 3120, 2, 13, 93, 0, 1, 1),
  (3009, 3013, 3130, 3, 13, 94, 0, 1, 1),
  (3010, 3014, 3140, 3, 13, 104, 0, 1, 1),
  (3011, 3015, 3150, 5, 13, 105, 0, 1, 1),
  (3012, 3082, 3820, 20, 14, 98, 1, 1, 1),
  (3013, 3016, 3160, 5, 14, 72, 0, 1, 1),
  (3014, 3017, 3170, 5, 14, 73, 0, 1, 1),
  (3015, 3018, 3180, 5, 14, 74, 0, 1, 1),
  (3016, 3019, 3190, 5, 14, 75, 0, 1, 1),
  (3017, 3020, 3200, 5, 14, 76, 0, 1, 1),
  (3018, 3021, 3210, 3, 14, 77, 0, 1, 1),
  (3019, 3022, 3220, 5, 14, 97, 0, 1, 1),
  (3020, 3023, 3230, 5, 14, 98, 0, 1, 1),
  (3021, 3024, 3240, 5, 13, 64, 0, 1, 0),
  (3022, 3025, 3250, 5, 13, 65, 0, 1, 0),
  (3023, 3026, 3260, 3, 13, 80, 0, 1, 0),
  (3024, 3027, 3270, 2, 13, 106, 0, 1, 0),
  (3025, 3028, 3280, 5, 13, 123, 0, 1, 0),
  (3026, 3029, 3290, 5, 13, 76, 0, 1, 0),
  (3027, 3030, 3300, 3, 13, 122, 0, 1, 0),
  (3028, 3072, 3720, 5, 14, 11, 8, 20, 0),
  (3028, 3072, 3721, 12, 14, 11, 8, 60, 0),
  (3029, 3073, 3730, 8, 14, 11, 9, 20, 0),
  (3029, 3073, 3731, 20, 14, 11, 9, 60, 0),
  (3030, 3074, 3740, 15, 14, 11, 10, 20, 0),
  (3030, 3074, 3741, 36, 14, 11, 10, 60, 0),
  (3031, 3075, 3750, 22, 14, 11, 11, 20, 0),
  (3031, 3075, 3751, 54, 14, 11, 11, 60, 0),
  (3032, 3076, 3760, 30, 14, 11, 12, 20, 0),
  (3032, 3076, 3761, 75, 14, 11, 12, 60, 0),
  (3033, 3031, 3310, 1, 13, 46, 0, 1, 0),
  (3034, 3032, 3320, 1, 13, 47, 0, 1, 0),
  (3035, 3071, 3710, 1, 13, 121, 0, 1, 0),
  (3036, 3033, 3330, 1, 14, 70, 0, 40, 0),
  (3037, 3034, 3340, 1, 14, 71, 0, 40, 0),
  (3038, 3035, 3350, 2, 14, 133, 0, 20, 0),
  (5000, 499, 578, 2000, 12, 30, 2, 1, 0),
  (5001, 500, 579, 2000, 12, 31, 2, 1, 0),
  (5002, 501, 580, 700, 12, 141, 0, 1, 0),
  (5003, 502, 581, 1800, 12, 136, 0, 1, 0),
  (5004, 503, 582, 3000, 12, 140, 0, 1, 0),
  (5005, 3077, 3770, 750, 14, 11, 8, 20, 0),
  (5005, 3077, 3771, 1800, 14, 11, 8, 60, 0),
  (5006, 3078, 3780, 1200, 14, 11, 9, 20, 0),
  (5006, 3078, 3781, 3000, 14, 11, 9, 60, 0),
  (5007, 3079, 3790, 2250, 14, 11, 10, 20, 0),
  (5007, 3079, 3791, 5400, 14, 11, 10, 60, 0),
  (5008, 3080, 3800, 3300, 14, 11, 11, 20, 0),
  (5008, 3080, 3801, 8100, 14, 11, 11, 60, 0),
  (5009, 3081, 3810, 4500, 14, 11, 12, 20, 0),
  (5009, 3081, 3811, 11250, 14, 11, 12, 60, 0),
  (5010, 3084, 3840, 300, 13, 43, 0, 1, 1),
  (5011, 3085, 3850, 450, 13, 44, 0, 1, 1),
  (5012, 3086, 3860, 300, 13, 62, 0, 1, 1),
  (5013, 3087, 3870, 300, 13, 63, 0, 1, 1),
  (5014, 3088, 3880, 300, 13, 93, 0, 1, 1),
  (5015, 3089, 3890, 450, 13, 94, 0, 1, 1),
  (5016, 3090, 3900, 450, 13, 104, 0, 1, 1),
  (5017, 3091, 3910, 750, 13, 105, 0, 1, 1),
  (5018, 3092, 3920, 3000, 14, 98, 1, 1, 1),
  (5019, 3093, 3930, 750, 14, 72, 0, 1, 1),
  (5020, 3094, 3940, 750, 14, 73, 0, 1, 1),
  (5021, 3095, 3950, 750, 14, 74, 0, 1, 1),
  (5022, 3096, 3960, 750, 14, 75, 0, 1, 1),
  (5023, 3097, 3970, 750, 14, 76, 0, 1, 1),
  (5024, 3098, 3980, 450, 14, 77, 0, 1, 1),
  (5025, 3099, 3990, 750, 14, 97, 0, 1, 1),
  (5026, 3100, 4000, 750, 14, 98, 0, 1, 1),
  (5027, 3101, 4010, 750, 13, 64, 0, 1, 0),
  (5028, 3102, 4020, 750, 13, 65, 0, 1, 0),
  (5029, 3103, 4030, 450, 13, 80, 0, 1, 0),
  (5030, 3104, 4040, 300, 13, 106, 0, 1, 0),
  (5031, 3105, 4050, 750, 13, 123, 0, 1, 0),
  (5032, 3106, 4060, 750, 13, 76, 0, 1, 0),
  (5033, 3107, 4070, 450, 13, 122, 0, 1, 0),
  (5034, 488, 567, 20, 14, 87, 0, 1, 0),
  (5035, 489, 568, 20, 14, 85, 0, 1, 0),
  (5036, 490, 569, 20, 14, 86, 0, 1, 0),
  (6000, 3049, 3490, 1, 14, 120, 3, 1, 0),
  (6001, 3050, 3500, 5, 14, 120, 3, 5, 0),
  (6002, 3051, 3510, 10, 14, 120, 3, 10, 0),
  (6003, 3052, 3520, 50, 14, 120, 3, 50, 0),
  (6004, 3053, 3530, 100, 14, 120, 3, 100, 0),
  (7000, 3064, 3640, 1, 14, 120, 2, 50, 0),
  (7001, 3065, 3650, 5, 14, 120, 2, 250, 0),
  (7002, 3066, 3660, 10, 14, 120, 2, 500, 0),
  (7003, 3067, 3670, 50, 14, 120, 2, 2500, 0),
  (7004, 3068, 3680, 100, 14, 120, 2, 5000, 0),
  (9000, 284, 353, 2, 14, 169, 0, 1, 0),
  (9000, 559, 646, 400, 14, 11, 8, 1, 0),
  (9000, 559, 8002, 800, 14, 11, 8, 2, 0),
  (9000, 559, 8003, 1200, 14, 11, 8, 3, 0),
  (9000, 559, 8004, 1600, 14, 11, 8, 4, 0),
  (9000, 559, 8005, 2000, 14, 11, 8, 5, 0),
  (9000, 559, 8006, 2400, 14, 11, 8, 6, 0),
  (9000, 559, 8007, 2800, 14, 11, 8, 7, 0),
  (9000, 559, 8008, 3200, 14, 11, 8, 8, 0),
  (9000, 559, 8009, 3600, 14, 11, 8, 9, 0),
  (9000, 559, 8010, 4000, 14, 11, 8, 10, 0),
  (9000, 559, 8011, 4400, 14, 11, 8, 11, 0),
  (9000, 559, 8012, 4800, 14, 11, 8, 12, 0),
  (9000, 559, 8013, 5200, 14, 11, 8, 13, 0),
  (9000, 559, 8014, 5600, 14, 11, 8, 14, 0),
  (9000, 559, 8015, 6000, 14, 11, 8, 15, 0),
  (9000, 559, 8016, 6400, 14, 11, 8, 16, 0),
  (9000, 559, 8017, 6800, 14, 11, 8, 17, 0),
  (9000, 559, 8018, 7200, 14, 11, 8, 18, 0),
  (9000, 559, 8019, 7600, 14, 11, 8, 19, 0),
  (9000, 559, 8020, 8000, 14, 11, 8, 20, 0),
  (9000, 559, 8021, 8400, 14, 11, 8, 21, 0),
  (9000, 559, 8022, 8800, 14, 11, 8, 22, 0),
  (9000, 559, 8023, 9200, 14, 11, 8, 23, 0),
  (9000, 559, 8024, 9600, 14, 11, 8, 24, 0),
  (9000, 559, 8025, 10000, 14, 11, 8, 25, 0),
  (9000, 559, 8026, 10400, 14, 11, 8, 26, 0),
  (9000, 559, 8027, 10800, 14, 11, 8, 27, 0),
  (9000, 559, 8028, 11200, 14, 11, 8, 28, 0),
  (9000, 559, 8029, 11600, 14, 11, 8, 29, 0),
  (9000, 559, 8030, 12000, 14, 11, 8, 30, 0),
  (9000, 559, 8031, 12400, 14, 11, 8, 31, 0),
  (9000, 559, 8032, 12800, 14, 11, 8, 32, 0),
  (9000, 559, 8033, 13200, 14, 11, 8, 33, 0),
  (9000, 559, 8034, 13600, 14, 11, 8, 34, 0),
  (9000, 559, 8035, 14000, 14, 11, 8, 35, 0),
  (9000, 559, 8036, 14400, 14, 11, 8, 36, 0),
  (9000, 559, 8037, 14800, 14, 11, 8, 37, 0),
  (9000, 559, 8038, 15200, 14, 11, 8, 38, 0),
  (9000, 559, 8039, 15600, 14, 11, 8, 39, 0),
  (9000, 559, 8040, 16000, 14, 11, 8, 40, 0),
  (9000, 559, 8041, 16400, 14, 11, 8, 41, 0),
  (9000, 559, 8042, 16800, 14, 11, 8, 42, 0),
  (9000, 559, 8043, 17200, 14, 11, 8, 43, 0),
  (9000, 559, 8044, 17600, 14, 11, 8, 44, 0),
  (9000, 559, 8045, 18000, 14, 11, 8, 45, 0),
  (9000, 559, 8046, 18400, 14, 11, 8, 46, 0),
  (9000, 559, 8047, 18800, 14, 11, 8, 47, 0),
  (9000, 559, 8048, 19200, 14, 11, 8, 48, 0),
  (9000, 559, 8049, 19600, 14, 11, 8, 49, 0),
  (9000, 559, 8050, 20000, 14, 11, 8, 50, 0),
  (9000, 559, 8051, 20400, 14, 11, 8, 51, 0),
  (9000, 559, 8052, 20800, 14, 11, 8, 52, 0),
  (9000, 559, 8053, 21200, 14, 11, 8, 53, 0),
  (9000, 559, 8054, 21600, 14, 11, 8, 54, 0),
  (9000, 559, 8055, 22000, 14, 11, 8, 55, 0),
  (9000, 559, 8056, 22400, 14, 11, 8, 56, 0),
  (9000, 559, 8057, 22800, 14, 11, 8, 57, 0),
  (9000, 559, 8058, 23200, 14, 11, 8, 58, 0),
  (9000, 559, 8059, 23600, 14, 11, 8, 59, 0),
  (9000, 559, 8060, 24000, 14, 11, 8, 60, 0),
  (9000, 559, 8061, 24400, 14, 11, 8, 61, 0),
  (9000, 559, 8062, 24800, 14, 11, 8, 62, 0),
  (9000, 559, 8063, 25200, 14, 11, 8, 63, 0),
  (9000, 559, 8064, 25600, 14, 11, 8, 64, 0),
  (9000, 559, 8065, 26000, 14, 11, 8, 65, 0),
  (9000, 559, 8066, 26400, 14, 11, 8, 66, 0),
  (9000, 559, 8067, 26800, 14, 11, 8, 67, 0),
  (9000, 559, 8068, 27200, 14, 11, 8, 68, 0),
  (9000, 559, 8069, 27600, 14, 11, 8, 69, 0),
  (9000, 559, 8070, 28000, 14, 11, 8, 70, 0),
  (9000, 559, 8071, 28400, 14, 11, 8, 71, 0),
  (9000, 559, 8072, 28800, 14, 11, 8, 72, 0),
  (9000, 559, 8073, 29200, 14, 11, 8, 73, 0),
  (9000, 559, 8074, 29600, 14, 11, 8, 74, 0),
  (9000, 559, 8075, 30000, 14, 11, 8, 75, 0),
  (9000, 559, 8076, 30400, 14, 11, 8, 76, 0),
  (9000, 559, 8077, 30800, 14, 11, 8, 77, 0),
  (9000, 559, 8078, 31200, 14, 11, 8, 78, 0),
  (9000, 559, 8079, 31600, 14, 11, 8, 79, 0),
  (9000, 559, 8080, 32000, 14, 11, 8, 80, 0),
  (9000, 559, 8081, 32400, 14, 11, 8, 81, 0),
  (9000, 559, 8082, 32800, 14, 11, 8, 82, 0),
  (9000, 559, 8083, 33200, 14, 11, 8, 83, 0),
  (9000, 559, 8084, 33600, 14, 11, 8, 84, 0),
  (9000, 559, 8085, 34000, 14, 11, 8, 85, 0),
  (9000, 559, 8086, 34400, 14, 11, 8, 86, 0),
  (9000, 559, 8087, 34800, 14, 11, 8, 87, 0),
  (9000, 559, 8088, 35200, 14, 11, 8, 88, 0),
  (9000, 559, 8089, 35600, 14, 11, 8, 89, 0),
  (9000, 559, 8090, 36000, 14, 11, 8, 90, 0),
  (9000, 559, 8091, 36400, 14, 11, 8, 91, 0),
  (9000, 559, 8092, 36800, 14, 11, 8, 92, 0),
  (9000, 559, 8093, 37200, 14, 11, 8, 93, 0),
  (9000, 559, 8094, 37600, 14, 11, 8, 94, 0),
  (9000, 559, 8095, 38000, 14, 11, 8, 95, 0),
  (9000, 559, 8096, 38400, 14, 11, 8, 96, 0),
  (9000, 559, 8097, 38800, 14, 11, 8, 97, 0),
  (9000, 559, 8098, 39200, 14, 11, 8, 98, 0),
  (9000, 559, 8099, 39600, 14, 11, 8, 99, 0),
  (9000, 559, 8100, 40000, 14, 11, 8, 100, 0),
  (9000, 559, 8101, 40400, 14, 11, 8, 101, 0),
  (9000, 559, 8102, 40800, 14, 11, 8, 102, 0),
  (9000, 559, 8103, 41200, 14, 11, 8, 103, 0),
  (9000, 559, 8104, 41600, 14, 11, 8, 104, 0),
  (9000, 559, 8105, 42000, 14, 11, 8, 105, 0),
  (9000, 559, 8106, 42400, 14, 11, 8, 106, 0),
  (9000, 559, 8107, 42800, 14, 11, 8, 107, 0),
  (9000, 559, 8108, 43200, 14, 11, 8, 108, 0),
  (9000, 559, 8109, 43600, 14, 11, 8, 109, 0),
  (9000, 559, 8110, 44000, 14, 11, 8, 110, 0),
  (9000, 559, 8111, 44400, 14, 11, 8, 111, 0),
  (9000, 559, 8112, 44800, 14, 11, 8, 112, 0),
  (9000, 559, 8113, 45200, 14, 11, 8, 113, 0),
  (9000, 559, 8114, 45600, 14, 11, 8, 114, 0),
  (9000, 559, 8115, 46000, 14, 11, 8, 115, 0),
  (9000, 559, 8116, 46400, 14, 11, 8, 116, 0),
  (9000, 559, 8117, 46800, 14, 11, 8, 117, 0),
  (9000, 559, 8118, 47200, 14, 11, 8, 118, 0),
  (9000, 559, 8119, 47600, 14, 11, 8, 119, 0),
  (9000, 559, 8120, 48000, 14, 11, 8, 120, 0),
  (9000, 560, 647, 800, 14, 11, 9, 1, 0),
  (9000, 560, 8202, 1600, 14, 11, 9, 2, 0),
  (9000, 560, 8203, 2400, 14, 11, 9, 3, 0),
  (9000, 560, 8204, 3200, 14, 11, 9, 4, 0),
  (9000, 560, 8205, 4000, 14, 11, 9, 5, 0),
  (9000, 560, 8206, 4800, 14, 11, 9, 6, 0),
  (9000, 560, 8207, 5600, 14, 11, 9, 7, 0),
  (9000, 560, 8208, 6400, 14, 11, 9, 8, 0),
  (9000, 560, 8209, 7200, 14, 11, 9, 9, 0),
  (9000, 560, 8210, 8000, 14, 11, 9, 10, 0),
  (9000, 560, 8211, 8800, 14, 11, 9, 11, 0),
  (9000, 560, 8212, 9600, 14, 11, 9, 12, 0),
  (9000, 560, 8213, 10400, 14, 11, 9, 13, 0),
  (9000, 560, 8214, 11200, 14, 11, 9, 14, 0),
  (9000, 560, 8215, 12000, 14, 11, 9, 15, 0),
  (9000, 560, 8216, 12800, 14, 11, 9, 16, 0),
  (9000, 560, 8217, 13600, 14, 11, 9, 17, 0),
  (9000, 560, 8218, 14400, 14, 11, 9, 18, 0),
  (9000, 560, 8219, 15200, 14, 11, 9, 19, 0),
  (9000, 560, 8220, 16000, 14, 11, 9, 20, 0),
  (9000, 560, 8221, 16800, 14, 11, 9, 21, 0),
  (9000, 560, 8222, 17600, 14, 11, 9, 22, 0),
  (9000, 560, 8223, 18400, 14, 11, 9, 23, 0),
  (9000, 560, 8224, 19200, 14, 11, 9, 24, 0),
  (9000, 560, 8225, 20000, 14, 11, 9, 25, 0),
  (9000, 560, 8226, 20800, 14, 11, 9, 26, 0),
  (9000, 560, 8227, 21600, 14, 11, 9, 27, 0),
  (9000, 560, 8228, 22400, 14, 11, 9, 28, 0),
  (9000, 560, 8229, 23200, 14, 11, 9, 29, 0),
  (9000, 560, 8230, 24000, 14, 11, 9, 30, 0),
  (9000, 560, 8231, 24800, 14, 11, 9, 31, 0),
  (9000, 560, 8232, 25600, 14, 11, 9, 32, 0),
  (9000, 560, 8233, 26400, 14, 11, 9, 33, 0),
  (9000, 560, 8234, 27200, 14, 11, 9, 34, 0),
  (9000, 560, 8235, 28000, 14, 11, 9, 35, 0),
  (9000, 560, 8236, 28800, 14, 11, 9, 36, 0),
  (9000, 560, 8237, 29600, 14, 11, 9, 37, 0),
  (9000, 560, 8238, 30400, 14, 11, 9, 38, 0),
  (9000, 560, 8239, 31200, 14, 11, 9, 39, 0),
  (9000, 560, 8240, 32000, 14, 11, 9, 40, 0),
  (9000, 560, 8241, 32800, 14, 11, 9, 41, 0),
  (9000, 560, 8242, 33600, 14, 11, 9, 42, 0),
  (9000, 560, 8243, 34400, 14, 11, 9, 43, 0),
  (9000, 560, 8244, 35200, 14, 11, 9, 44, 0),
  (9000, 560, 8245, 36000, 14, 11, 9, 45, 0),
  (9000, 560, 8246, 36800, 14, 11, 9, 46, 0),
  (9000, 560, 8247, 37600, 14, 11, 9, 47, 0),
  (9000, 560, 8248, 38400, 14, 11, 9, 48, 0),
  (9000, 560, 8249, 39200, 14, 11, 9, 49, 0),
  (9000, 560, 8250, 40000, 14, 11, 9, 50, 0),
  (9000, 560, 8251, 40800, 14, 11, 9, 51, 0),
  (9000, 560, 8252, 41600, 14, 11, 9, 52, 0),
  (9000, 560, 8253, 42400, 14, 11, 9, 53, 0),
  (9000, 560, 8254, 43200, 14, 11, 9, 54, 0),
  (9000, 560, 8255, 44000, 14, 11, 9, 55, 0),
  (9000, 560, 8256, 44800, 14, 11, 9, 56, 0),
  (9000, 560, 8257, 45600, 14, 11, 9, 57, 0),
  (9000, 560, 8258, 46400, 14, 11, 9, 58, 0),
  (9000, 560, 8259, 47200, 14, 11, 9, 59, 0),
  (9000, 560, 8260, 48000, 14, 11, 9, 60, 0),
  (9000, 560, 8261, 48800, 14, 11, 9, 61, 0),
  (9000, 560, 8262, 49600, 14, 11, 9, 62, 0),
  (9000, 560, 8263, 50400, 14, 11, 9, 63, 0),
  (9000, 560, 8264, 51200, 14, 11, 9, 64, 0),
  (9000, 560, 8265, 52000, 14, 11, 9, 65, 0),
  (9000, 560, 8266, 52800, 14, 11, 9, 66, 0),
  (9000, 560, 8267, 53600, 14, 11, 9, 67, 0),
  (9000, 560, 8268, 54400, 14, 11, 9, 68, 0),
  (9000, 560, 8269, 55200, 14, 11, 9, 69, 0),
  (9000, 560, 8270, 56000, 14, 11, 9, 70, 0),
  (9000, 560, 8271, 56800, 14, 11, 9, 71, 0),
  (9000, 560, 8272, 57600, 14, 11, 9, 72, 0),
  (9000, 560, 8273, 58400, 14, 11, 9, 73, 0),
  (9000, 560, 8274, 59200, 14, 11, 9, 74, 0),
  (9000, 560, 8275, 60000, 14, 11, 9, 75, 0),
  (9000, 560, 8276, 60800, 14, 11, 9, 76, 0),
  (9000, 560, 8277, 61600, 14, 11, 9, 77, 0),
  (9000, 560, 8278, 62400, 14, 11, 9, 78, 0),
  (9000, 560, 8279, 63200, 14, 11, 9, 79, 0),
  (9000, 560, 8280, 64000, 14, 11, 9, 80, 0),
  (9000, 560, 8281, 64800, 14, 11, 9, 81, 0),
  (9000, 560, 8282, 65600, 14, 11, 9, 82, 0),
  (9000, 560, 8283, 66400, 14, 11, 9, 83, 0),
  (9000, 560, 8284, 67200, 14, 11, 9, 84, 0),
  (9000, 560, 8285, 68000, 14, 11, 9, 85, 0),
  (9000, 560, 8286, 68800, 14, 11, 9, 86, 0),
  (9000, 560, 8287, 69600, 14, 11, 9, 87, 0),
  (9000, 560, 8288, 70400, 14, 11, 9, 88, 0),
  (9000, 560, 8289, 71200, 14, 11, 9, 89, 0),
  (9000, 560, 8290, 72000, 14, 11, 9, 90, 0),
  (9000, 560, 8291, 72800, 14, 11, 9, 91, 0),
  (9000, 560, 8292, 73600, 14, 11, 9, 92, 0),
  (9000, 560, 8293, 74400, 14, 11, 9, 93, 0),
  (9000, 560, 8294, 75200, 14, 11, 9, 94, 0),
  (9000, 560, 8295, 76000, 14, 11, 9, 95, 0),
  (9000, 560, 8296, 76800, 14, 11, 9, 96, 0),
  (9000, 560, 8297, 77600, 14, 11, 9, 97, 0),
  (9000, 560, 8298, 78400, 14, 11, 9, 98, 0),
  (9000, 560, 8299, 79200, 14, 11, 9, 99, 0),
  (9000, 560, 8300, 80000, 14, 11, 9, 100, 0),
  (9000, 560, 8301, 80800, 14, 11, 9, 101, 0),
  (9000, 560, 8302, 81600, 14, 11, 9, 102, 0),
  (9000, 560, 8303, 82400, 14, 11, 9, 103, 0),
  (9000, 560, 8304, 83200, 14, 11, 9, 104, 0),
  (9000, 560, 8305, 84000, 14, 11, 9, 105, 0),
  (9000, 560, 8306, 84800, 14, 11, 9, 106, 0),
  (9000, 560, 8307, 85600, 14, 11, 9, 107, 0),
  (9000, 560, 8308, 86400, 14, 11, 9, 108, 0),
  (9000, 560, 8309, 87200, 14, 11, 9, 109, 0),
  (9000, 560, 8310, 88000, 14, 11, 9, 110, 0),
  (9000, 560, 8311, 88800, 14, 11, 9, 111, 0),
  (9000, 560, 8312, 89600, 14, 11, 9, 112, 0),
  (9000, 560, 8313, 90400, 14, 11, 9, 113, 0),
  (9000, 560, 8314, 91200, 14, 11, 9, 114, 0),
  (9000, 560, 8315, 92000, 14, 11, 9, 115, 0),
  (9000, 560, 8316, 92800, 14, 11, 9, 116, 0),
  (9000, 560, 8317, 93600, 14, 11, 9, 117, 0),
  (9000, 560, 8318, 94400, 14, 11, 9, 118, 0),
  (9000, 560, 8319, 95200, 14, 11, 9, 119, 0),
  (9000, 560, 8320, 96000, 14, 11, 9, 120, 0),
  (9000, 561, 648, 1600, 14, 11, 10, 1, 0),
  (9000, 561, 8402, 3200, 14, 11, 10, 2, 0),
  (9000, 561, 8403, 4800, 14, 11, 10, 3, 0),
  (9000, 561, 8404, 6400, 14, 11, 10, 4, 0),
  (9000, 561, 8405, 8000, 14, 11, 10, 5, 0),
  (9000, 561, 8406, 9600, 14, 11, 10, 6, 0),
  (9000, 561, 8407, 11200, 14, 11, 10, 7, 0),
  (9000, 561, 8408, 12800, 14, 11, 10, 8, 0),
  (9000, 561, 8409, 14400, 14, 11, 10, 9, 0),
  (9000, 561, 8410, 16000, 14, 11, 10, 10, 0),
  (9000, 561, 8411, 17600, 14, 11, 10, 11, 0),
  (9000, 561, 8412, 19200, 14, 11, 10, 12, 0),
  (9000, 561, 8413, 20800, 14, 11, 10, 13, 0),
  (9000, 561, 8414, 22400, 14, 11, 10, 14, 0),
  (9000, 561, 8415, 24000, 14, 11, 10, 15, 0),
  (9000, 561, 8416, 25600, 14, 11, 10, 16, 0),
  (9000, 561, 8417, 27200, 14, 11, 10, 17, 0),
  (9000, 561, 8418, 28800, 14, 11, 10, 18, 0),
  (9000, 561, 8419, 30400, 14, 11, 10, 19, 0),
  (9000, 561, 8420, 32000, 14, 11, 10, 20, 0),
  (9000, 561, 8421, 33600, 14, 11, 10, 21, 0),
  (9000, 561, 8422, 35200, 14, 11, 10, 22, 0),
  (9000, 561, 8423, 36800, 14, 11, 10, 23, 0),
  (9000, 561, 8424, 38400, 14, 11, 10, 24, 0),
  (9000, 561, 8425, 40000, 14, 11, 10, 25, 0),
  (9000, 561, 8426, 41600, 14, 11, 10, 26, 0),
  (9000, 561, 8427, 43200, 14, 11, 10, 27, 0),
  (9000, 561, 8428, 44800, 14, 11, 10, 28, 0),
  (9000, 561, 8429, 46400, 14, 11, 10, 29, 0),
  (9000, 561, 8430, 48000, 14, 11, 10, 30, 0),
  (9000, 561, 8431, 49600, 14, 11, 10, 31, 0),
  (9000, 561, 8432, 51200, 14, 11, 10, 32, 0),
  (9000, 561, 8433, 52800, 14, 11, 10, 33, 0),
  (9000, 561, 8434, 54400, 14, 11, 10, 34, 0),
  (9000, 561, 8435, 56000, 14, 11, 10, 35, 0),
  (9000, 561, 8436, 57600, 14, 11, 10, 36, 0),
  (9000, 561, 8437, 59200, 14, 11, 10, 37, 0),
  (9000, 561, 8438, 60800, 14, 11, 10, 38, 0),
  (9000, 561, 8439, 62400, 14, 11, 10, 39, 0),
  (9000, 561, 8440, 64000, 14, 11, 10, 40, 0),
  (9000, 561, 8441, 65600, 14, 11, 10, 41, 0),
  (9000, 561, 8442, 67200, 14, 11, 10, 42, 0),
  (9000, 561, 8443, 68800, 14, 11, 10, 43, 0),
  (9000, 561, 8444, 70400, 14, 11, 10, 44, 0),
  (9000, 561, 8445, 72000, 14, 11, 10, 45, 0),
  (9000, 561, 8446, 73600, 14, 11, 10, 46, 0),
  (9000, 561, 8447, 75200, 14, 11, 10, 47, 0),
  (9000, 561, 8448, 76800, 14, 11, 10, 48, 0),
  (9000, 561, 8449, 78400, 14, 11, 10, 49, 0),
  (9000, 561, 8450, 80000, 14, 11, 10, 50, 0),
  (9000, 561, 8451, 81600, 14, 11, 10, 51, 0),
  (9000, 561, 8452, 83200, 14, 11, 10, 52, 0),
  (9000, 561, 8453, 84800, 14, 11, 10, 53, 0),
  (9000, 561, 8454, 86400, 14, 11, 10, 54, 0),
  (9000, 561, 8455, 88000, 14, 11, 10, 55, 0),
  (9000, 561, 8456, 89600, 14, 11, 10, 56, 0),
  (9000, 561, 8457, 91200, 14, 11, 10, 57, 0),
  (9000, 561, 8458, 92800, 14, 11, 10, 58, 0),
  (9000, 561, 8459, 94400, 14, 11, 10, 59, 0),
  (9000, 561, 8460, 96000, 14, 11, 10, 60, 0),
  (9000, 561, 8461, 97600, 14, 11, 10, 61, 0),
  (9000, 561, 8462, 99200, 14, 11, 10, 62, 0),
  (9000, 561, 8463, 100800, 14, 11, 10, 63, 0),
  (9000, 561, 8464, 102400, 14, 11, 10, 64, 0),
  (9000, 561, 8465, 104000, 14, 11, 10, 65, 0),
  (9000, 561, 8466, 105600, 14, 11, 10, 66, 0),
  (9000, 561, 8467, 107200, 14, 11, 10, 67, 0),
  (9000, 561, 8468, 108800, 14, 11, 10, 68, 0),
  (9000, 561, 8469, 110400, 14, 11, 10, 69, 0),
  (9000, 561, 8470, 112000, 14, 11, 10, 70, 0),
  (9000, 561, 8471, 113600, 14, 11, 10, 71, 0),
  (9000, 561, 8472, 115200, 14, 11, 10, 72, 0),
  (9000, 561, 8473, 116800, 14, 11, 10, 73, 0),
  (9000, 561, 8474, 118400, 14, 11, 10, 74, 0),
  (9000, 561, 8475, 120000, 14, 11, 10, 75, 0),
  (9000, 561, 8476, 121600, 14, 11, 10, 76, 0),
  (9000, 561, 8477, 123200, 14, 11, 10, 77, 0),
  (9000, 561, 8478, 124800, 14, 11, 10, 78, 0),
  (9000, 561, 8479, 126400, 14, 11, 10, 79, 0),
  (9000, 561, 8480, 128000, 14, 11, 10, 80, 0),
  (9000, 561, 8481, 129600, 14, 11, 10, 81, 0),
  (9000, 561, 8482, 131200, 14, 11, 10, 82, 0),
  (9000, 561, 8483, 132800, 14, 11, 10, 83, 0),
  (9000, 561, 8484, 134400, 14, 11, 10, 84, 0),
  (9000, 561, 8485, 136000, 14, 11, 10, 85, 0),
  (9000, 561, 8486, 137600, 14, 11, 10, 86, 0),
  (9000, 561, 8487, 139200, 14, 11, 10, 87, 0),
  (9000, 561, 8488, 140800, 14, 11, 10, 88, 0),
  (9000, 561, 8489, 142400, 14, 11, 10, 89, 0),
  (9000, 561, 8490, 144000, 14, 11, 10, 90, 0),
  (9000, 561, 8491, 145600, 14, 11, 10, 91, 0),
  (9000, 561, 8492, 147200, 14, 11, 10, 92, 0),
  (9000, 561, 8493, 148800, 14, 11, 10, 93, 0),
  (9000, 561, 8494, 150400, 14, 11, 10, 94, 0),
  (9000, 561, 8495, 152000, 14, 11, 10, 95, 0),
  (9000, 561, 8496, 153600, 14, 11, 10, 96, 0),
  (9000, 561, 8497, 155200, 14, 11, 10, 97, 0),
  (9000, 561, 8498, 156800, 14, 11, 10, 98, 0),
  (9000, 561, 8499, 158400, 14, 11, 10, 99, 0),
  (9000, 561, 8500, 160000, 14, 11, 10, 100, 0),
  (9000, 561, 8501, 161600, 14, 11, 10, 101, 0),
  (9000, 561, 8502, 163200, 14, 11, 10, 102, 0),
  (9000, 561, 8503, 164800, 14, 11, 10, 103, 0),
  (9000, 561, 8504, 166400, 14, 11, 10, 104, 0),
  (9000, 561, 8505, 168000, 14, 11, 10, 105, 0),
  (9000, 561, 8506, 169600, 14, 11, 10, 106, 0),
  (9000, 561, 8507, 171200, 14, 11, 10, 107, 0),
  (9000, 561, 8508, 172800, 14, 11, 10, 108, 0),
  (9000, 561, 8509, 174400, 14, 11, 10, 109, 0),
  (9000, 561, 8510, 176000, 14, 11, 10, 110, 0),
  (9000, 561, 8511, 177600, 14, 11, 10, 111, 0),
  (9000, 561, 8512, 179200, 14, 11, 10, 112, 0),
  (9000, 561, 8513, 180800, 14, 11, 10, 113, 0),
  (9000, 561, 8514, 182400, 14, 11, 10, 114, 0),
  (9000, 561, 8515, 184000, 14, 11, 10, 115, 0),
  (9000, 561, 8516, 185600, 14, 11, 10, 116, 0),
  (9000, 561, 8517, 187200, 14, 11, 10, 117, 0),
  (9000, 561, 8518, 188800, 14, 11, 10, 118, 0),
  (9000, 561, 8519, 190400, 14, 11, 10, 119, 0),
  (9000, 561, 8520, 192000, 14, 11, 10, 120, 0),
  (9000, 562, 649, 2400, 14, 11, 11, 1, 0),
  (9000, 562, 8602, 4800, 14, 11, 11, 2, 0),
  (9000, 562, 8603, 7200, 14, 11, 11, 3, 0),
  (9000, 562, 8604, 9600, 14, 11, 11, 4, 0),
  (9000, 562, 8605, 12000, 14, 11, 11, 5, 0),
  (9000, 562, 8606, 14400, 14, 11, 11, 6, 0),
  (9000, 562, 8607, 16800, 14, 11, 11, 7, 0),
  (9000, 562, 8608, 19200, 14, 11, 11, 8, 0),
  (9000, 562, 8609, 21600, 14, 11, 11, 9, 0),
  (9000, 562, 8610, 24000, 14, 11, 11, 10, 0),
  (9000, 562, 8611, 26400, 14, 11, 11, 11, 0),
  (9000, 562, 8612, 28800, 14, 11, 11, 12, 0),
  (9000, 562, 8613, 31200, 14, 11, 11, 13, 0),
  (9000, 562, 8614, 33600, 14, 11, 11, 14, 0),
  (9000, 562, 8615, 36000, 14, 11, 11, 15, 0),
  (9000, 562, 8616, 38400, 14, 11, 11, 16, 0),
  (9000, 562, 8617, 40800, 14, 11, 11, 17, 0),
  (9000, 562, 8618, 43200, 14, 11, 11, 18, 0),
  (9000, 562, 8619, 45600, 14, 11, 11, 19, 0),
  (9000, 562, 8620, 48000, 14, 11, 11, 20, 0),
  (9000, 562, 8621, 50400, 14, 11, 11, 21, 0),
  (9000, 562, 8622, 52800, 14, 11, 11, 22, 0),
  (9000, 562, 8623, 55200, 14, 11, 11, 23, 0),
  (9000, 562, 8624, 57600, 14, 11, 11, 24, 0),
  (9000, 562, 8625, 60000, 14, 11, 11, 25, 0),
  (9000, 562, 8626, 62400, 14, 11, 11, 26, 0),
  (9000, 562, 8627, 64800, 14, 11, 11, 27, 0),
  (9000, 562, 8628, 67200, 14, 11, 11, 28, 0),
  (9000, 562, 8629, 69600, 14, 11, 11, 29, 0),
  (9000, 562, 8630, 72000, 14, 11, 11, 30, 0),
  (9000, 562, 8631, 74400, 14, 11, 11, 31, 0),
  (9000, 562, 8632, 76800, 14, 11, 11, 32, 0),
  (9000, 562, 8633, 79200, 14, 11, 11, 33, 0),
  (9000, 562, 8634, 81600, 14, 11, 11, 34, 0),
  (9000, 562, 8635, 84000, 14, 11, 11, 35, 0),
  (9000, 562, 8636, 86400, 14, 11, 11, 36, 0),
  (9000, 562, 8637, 88800, 14, 11, 11, 37, 0),
  (9000, 562, 8638, 91200, 14, 11, 11, 38, 0),
  (9000, 562, 8639, 93600, 14, 11, 11, 39, 0),
  (9000, 562, 8640, 96000, 14, 11, 11, 40, 0),
  (9000, 562, 8641, 98400, 14, 11, 11, 41, 0),
  (9000, 562, 8642, 100800, 14, 11, 11, 42, 0),
  (9000, 562, 8643, 103200, 14, 11, 11, 43, 0),
  (9000, 562, 8644, 105600, 14, 11, 11, 44, 0),
  (9000, 562, 8645, 108000, 14, 11, 11, 45, 0),
  (9000, 562, 8646, 110400, 14, 11, 11, 46, 0),
  (9000, 562, 8647, 112800, 14, 11, 11, 47, 0),
  (9000, 562, 8648, 115200, 14, 11, 11, 48, 0),
  (9000, 562, 8649, 117600, 14, 11, 11, 49, 0),
  (9000, 562, 8650, 120000, 14, 11, 11, 50, 0),
  (9000, 562, 8651, 122400, 14, 11, 11, 51, 0),
  (9000, 562, 8652, 124800, 14, 11, 11, 52, 0),
  (9000, 562, 8653, 127200, 14, 11, 11, 53, 0),
  (9000, 562, 8654, 129600, 14, 11, 11, 54, 0),
  (9000, 562, 8655, 132000, 14, 11, 11, 55, 0),
  (9000, 562, 8656, 134400, 14, 11, 11, 56, 0),
  (9000, 562, 8657, 136800, 14, 11, 11, 57, 0),
  (9000, 562, 8658, 139200, 14, 11, 11, 58, 0),
  (9000, 562, 8659, 141600, 14, 11, 11, 59, 0),
  (9000, 562, 8660, 144000, 14, 11, 11, 60, 0),
  (9000, 562, 8661, 146400, 14, 11, 11, 61, 0),
  (9000, 562, 8662, 148800, 14, 11, 11, 62, 0),
  (9000, 562, 8663, 151200, 14, 11, 11, 63, 0),
  (9000, 562, 8664, 153600, 14, 11, 11, 64, 0),
  (9000, 562, 8665, 156000, 14, 11, 11, 65, 0),
  (9000, 562, 8666, 158400, 14, 11, 11, 66, 0),
  (9000, 562, 8667, 160800, 14, 11, 11, 67, 0),
  (9000, 562, 8668, 163200, 14, 11, 11, 68, 0),
  (9000, 562, 8669, 165600, 14, 11, 11, 69, 0),
  (9000, 562, 8670, 168000, 14, 11, 11, 70, 0),
  (9000, 562, 8671, 170400, 14, 11, 11, 71, 0),
  (9000, 562, 8672, 172800, 14, 11, 11, 72, 0),
  (9000, 562, 8673, 175200, 14, 11, 11, 73, 0),
  (9000, 562, 8674, 177600, 14, 11, 11, 74, 0),
  (9000, 562, 8675, 180000, 14, 11, 11, 75, 0),
  (9000, 562, 8676, 182400, 14, 11, 11, 76, 0),
  (9000, 562, 8677, 184800, 14, 11, 11, 77, 0),
  (9000, 562, 8678, 187200, 14, 11, 11, 78, 0),
  (9000, 562, 8679, 189600, 14, 11, 11, 79, 0),
  (9000, 562, 8680, 192000, 14, 11, 11, 80, 0),
  (9000, 562, 8681, 194400, 14, 11, 11, 81, 0),
  (9000, 562, 8682, 196800, 14, 11, 11, 82, 0),
  (9000, 562, 8683, 199200, 14, 11, 11, 83, 0),
  (9000, 562, 8684, 201600, 14, 11, 11, 84, 0),
  (9000, 562, 8685, 204000, 14, 11, 11, 85, 0),
  (9000, 562, 8686, 206400, 14, 11, 11, 86, 0),
  (9000, 562, 8687, 208800, 14, 11, 11, 87, 0),
  (9000, 562, 8688, 211200, 14, 11, 11, 88, 0),
  (9000, 562, 8689, 213600, 14, 11, 11, 89, 0),
  (9000, 562, 8690, 216000, 14, 11, 11, 90, 0),
  (9000, 562, 8691, 218400, 14, 11, 11, 91, 0),
  (9000, 562, 8692, 220800, 14, 11, 11, 92, 0),
  (9000, 562, 8693, 223200, 14, 11, 11, 93, 0),
  (9000, 562, 8694, 225600, 14, 11, 11, 94, 0),
  (9000, 562, 8695, 228000, 14, 11, 11, 95, 0),
  (9000, 562, 8696, 230400, 14, 11, 11, 96, 0),
  (9000, 562, 8697, 232800, 14, 11, 11, 97, 0),
  (9000, 562, 8698, 235200, 14, 11, 11, 98, 0),
  (9000, 562, 8699, 237600, 14, 11, 11, 99, 0),
  (9000, 562, 8700, 240000, 14, 11, 11, 100, 0),
  (9000, 562, 8701, 242400, 14, 11, 11, 101, 0),
  (9000, 562, 8702, 244800, 14, 11, 11, 102, 0),
  (9000, 562, 8703, 247200, 14, 11, 11, 103, 0),
  (9000, 562, 8704, 249600, 14, 11, 11, 104, 0),
  (9000, 562, 8705, 252000, 14, 11, 11, 105, 0),
  (9000, 562, 8706, 254400, 14, 11, 11, 106, 0),
  (9000, 562, 8707, 256800, 14, 11, 11, 107, 0),
  (9000, 562, 8708, 259200, 14, 11, 11, 108, 0),
  (9000, 562, 8709, 261600, 14, 11, 11, 109, 0),
  (9000, 562, 8710, 264000, 14, 11, 11, 110, 0),
  (9000, 562, 8711, 266400, 14, 11, 11, 111, 0),
  (9000, 562, 8712, 268800, 14, 11, 11, 112, 0),
  (9000, 562, 8713, 271200, 14, 11, 11, 113, 0),
  (9000, 562, 8714, 273600, 14, 11, 11, 114, 0),
  (9000, 562, 8715, 276000, 14, 11, 11, 115, 0),
  (9000, 562, 8716, 278400, 14, 11, 11, 116, 0),
  (9000, 562, 8717, 280800, 14, 11, 11, 117, 0),
  (9000, 562, 8718, 283200, 14, 11, 11, 118, 0),
  (9000, 562, 8719, 285600, 14, 11, 11, 119, 0),
  (9000, 562, 8720, 288000, 14, 11, 11, 120, 0),
  (9000, 563, 650, 3200, 14, 11, 12, 1, 0),
  (9000, 563, 8802, 6400, 14, 11, 12, 2, 0),
  (9000, 563, 8803, 9600, 14, 11, 12, 3, 0),
  (9000, 563, 8804, 12800, 14, 11, 12, 4, 0),
  (9000, 563, 8805, 16000, 14, 11, 12, 5, 0),
  (9000, 563, 8806, 19200, 14, 11, 12, 6, 0),
  (9000, 563, 8807, 22400, 14, 11, 12, 7, 0),
  (9000, 563, 8808, 25600, 14, 11, 12, 8, 0),
  (9000, 563, 8809, 28800, 14, 11, 12, 9, 0),
  (9000, 563, 8810, 32000, 14, 11, 12, 10, 0),
  (9000, 563, 8811, 35200, 14, 11, 12, 11, 0),
  (9000, 563, 8812, 38400, 14, 11, 12, 12, 0),
  (9000, 563, 8813, 41600, 14, 11, 12, 13, 0),
  (9000, 563, 8814, 44800, 14, 11, 12, 14, 0),
  (9000, 563, 8815, 48000, 14, 11, 12, 15, 0),
  (9000, 563, 8816, 51200, 14, 11, 12, 16, 0),
  (9000, 563, 8817, 54400, 14, 11, 12, 17, 0),
  (9000, 563, 8818, 57600, 14, 11, 12, 18, 0),
  (9000, 563, 8819, 60800, 14, 11, 12, 19, 0),
  (9000, 563, 8820, 64000, 14, 11, 12, 20, 0),
  (9000, 563, 8821, 67200, 14, 11, 12, 21, 0),
  (9000, 563, 8822, 70400, 14, 11, 12, 22, 0),
  (9000, 563, 8823, 73600, 14, 11, 12, 23, 0),
  (9000, 563, 8824, 76800, 14, 11, 12, 24, 0),
  (9000, 563, 8825, 80000, 14, 11, 12, 25, 0),
  (9000, 563, 8826, 83200, 14, 11, 12, 26, 0),
  (9000, 563, 8827, 86400, 14, 11, 12, 27, 0),
  (9000, 563, 8828, 89600, 14, 11, 12, 28, 0),
  (9000, 563, 8829, 92800, 14, 11, 12, 29, 0),
  (9000, 563, 8830, 96000, 14, 11, 12, 30, 0),
  (9000, 563, 8831, 99200, 14, 11, 12, 31, 0),
  (9000, 563, 8832, 102400, 14, 11, 12, 32, 0),
  (9000, 563, 8833, 105600, 14, 11, 12, 33, 0),
  (9000, 563, 8834, 108800, 14, 11, 12, 34, 0),
  (9000, 563, 8835, 112000, 14, 11, 12, 35, 0),
  (9000, 563, 8836, 115200, 14, 11, 12, 36, 0),
  (9000, 563, 8837, 118400, 14, 11, 12, 37, 0),
  (9000, 563, 8838, 121600, 14, 11, 12, 38, 0),
  (9000, 563, 8839, 124800, 14, 11, 12, 39, 0),
  (9000, 563, 8840, 128000, 14, 11, 12, 40, 0),
  (9000, 563, 8841, 131200, 14, 11, 12, 41, 0),
  (9000, 563, 8842, 134400, 14, 11, 12, 42, 0),
  (9000, 563, 8843, 137600, 14, 11, 12, 43, 0),
  (9000, 563, 8844, 140800, 14, 11, 12, 44, 0),
  (9000, 563, 8845, 144000, 14, 11, 12, 45, 0),
  (9000, 563, 8846, 147200, 14, 11, 12, 46, 0),
  (9000, 563, 8847, 150400, 14, 11, 12, 47, 0),
  (9000, 563, 8848, 153600, 14, 11, 12, 48, 0),
  (9000, 563, 8849, 156800, 14, 11, 12, 49, 0),
  (9000, 563, 8850, 160000, 14, 11, 12, 50, 0),
  (9000, 563, 8851, 163200, 14, 11, 12, 51, 0),
  (9000, 563, 8852, 166400, 14, 11, 12, 52, 0),
  (9000, 563, 8853, 169600, 14, 11, 12, 53, 0),
  (9000, 563, 8854, 172800, 14, 11, 12, 54, 0),
  (9000, 563, 8855, 176000, 14, 11, 12, 55, 0),
  (9000, 563, 8856, 179200, 14, 11, 12, 56, 0),
  (9000, 563, 8857, 182400, 14, 11, 12, 57, 0),
  (9000, 563, 8858, 185600, 14, 11, 12, 58, 0),
  (9000, 563, 8859, 188800, 14, 11, 12, 59, 0),
  (9000, 563, 8860, 192000, 14, 11, 12, 60, 0),
  (9000, 563, 8861, 195200, 14, 11, 12, 61, 0),
  (9000, 563, 8862, 198400, 14, 11, 12, 62, 0),
  (9000, 563, 8863, 201600, 14, 11, 12, 63, 0),
  (9000, 563, 8864, 204800, 14, 11, 12, 64, 0),
  (9000, 563, 8865, 208000, 14, 11, 12, 65, 0),
  (9000, 563, 8866, 211200, 14, 11, 12, 66, 0),
  (9000, 563, 8867, 214400, 14, 11, 12, 67, 0),
  (9000, 563, 8868, 217600, 14, 11, 12, 68, 0),
  (9000, 563, 8869, 220800, 14, 11, 12, 69, 0),
  (9000, 563, 8870, 224000, 14, 11, 12, 70, 0),
  (9000, 563, 8871, 227200, 14, 11, 12, 71, 0),
  (9000, 563, 8872, 230400, 14, 11, 12, 72, 0),
  (9000, 563, 8873, 233600, 14, 11, 12, 73, 0),
  (9000, 563, 8874, 236800, 14, 11, 12, 74, 0),
  (9000, 563, 8875, 240000, 14, 11, 12, 75, 0),
  (9000, 563, 8876, 243200, 14, 11, 12, 76, 0),
  (9000, 563, 8877, 246400, 14, 11, 12, 77, 0),
  (9000, 563, 8878, 249600, 14, 11, 12, 78, 0),
  (9000, 563, 8879, 252800, 14, 11, 12, 79, 0),
  (9000, 563, 8880, 256000, 14, 11, 12, 80, 0),
  (9000, 563, 8881, 259200, 14, 11, 12, 81, 0),
  (9000, 563, 8882, 262400, 14, 11, 12, 82, 0),
  (9000, 563, 8883, 265600, 14, 11, 12, 83, 0),
  (9000, 563, 8884, 268800, 14, 11, 12, 84, 0),
  (9000, 563, 8885, 272000, 14, 11, 12, 85, 0),
  (9000, 563, 8886, 275200, 14, 11, 12, 86, 0),
  (9000, 563, 8887, 278400, 14, 11, 12, 87, 0),
  (9000, 563, 8888, 281600, 14, 11, 12, 88, 0),
  (9000, 563, 8889, 284800, 14, 11, 12, 89, 0),
  (9000, 563, 8890, 288000, 14, 11, 12, 90, 0),
  (9000, 563, 8891, 291200, 14, 11, 12, 91, 0),
  (9000, 563, 8892, 294400, 14, 11, 12, 92, 0),
  (9000, 563, 8893, 297600, 14, 11, 12, 93, 0),
  (9000, 563, 8894, 300800, 14, 11, 12, 94, 0),
  (9000, 563, 8895, 304000, 14, 11, 12, 95, 0),
  (9000, 563, 8896, 307200, 14, 11, 12, 96, 0),
  (9000, 563, 8897, 310400, 14, 11, 12, 97, 0),
  (9000, 563, 8898, 313600, 14, 11, 12, 98, 0),
  (9000, 563, 8899, 316800, 14, 11, 12, 99, 0),
  (9000, 563, 8900, 320000, 14, 11, 12, 100, 0),
  (9000, 563, 8901, 323200, 14, 11, 12, 101, 0),
  (9000, 563, 8902, 326400, 14, 11, 12, 102, 0),
  (9000, 563, 8903, 329600, 14, 11, 12, 103, 0),
  (9000, 563, 8904, 332800, 14, 11, 12, 104, 0),
  (9000, 563, 8905, 336000, 14, 11, 12, 105, 0),
  (9000, 563, 8906, 339200, 14, 11, 12, 106, 0),
  (9000, 563, 8907, 342400, 14, 11, 12, 107, 0),
  (9000, 563, 8908, 345600, 14, 11, 12, 108, 0),
  (9000, 563, 8909, 348800, 14, 11, 12, 109, 0),
  (9000, 563, 8910, 352000, 14, 11, 12, 110, 0),
  (9000, 563, 8911, 355200, 14, 11, 12, 111, 0),
  (9000, 563, 8912, 358400, 14, 11, 12, 112, 0),
  (9000, 563, 8913, 361600, 14, 11, 12, 113, 0),
  (9000, 563, 8914, 364800, 14, 11, 12, 114, 0),
  (9000, 563, 8915, 368000, 14, 11, 12, 115, 0),
  (9000, 563, 8916, 371200, 14, 11, 12, 116, 0),
  (9000, 563, 8917, 374400, 14, 11, 12, 117, 0),
  (9000, 563, 8918, 377600, 14, 11, 12, 118, 0),
  (9000, 563, 8919, 380800, 14, 11, 12, 119, 0),
  (9000, 563, 8920, 384000, 14, 11, 12, 120, 0),
  (9000, 3003, 3030, 2, 13, 54, 0, 1, 0),
  (9000, 3004, 3040, 2, 13, 55, 0, 1, 0),
  (9000, 3005, 3050, 2, 13, 56, 0, 1, 0),
  (9000, 3006, 3060, 2, 13, 57, 0, 1, 0),
  (9000, 3007, 3070, 2, 13, 58, 0, 1, 0),
  (9000, 3008, 3081, 50, 13, 43, 0, 1, 7),
  (9000, 3008, 3082, 140, 13, 43, 0, 1, 30),
  (9000, 3009, 3091, 70, 13, 44, 0, 1, 7),
  (9000, 3009, 3092, 210, 13, 44, 0, 1, 30),
  (9000, 3010, 3101, 60, 13, 62, 0, 1, 7),
  (9000, 3011, 3111, 50, 13, 63, 0, 1, 7),
  (9000, 3012, 3121, 50, 13, 93, 0, 1, 7),
  (9000, 3012, 3122, 140, 13, 93, 0, 1, 30),
  (9000, 3013, 3131, 70, 13, 94, 0, 1, 7),
  (9000, 3013, 3132, 210, 13, 94, 0, 1, 30),
  (9000, 3014, 3141, 60, 13, 104, 0, 1, 7),
  (9000, 3015, 3151, 60, 13, 105, 0, 1, 7),
  (9000, 3016, 3161, 70, 14, 72, 0, 1, 7),
  (9000, 3017, 3171, 50, 14, 73, 0, 1, 7),
  (9000, 3018, 3181, 70, 14, 74, 0, 1, 7),
  (9000, 3019, 3191, 70, 14, 75, 0, 1, 7),
  (9000, 3020, 3201, 50, 14, 76, 0, 1, 7),
  (9000, 3021, 3211, 50, 14, 77, 0, 1, 7),
  (9000, 3022, 3221, 210, 14, 97, 0, 1, 7),
  (9000, 3023, 3231, 280, 14, 98, 0, 1, 7),
  (9000, 3054, 3540, 1, 14, 120, 3, 1, 0),
  (9000, 3055, 3550, 5, 14, 120, 3, 5, 0),
  (9000, 3056, 3560, 10, 14, 120, 3, 10, 0),
  (9000, 3057, 3570, 50, 14, 120, 3, 50, 0),
  (9000, 3058, 3580, 100, 14, 120, 3, 100, 0),
  (9000, 3059, 3590, 1, 14, 120, 3, 1, 0),
  (9000, 3060, 3600, 5, 14, 120, 3, 5, 0),
  (9000, 3061, 3610, 10, 14, 120, 3, 10, 0),
  (9000, 3062, 3620, 50, 14, 120, 3, 50, 0),
  (9000, 3063, 3630, 100, 14, 120, 3, 100, 0),
  (9000, 3070, 3700, 500, 13, 124, 0, 1, 30);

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

update config."CashShopConfiguration" set "ScriptSaleZone" = 512, "ScriptYear" = 2026, "ScriptYearId" = 12, "BannerSaleZone" = 583, "BannerYear" = 2026, "BannerYearId" = 12;
\endif
