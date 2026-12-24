-- NPCs das cidades. GERADO por launcher/vendedores.py a partir de launcher/textos/vendedores.json: mude lá, não aqui.
-- Tira das lojas os convites de evento, deixa um Lahap por cidade, fecha as casas vazias das lojas e põe um vendedor para cada classe em
-- Lorencia, Devias, Noria e Elvenland. Entra uma vez só, marcado em preparo.aplicado: o que for mudado depois no painel fica.
-- Roda depois do npcs.sql e do vip.sql, na mesma transação. Vale na próxima subida do jogo.
create schema if not exists preparo;
create table if not exists preparo.aplicado (lote text primary key, quando timestamptz not null default now());

select not exists (select from preparo.aplicado where lote = 'cidades-1') as falta_cidades \gset
\if :falta_cidades

do $$ begin
  if (select count(*) from config."GameMapDefinition" where "Number" in (0, 2, 3, 51) and "Discriminator" = 0) < 4
      or (select count(*) from config."MonsterDefinition" where "Number" in (254, 256)) < 2
      or not exists (select from config."ItemDefinition" where "Group" = 13 and "Number" = 29) then
    raise exception 'cidades: falta uma cidade, o Pasi, o Lahap ou a Armadura do Guarda no banco';
  end if;
  if exists (select from config."MonsterDefinition" where "Number" between 590 and 596) then
    raise exception 'cidades: os números 590 a 596 já têm dono';
  end if;
end $$;

-- 1. Convites de evento e as partes deles: Blood Castle (13-16 a 18), Chaos Castle (13-29), Illusion Temple (13-49 a 51) e Devil Square
--    (14-17 a 19). Continuam caindo de monstro, ou na loja do jogo.
create temp table convite on commit drop as
  select i."Id" id from data."Item" i join config."MonsterDefinition" m on m."MerchantStoreId" = i."ItemStorageId"
  join config."ItemDefinition" d on d."Id" = i."DefinitionId"
  where d."Group" = 13 and d."Number" in (16, 17, 18, 29, 49, 50, 51) or d."Group" = 14 and d."Number" in (17, 18, 19);
-- O pacote de 3 da Poção Grande de Vida fica só na Lala, em Noria, perto do Goblin do Caos: a combinação da Poção Pequena de Escudo pede
-- exatamente 3, e o jogo não separa pilhas. Nas outras lojas parecia uma poção repetida.
insert into convite
  select i."Id" from data."Item" i join config."MonsterDefinition" m on m."MerchantStoreId" = i."ItemStorageId" and m."Number" <> 242
  join config."ItemDefinition" d on d."Id" = i."DefinitionId" and d."Group" = 14 and d."Number" = 3 where i."Durability" = 3;
delete from data."ItemOptionLink" where "ItemId" in (select id from convite);
delete from data."Item" where "Id" in (select id from convite);

-- A Armadura do Guarda só existia nos NPCs. Passa a cair como os outros convites: mesmos mapas e mesma chance do Osso Sangrento.
insert into config."DropItemGroup"
  select n.* from config."DropItemGroup" g join config."DropItemGroupItemDefinition" x on x."DropItemGroupId" = g."Id"
  join config."ItemDefinition" d on d."Id" = x."ItemDefinitionId" and d."Group" = 13 and d."Number" = 17
  cross join lateral jsonb_populate_record(g, jsonb_build_object('Id', 'f3e41701-0007-4000-8000-000000000001', 'Description', 'Armor of Guardsman',
    'MinimumMonsterLevel', 15, 'MaximumMonsterLevel', null, 'ItemLevel', null)) n
  where g."ItemLevel" = 1;
insert into config."DropItemGroupItemDefinition" ("DropItemGroupId", "ItemDefinitionId")
  select 'f3e41701-0007-4000-8000-000000000001', "Id" from config."ItemDefinition" where "Group" = 13 and "Number" = 29;
insert into config."GameMapDefinitionDropItemGroup" ("GameMapDefinitionId", "DropItemGroupId")
  select x."GameMapDefinitionId", 'f3e41701-0007-4000-8000-000000000001' from config."GameMapDefinitionDropItemGroup" x
  where x."DropItemGroupId" = (select g."Id" from config."DropItemGroup" g join config."DropItemGroupItemDefinition" y on y."DropItemGroupId" = g."Id"
    join config."ItemDefinition" d on d."Id" = y."ItemDefinitionId" and d."Group" = 13 and d."Number" = 17 where g."ItemLevel" = 1);

-- 2. Um Lahap por mapa: fica o que está ao lado do baú principal.
create temp table lahap_a_mais on commit drop as
  select a."Id" id from config."MonsterSpawnArea" a join config."MonsterDefinition" n on n."Id" = a."MonsterDefinitionId" and n."Number" = 256
  join config."GameMapDefinition" m on m."Id" = a."GameMapId"
  where (m."Number", a."X1", a."Y1") in ((0, 150, 144), (2, 193, 13), (34, 96, 25), (51, 37, 242), (80, 120, 132), (80, 158, 123));
delete from config."MonsterSpawnArea" where "Id" in (select id from lahap_a_mais);

-- 3. As lojas. A casa é linha x 8 + coluna; quantidade nula é item que não empilha.
create temp table casa_da_loja (npc int, casa int, grupo int, numero int, nivel int, qtd int) on commit drop;
insert into casa_da_loja values
@CASAS@;

-- Quem vendia convite e ficaria sem nada passa a ter poções.
create temp table a_mais (npc int, grupo int, numero int, nivel int, qtd int) on commit drop;
insert into a_mais values
@NOVOS@;
insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
select gen_random_uuid(), m."MerchantStoreId", d."Id", 200 + row_number() over (partition by a.npc), a.qtd, a.nivel, false, 0, 0
from a_mais a join config."MonsterDefinition" m on m."Number" = a.npc join config."ItemDefinition" d on d."Group" = a.grupo and d."Number" = a.numero
where not exists (select from data."Item" i where i."ItemStorageId" = m."MerchantStoreId" and i."DefinitionId" = d."Id");

-- As que já existiam: cada item vai para a casa dele. Itens iguais trocam entre si. Loja mudada no painel fica como está.
create temp table mudanca_da_loja on commit drop as
  with tem as (
    select m."Number" npc, i."Id" id, d."Group" grupo, d."Number" numero, i."Level" nivel, case when d."Group" = 14 and d."Number" <= 8 then i."Durability"::int end qtd,
      row_number() over (partition by m."Number", d."Id", i."Level", case when d."Group" = 14 and d."Number" <= 8 then i."Durability" end order by i."ItemSlot") vez
    from config."MonsterDefinition" m join data."Item" i on i."ItemStorageId" = m."MerchantStoreId" join config."ItemDefinition" d on d."Id" = i."DefinitionId"
    where m."Number" in (select npc from casa_da_loja)),
  quer as (select *, row_number() over (partition by npc, grupo, numero, nivel, qtd order by casa) vez from casa_da_loja where npc < 590)
  select coalesce(t.npc, q.npc) npc, t.id, q.casa from tem t full join quer q
    on q.npc = t.npc and q.grupo = t.grupo and q.numero = t.numero and q.nivel = t.nivel and q.qtd is not distinct from t.qtd and q.vez = t.vez;
create temp table loja_mexida on commit drop as select distinct npc from mudanca_da_loja where id is null or casa is null;
update data."Item" i set "ItemSlot" = m.casa from mudanca_da_loja m where m.id = i."Id" and m.npc not in (select npc from loja_mexida);
do $$ declare fora text := (select string_agg(npc::text, ', ' order by npc) from loja_mexida); begin
  if fora is not null then raise warning 'cidades: loja mudada, não arrumei os NPCs %', fora; end if;
end $$;

-- 4. Os vendedores de classe. O Pasi serve de molde: comerciante parado, sem ataque.
create temp table vendedor (npc int, nome text) on commit drop;
insert into vendedor values
@VENDEDORES@;
create function pg_temp.id_do_vendedor(parte int, npc int, n int default 0) returns uuid language sql immutable as
  $$ select ('f3e41701-0008-4000-8000-' || lpad(parte::text, 2, '0') || lpad(npc::text, 4, '0') || lpad(n::text, 6, '0'))::uuid $$;
insert into data."ItemStorage" ("Id", "Money") select pg_temp.id_do_vendedor(1, npc), 0 from vendedor;
insert into config."MonsterDefinition"
  select n.* from vendedor v join config."MonsterDefinition" p on p."Number" = 254
  cross join lateral jsonb_populate_record(p, jsonb_build_object('Id', pg_temp.id_do_vendedor(2, v.npc), 'Number', v.npc, 'Designation', v.nome,
    'MerchantStoreId', pg_temp.id_do_vendedor(1, v.npc))) n;
insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
  select pg_temp.id_do_vendedor(3, c.npc, c.casa), pg_temp.id_do_vendedor(1, c.npc), d."Id", c.casa, coalesce(c.qtd, d."Durability"), c.nivel,
    d."Group" <= 6 and d."SkillId" is not null, 0, 0
  from casa_da_loja c join vendedor v on v.npc = c.npc join config."ItemDefinition" d on d."Group" = c.grupo and d."Number" = c.numero;
-- Sorte e o primeiro adicional, como os outros vendedores.
insert into data."ItemOptionLink" ("Id", "ItemOptionId", "ItemId", "Level", "Index")
  select gen_random_uuid(), o."Id", i."Id", case when split_part(t."Name", '||', 1) = 'Option' then 1 else 0 end, 0
  from vendedor v join data."Item" i on i."ItemStorageId" = pg_temp.id_do_vendedor(1, v.npc)
  join config."ItemDefinition" d on d."Id" = i."DefinitionId" and d."Group" <= 11 and not (d."Group" = 4 and d."Number" in (7, 15))
  cross join lateral (select distinct on (io."OptionTypeId") io."Id", io."OptionTypeId" from config."ItemDefinitionItemOptionDefinition" x
    join config."IncreasableItemOption" io on io."ItemOptionDefinitionId" = x."ItemOptionDefinitionId" where x."ItemDefinitionId" = d."Id"
    order by io."OptionTypeId", io."Id") o
  join config."ItemOptionType" t on t."Id" = o."OptionTypeId" and (split_part(t."Name", '||', 1) = 'Option' or t."Name" like 'Luck%');
insert into config."MonsterSpawnArea" ("Id", "MonsterDefinitionId", "GameMapId", "X1", "Y1", "X2", "Y2", "Direction", "Quantity", "SpawnTrigger", "WaveNumber")
  select pg_temp.id_do_vendedor(4, l.npc, l.mapa), pg_temp.id_do_vendedor(2, l.npc), m."Id", l.x, l.y, l.x, l.y, l.lado, 1, 0, 0
  from (values
@LUGARES@
  ) l(npc, mapa, x, y, lado) join config."GameMapDefinition" m on m."Number" = l.mapa and m."Discriminator" = 0;

do $$ begin
  if (select count(*) from data."Item" i join vendedor v on i."ItemStorageId" = pg_temp.id_do_vendedor(1, v.npc)) <> (select count(*) from casa_da_loja where npc >= 590)
      or (select count(*) from config."MonsterSpawnArea" where "Id"::text like 'f3e41701-0008-%') <> 28 then
    raise exception 'cidades: faltou item ou lugar de algum vendedor de classe';
  end if;
end $$;

insert into preparo.aplicado (lote) values ('cidades-1');
\endif
