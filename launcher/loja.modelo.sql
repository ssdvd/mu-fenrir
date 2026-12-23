-- Loja do jogo e doações. GERADO por launcher/loja.py a partir de launcher/textos/loja.json: mude lá, não aqui.
-- Roda depois do mercado.sql, na mesma transação. O catálogo só é trocado quando a versão muda, e vale na próxima subida do jogo.
set client_min_messages = warning;
create schema if not exists loja;
revoke all on schema loja from public;

-- Selos e pergaminhos em uso. O prazo corre mesmo com o jogador fora (publico/jogo/trava/Loja.cs).
create table if not exists loja.efeitos (
  personagem uuid not null, efeito smallint not null, ate timestamptz not null, primary key (personagem, efeito));
delete from loja.efeitos where ate < now() - interval '1 day';

create table if not exists loja.ajustes (unico boolean primary key default true check (unico), coins_por_real int not null default 1 check (coins_por_real > 0));
insert into loja.ajustes default values on conflict do nothing;

-- O jogador avisa que doou; a equipe confere o recebimento e confirma com /doacao no jogo. Só aí as Fenrir Coins entram.
create table if not exists loja.doacoes (
  id bigint generated always as identity primary key,
  conta uuid not null, personagem text not null, centavos int not null check (centavos between 100 and 1000000),
  situacao text not null default 'aguardando' check (situacao in ('aguardando', 'confirmada', 'recusada')),
  coins int, criado timestamptz not null default now(), fechado timestamptz, equipe text);
create index if not exists doacoes_da_conta on loja.doacoes (conta, id desc);

-- Conversão na loja. Devolve quanto sobrou, ou recusa com o texto que o jogador vê.
create or replace function loja.cobrar_fenrir_coins(u text, qtd int, detalhe text) returns int language plpgsql set search_path = pg_catalog as $$
declare c mercado.contas; begin
  c := mercado.abrir(u);
  if qtd is null or qtd < 1 then perform mercado.erro('Quantidade inválida.'); end if;
  if c.coins < qtd then perform mercado.erro('Esta troca custa ' || qtd || ' Fenrir Coins e você tem ' || c.coins || '.'); end if;
  perform mercado.lancar(c.conta, 'troca', 0, 0, -qtd, null, detalhe, null, null);
  return c.coins - qtd;
end $$;

create or replace function site.doacao_taxa() returns int language sql stable security definer set search_path = pg_catalog as $$
  select coins_por_real from loja.ajustes $$;

create or replace function site.doacao_minhas(u text) returns table (id bigint, centavos int, situacao text, coins int, criado timestamptz)
language sql stable security definer set search_path = pg_catalog as $$
  select d.id, d.centavos, d.situacao, d.coins, d.criado from loja.doacoes d join data."Account" a on a."Id" = d.conta
  where a."LoginName" = u order by d.id desc limit 10 $$;

create or replace function site.doacao_avisar(u text, valor int) returns bigint language plpgsql security definer set search_path = pg_catalog as $$
declare c mercado.contas; nome text; r bigint; begin
  if valor is null or valor < 100 or valor > 1000000 then perform mercado.erro('O valor vai de R$ 1 a R$ 10.000.'); end if;
  c := mercado.abrir(u);
  nome := mercado.apelido(c.conta);
  if nome is null then perform mercado.erro('Crie um personagem no jogo antes de avisar.'); end if;
  if (select count(*) from loja.doacoes where conta = c.conta and situacao = 'aguardando') >= 3 then
    perform mercado.erro('Você já tem 3 avisos esperando a equipe.');
  end if;
  insert into loja.doacoes (conta, personagem, centavos) values (c.conta, nome, valor) returning id into r;
  return r;
end $$;

create or replace function loja.doacoes_abertas() returns text language sql stable set search_path = pg_catalog as $$
  select coalesce(string_agg('Nº ' || id || ': R$ ' || replace(to_char(centavos / 100.0, 'FM999990.00'), '.', ',') || ' de ' || personagem
    || ', ' || to_char(criado at time zone 'America/Sao_Paulo', 'DD/MM HH24:MI'), E'\n' order by id), 'Nenhuma doação esperando.')
  from (select * from loja.doacoes where situacao = 'aguardando' order by id limit 10) d $$;

create or replace function loja.doacao_fechar(n bigint, aceita boolean, por text) returns text language plpgsql set search_path = pg_catalog as $$
declare d loja.doacoes; ganho int; begin
  select * into d from loja.doacoes where id = n for update;
  if d.id is null then perform mercado.erro('Não existe a doação nº ' || n || '.'); end if;
  if d.situacao <> 'aguardando' then perform mercado.erro('A doação nº ' || n || ' já foi ' || d.situacao || '.'); end if;
  if aceita then
    ganho := d.centavos / 100 * (select coins_por_real from loja.ajustes);
    perform 1 from mercado.contas where conta = d.conta for update;
    perform mercado.lancar(d.conta, 'doacao', 0, 0, ganho, null, 'Doação nº ' || n, por, d.personagem);
  end if;
  update loja.doacoes set situacao = case when aceita then 'confirmada' else 'recusada' end, coins = ganho, fechado = now(), equipe = por where id = n;
  return d.personagem || '|' || coalesce(ganho, 0);
end $$;

revoke all on all functions in schema loja from public;
revoke all on function site.doacao_taxa(), site.doacao_minhas(text), site.doacao_avisar(text, int) from public;
grant execute on function site.doacao_taxa(), site.doacao_minhas(text), site.doacao_avisar(text, int) to site;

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
select ('f3e41701-0001-4000-8000-' || lpad(p.seq::text, 12, '0'))::uuid, c."Id", p.seq, p.nome, (select min(preco) from loja_produto where pacote = p.seq), p.moeda, true, p.presente, false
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
