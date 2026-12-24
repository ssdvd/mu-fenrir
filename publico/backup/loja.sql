-- Loja do jogo e doações. GERADO por launcher/loja.py a partir de launcher/textos/loja.json: mude lá, não aqui.
-- Roda depois do mercado.sql, na mesma transação. O catálogo só é trocado quando a versão muda, e vale na próxima subida do jogo.
set client_min_messages = warning;
create schema if not exists loja;
revoke all on schema loja from public;

-- Selos e pergaminhos em uso. O prazo corre mesmo com o jogador fora (publico/jogo/trava/Loja.cs).
create table if not exists loja.efeitos (
  personagem uuid not null, efeito smallint not null, ate timestamptz not null, primary key (personagem, efeito));
delete from loja.efeitos where ate < now() - interval '1 day';

-- Quantas Fenrir Coins por real, conforme o valor doado. Vale a primeira faixa que alcança o valor, sobre o total.
create table if not exists loja.faixas (ate_reais int primary key, vezes int not null check (vezes > 0));
insert into loja.faixas select * from (values (50, 10), (100, 11), (200, 12), (10000, 14)) f where not exists (select from loja.faixas);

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
delete from loja.doacoes where (situacao = 'aberta' and pedido is null or situacao = 'vencida') and criado < now() - interval '7 days';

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

-- Os W Coin de antes da moeda única, uma vez só por conta. Cada Fenrir Coin comprava 10 W Coin (C) ou 12 W Coin (P); a fração sobe.
-- O jogo chama na primeira entrada e depois zera os dois saldos: se ele cair antes de gravar, a conta volta com o saldo antigo, mas a linha
-- daqui impede converter de novo.
create table if not exists loja.convertidas (conta uuid primary key, w_coin_c int not null, w_coin_p int not null, coins int not null, quando timestamptz not null default now());
create or replace function loja.converter_w_coin(conta_id uuid, c int, p int) returns int language plpgsql set search_path = pg_catalog as $$
declare ganho int := ceil(greatest(c, 0) / 10.0 + greatest(p, 0) / 12.0)::int; begin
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

-- Cobrança da loja do jogo. Devolve quanto sobrou, ou recusa com o texto que o jogador vê.
create or replace function loja.cobrar_fenrir_coins(u text, qtd int, detalhe text) returns int language plpgsql set search_path = pg_catalog as $$
declare c mercado.contas; begin
  c := mercado.abrir(u);
  if qtd is null or qtd < 1 then perform mercado.erro('Quantidade inválida.'); end if;
  if c.coins < qtd then perform mercado.erro('Isto custa ' || qtd || ' Fenrir Coins e você tem ' || c.coins || '.'); end if;
  perform mercado.lancar(c.conta, 'troca', 0, 0, -qtd, null, detalhe, null, null);
  return c.coins - qtd;
end $$;

create or replace function site.doacao_faixas() returns table (ate int, vezes int) language sql stable security definer set search_path = pg_catalog as $$
  select ate_reais, vezes from loja.faixas order by ate_reais $$;

create or replace function site.doacao_minhas(u text) returns table (id bigint, centavos int, situacao text, coins int, criado timestamptz)
language sql stable security definer set search_path = pg_catalog as $$
  select d.id, d.centavos, d.situacao, d.coins, d.criado from loja.doacoes d join data."Account" a on a."Id" = d.conta
  where a."LoginName" = u and d.situacao not in ('aberta', 'vencida') order by d.id desc limit 10 $$;

create or replace function site.doacao_abrir(u text, reais int, out numero bigint, out ganho int) language plpgsql security definer set search_path = pg_catalog as $$
declare c mercado.contas; nome text; vez int; begin
  select f.vezes into vez from loja.faixas f where f.ate_reais >= reais order by f.ate_reais limit 1;
  if reais is null or reais < 1 or vez is null then perform mercado.erro('O valor vai de R$ 1 a R$ ' || (select max(ate_reais) from loja.faixas) || '.'); end if;
  c := mercado.abrir(u);
  nome := mercado.apelido(c.conta);
  if nome is null then perform mercado.erro('Crie um personagem no jogo antes de doar.'); end if;
  if (select count(*) from loja.doacoes d where d.conta = c.conta and d.situacao = 'aguardando') >= 3 then
    perform mercado.erro('Você já tem 3 doações esperando a equipe.');
  end if;
  ganho := reais * vez;
  -- Trocar o valor antes de pagar aproveita o mesmo número, menos quando ele já virou pedido no Mercado Pago, que ainda pode ser pago.
  update loja.doacoes d set centavos = reais * 100, coins = ganho, personagem = nome, criado = now()
    where d.id = (select max(id) from loja.doacoes where conta = c.conta and situacao = 'aberta' and pedido is null) returning d.id into numero;
  if numero is null then
    insert into loja.doacoes (conta, personagem, centavos, coins) values (c.conta, nome, reais * 100, ganho) returning id into numero;
  end if;
end $$;

create or replace function site.doacao_paguei(u text, n bigint) returns void language plpgsql security definer set search_path = pg_catalog as $$ begin
  update loja.doacoes d set situacao = 'aguardando' from data."Account" a where d.id = n and d.situacao = 'aberta' and a."Id" = d.conta and a."LoginName" = u;
  if not found then perform mercado.erro('Esta doação já foi avisada.'); end if;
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
      perform 1 from mercado.contas where conta = d.conta for update;
      perform mercado.lancar(d.conta, 'doacao', 0, 0, d.coins, null, 'Doação nº ' || n, 'Mercado Pago', d.personagem);
    elsif d.situacao in ('aberta', 'vencida') then
      nova := 'aguardando'; -- valor diferente do combinado: quem decide é a equipe
    end if;
  elsif evento = 'estornado' and d.situacao <> 'estornada' then
    nova := 'estornada';
    if d.situacao = 'confirmada' then
      select coins into saldo from mercado.contas where conta = d.conta for update;
      tira := least(saldo, d.coins);
      perform mercado.lancar(d.conta, 'doacao', 0, 0, -tira, null, 'Estorno da doação nº ' || n, 'Mercado Pago', d.personagem);
    end if;
  elsif evento = 'vencido' and d.situacao = 'aberta' then
    nova := 'vencida';
  end if;
  if nova is null then return null; end if;
  update loja.doacoes x set situacao = nova, fechado = now(), equipe = case when nova = 'aguardando' then null else 'Mercado Pago' end,
    pago = coalesce(centavos_pagos, x.pago), faltou = case when nova = 'estornada' and d.situacao = 'confirmada' then d.coins - tira else 0 end where x.id = n;
  return nova;
end $$;

create or replace function loja.doacoes_abertas() returns text language sql stable set search_path = pg_catalog as $$
  select coalesce(string_agg('Nº ' || id || ': R$ ' || replace(to_char(centavos / 100.0, 'FM999990.00'), '.', ',') || ' de ' || personagem || ' por ' || coins
    || ', ' || to_char(criado at time zone 'America/Sao_Paulo', 'DD/MM HH24:MI')
    || case when situacao = 'estornada' then '. Estornada, e ' || faltou || ' já tinham sido gastas'
      when pago is not null then '. Pagou R$ ' || replace(to_char(pago / 100.0, 'FM999990.00'), '.', ',') || ' no Mercado Pago' else '' end, E'\n' order by id), 'Nenhuma doação esperando.')
  from (select * from loja.doacoes where situacao = 'aguardando' or situacao = 'estornada' and faltou > 0 and fechado > now() - interval '7 days' order by id limit 10) d $$;

create or replace function loja.doacao_fechar(n bigint, aceita boolean, por text) returns text language plpgsql set search_path = pg_catalog as $$
declare d loja.doacoes; begin
  select * into d from loja.doacoes where id = n for update;
  if d.id is null then perform mercado.erro('Não existe a doação nº ' || n || '.'); end if;
  if d.situacao not in ('aberta', 'aguardando') then perform mercado.erro('A doação nº ' || n || ' já foi ' || d.situacao || '.'); end if;
  if aceita then
    perform 1 from mercado.contas where conta = d.conta for update;
    perform mercado.lancar(d.conta, 'doacao', 0, 0, d.coins, null, 'Doação nº ' || n, por, d.personagem);
  end if;
  update loja.doacoes set situacao = case when aceita then 'confirmada' else 'recusada' end, fechado = now(), equipe = por where id = n;
  return d.personagem || '|' || case when aceita then d.coins else 0 end;
end $$;

revoke all on all functions in schema loja from public;
revoke all on function site.doacao_faixas(), site.doacao_minhas(text), site.doacao_abrir(text, int), site.doacao_paguei(text, bigint),
  site.doacao_pedido(bigint, int, text), site.doacao_situacao(text, bigint), site.doacao_pendentes(text), site.doacao_mercado_pago(bigint, text, text, int) from public;
grant execute on function site.doacao_faixas(), site.doacao_minhas(text), site.doacao_abrir(text, int), site.doacao_paguei(text, bigint),
  site.doacao_pedido(bigint, int, text), site.doacao_situacao(text, bigint), site.doacao_pendentes(text), site.doacao_mercado_pago(bigint, text, text, int) to site;

-- ---------- catálogo ----------
-- Sem a loja no banco (jogo ainda criando), falha e a rotina tenta de novo.
do $$ begin
  if not exists (select from config."CashShopConfiguration") or not exists (select from config."ItemDefinition" where "Group" = 14 and "Number" = 162) then
    raise exception 'loja: o jogo ainda não criou a loja no banco';
  end if;
end $$;

select not exists (select from config."CashShopConfiguration" where ("ScriptSaleZone", "ScriptYear", "ScriptYearId") = (512, 2026, 3)) as troca_loja \gset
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
  (13, 122, 'Anel do Esqueleto', 1),
  (13, 123, 'Mascote Esqueleto', 1),
  (13, 124, 'VIP 30 dias', 1),
  (14, 11, 'Caixa de Kundun +5', 1),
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
  (3000, 'VIP 30 dias', 0, true),
  (3001, 'Mochila Mágica', 0, false),
  (3002, 'Expansão do Baú', 0, false),
  (3003, 'Baú Extra', 0, false),
  (3004, 'Lutador da Fúria', 0, false),
  (3005, 'Reset de Força', 0, true),
  (3006, 'Reset de Agilidade', 0, true),
  (3007, 'Reset de Vitalidade', 0, true),
  (3008, 'Reset de Energia', 0, true),
  (3009, 'Reset de Comando', 0, true),
  (3010, 'Selo da Ascensão', 0, true),
  (3011, 'Selo da Riqueza', 0, true),
  (3012, 'Selo da Cura', 0, true),
  (3013, 'Selo da Divindade', 0, true),
  (3014, 'Selo Mestre Ascensão', 0, true),
  (3015, 'Selo Mestre Riqueza', 0, true),
  (3016, 'Aura de AG Máximo', 0, true),
  (3017, 'Aura de SD Máximo', 0, true),
  (3018, 'Pergaminho Rapidez', 0, true),
  (3019, 'Pergaminho Defesa', 0, true),
  (3020, 'Pergaminho Ira', 0, true),
  (3021, 'Pergaminho Magia', 0, true),
  (3022, 'Pergaminho Vida', 0, true),
  (3023, 'Pergaminho Mana', 0, true),
  (3024, 'Pergaminho Batalha', 0, true),
  (3025, 'Pergaminho Força', 0, true),
  (3026, 'Demônio', 0, true),
  (3027, 'Espírito do Guardião', 0, true),
  (3028, 'Mascote Panda', 0, true),
  (3029, 'Mascote Unicórnio', 0, true),
  (3030, 'Mascote Esqueleto', 0, true),
  (3031, 'Anel do Panda', 0, true),
  (3032, 'Anel do Esqueleto', 0, true),
  (3033, 'Devil Square', 0, true),
  (3034, 'Blood Castle', 0, true),
  (3035, 'Poção de Cura Elite', 0, true),
  (3036, 'Poção de Mana Elite', 0, true),
  (3037, 'Poção de SD Elite', 0, true),
  (5000, '30 Joias da Bênção', 2, false),
  (5001, '30 Joias da Alma', 2, false),
  (5002, '10 Joias do Caos', 2, false),
  (5003, '10 Joias da Vida', 2, false),
  (5004, '10 Joias da Harmonia', 2, false),
  (5005, 'Caixa de Kundun +1', 2, false),
  (5006, 'Caixa de Kundun +2', 2, false),
  (5007, 'Caixa de Kundun +3', 2, false),
  (5008, 'Caixa de Kundun +4', 2, false),
  (5009, 'Caixa de Kundun +5', 2, false),
  (5010, 'Pétala de Cerejeira', 2, false),
  (5011, 'Vinho de Cerejeira', 2, false),
  (5012, 'Bolo de Cerejeira', 2, false),
  (6000, '10 Fenrir Coins', 0, true),
  (6001, '50 Fenrir Coins', 0, true),
  (6002, '100 Fenrir Coins', 0, true),
  (6003, '500 Fenrir Coins', 0, true),
  (6004, '1.000 Fenrir Coins', 0, true),
  (7000, '50 Pontos Goblin', 0, false),
  (7001, '250 Pontos Goblin', 0, false),
  (7002, '500 Pontos Goblin', 0, false),
  (7003, '2.500 Pontos Goblin', 0, false),
  (7004, '5.000 Pontos Goblin', 0, false),
  (9000, 'Fora da venda', 0, false);
create temp table loja_produto (pacote int, produto int, opcao int, preco int, grupo int, numero int, nivel int, qtd int, dias int) on commit drop;
insert into loja_produto values
  (3000, 3070, 3700, 500, 13, 124, 0, 1, 30),
  (3001, 281, 349, 69, 14, 162, 0, 1, 0),
  (3002, 282, 350, 149, 14, 163, 0, 1, 0),
  (3003, 3069, 3690, 199, 14, 144, 0, 1, 0),
  (3004, 284, 353, 50, 14, 169, 0, 1, 0),
  (3005, 3003, 3030, 25, 13, 54, 0, 1, 0),
  (3006, 3004, 3040, 25, 13, 55, 0, 1, 0),
  (3007, 3005, 3050, 25, 13, 56, 0, 1, 0),
  (3008, 3006, 3060, 25, 13, 57, 0, 1, 0),
  (3009, 3007, 3070, 25, 13, 58, 0, 1, 0),
  (3010, 3008, 3080, 10, 13, 43, 0, 1, 1),
  (3010, 3008, 3081, 50, 13, 43, 0, 1, 7),
  (3010, 3008, 3082, 140, 13, 43, 0, 1, 30),
  (3011, 3009, 3090, 15, 13, 44, 0, 1, 1),
  (3011, 3009, 3091, 70, 13, 44, 0, 1, 7),
  (3011, 3009, 3092, 210, 13, 44, 0, 1, 30),
  (3012, 3010, 3100, 12, 13, 62, 0, 1, 1),
  (3012, 3010, 3101, 60, 13, 62, 0, 1, 7),
  (3013, 3011, 3110, 10, 13, 63, 0, 1, 1),
  (3013, 3011, 3111, 50, 13, 63, 0, 1, 7),
  (3014, 3012, 3120, 10, 13, 93, 0, 1, 1),
  (3014, 3012, 3121, 50, 13, 93, 0, 1, 7),
  (3014, 3012, 3122, 140, 13, 93, 0, 1, 30),
  (3015, 3013, 3130, 15, 13, 94, 0, 1, 1),
  (3015, 3013, 3131, 70, 13, 94, 0, 1, 7),
  (3015, 3013, 3132, 210, 13, 94, 0, 1, 30),
  (3016, 3014, 3140, 12, 13, 104, 0, 1, 1),
  (3016, 3014, 3141, 60, 13, 104, 0, 1, 7),
  (3017, 3015, 3150, 12, 13, 105, 0, 1, 1),
  (3017, 3015, 3151, 60, 13, 105, 0, 1, 7),
  (3018, 3016, 3160, 15, 14, 72, 0, 1, 1),
  (3018, 3016, 3161, 70, 14, 72, 0, 1, 7),
  (3019, 3017, 3170, 10, 14, 73, 0, 1, 1),
  (3019, 3017, 3171, 50, 14, 73, 0, 1, 7),
  (3020, 3018, 3180, 15, 14, 74, 0, 1, 1),
  (3020, 3018, 3181, 70, 14, 74, 0, 1, 7),
  (3021, 3019, 3190, 15, 14, 75, 0, 1, 1),
  (3021, 3019, 3191, 70, 14, 75, 0, 1, 7),
  (3022, 3020, 3200, 10, 14, 76, 0, 1, 1),
  (3022, 3020, 3201, 50, 14, 76, 0, 1, 7),
  (3023, 3021, 3210, 10, 14, 77, 0, 1, 1),
  (3023, 3021, 3211, 50, 14, 77, 0, 1, 7),
  (3024, 3022, 3220, 15, 14, 97, 0, 1, 1),
  (3024, 3022, 3221, 70, 14, 97, 0, 1, 7),
  (3025, 3023, 3230, 15, 14, 98, 0, 1, 1),
  (3025, 3023, 3231, 70, 14, 98, 0, 1, 7),
  (3026, 3024, 3240, 140, 13, 64, 0, 1, 0),
  (3027, 3025, 3250, 140, 13, 65, 0, 1, 0),
  (3028, 3026, 3260, 140, 13, 80, 0, 1, 0),
  (3029, 3027, 3270, 140, 13, 106, 0, 1, 0),
  (3030, 3028, 3280, 140, 13, 123, 0, 1, 0),
  (3031, 3029, 3290, 100, 13, 76, 0, 1, 0),
  (3032, 3030, 3300, 100, 13, 122, 0, 1, 0),
  (3033, 3031, 3310, 10, 13, 46, 0, 1, 0),
  (3034, 3032, 3320, 10, 13, 47, 0, 1, 0),
  (3035, 3033, 3330, 2, 14, 70, 0, 20, 0),
  (3036, 3034, 3340, 2, 14, 71, 0, 20, 0),
  (3037, 3035, 3350, 4, 14, 133, 0, 10, 0),
  (5000, 499, 578, 2000, 12, 30, 2, 1, 0),
  (5001, 500, 579, 2000, 12, 31, 2, 1, 0),
  (5002, 501, 580, 2000, 12, 141, 0, 1, 0),
  (5003, 502, 581, 4800, 12, 136, 0, 1, 0),
  (5004, 503, 582, 4800, 12, 140, 0, 1, 0),
  (5005, 559, 646, 400, 14, 11, 8, 1, 0),
  (5006, 560, 647, 800, 14, 11, 9, 1, 0),
  (5007, 561, 648, 1600, 14, 11, 10, 1, 0),
  (5008, 562, 649, 2400, 14, 11, 11, 1, 0),
  (5009, 563, 650, 3200, 14, 11, 12, 1, 0),
  (5010, 488, 567, 200, 14, 87, 0, 1, 0),
  (5011, 489, 568, 300, 14, 85, 0, 1, 0),
  (5012, 490, 569, 300, 14, 86, 0, 1, 0),
  (6000, 3049, 3490, 10, 14, 120, 3, 10, 0),
  (6001, 3050, 3500, 50, 14, 120, 3, 50, 0),
  (6002, 3051, 3510, 100, 14, 120, 3, 100, 0),
  (6003, 3052, 3520, 500, 14, 120, 3, 500, 0),
  (6004, 3053, 3530, 1000, 14, 120, 3, 1000, 0),
  (7000, 3064, 3640, 10, 14, 120, 2, 50, 0),
  (7001, 3065, 3650, 50, 14, 120, 2, 250, 0),
  (7002, 3066, 3660, 100, 14, 120, 2, 500, 0),
  (7003, 3067, 3670, 500, 14, 120, 2, 2500, 0),
  (7004, 3068, 3680, 1000, 14, 120, 2, 5000, 0),
  (9000, 3054, 3540, 10, 14, 120, 3, 10, 0),
  (9000, 3055, 3550, 50, 14, 120, 3, 50, 0),
  (9000, 3056, 3560, 100, 14, 120, 3, 100, 0),
  (9000, 3057, 3570, 500, 14, 120, 3, 500, 0),
  (9000, 3058, 3580, 1000, 14, 120, 3, 1000, 0),
  (9000, 3059, 3590, 10, 14, 120, 3, 10, 0),
  (9000, 3060, 3600, 50, 14, 120, 3, 50, 0),
  (9000, 3061, 3610, 100, 14, 120, 3, 100, 0),
  (9000, 3062, 3620, 500, 14, 120, 3, 500, 0),
  (9000, 3063, 3630, 1000, 14, 120, 3, 1000, 0);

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

update config."CashShopConfiguration" set "ScriptSaleZone" = 512, "ScriptYear" = 2026, "ScriptYearId" = 3, "BannerSaleZone" = 583, "BannerYear" = 2026, "BannerYearId" = 3;
\endif
