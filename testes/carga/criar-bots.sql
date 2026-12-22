-- Cria as contas b0001..bNNNN (senha test0), cada uma com uma cópia do personagem test300Dk.
-- Uso: psql -v total=1000 -f criar-bots.sql. SÓ em banco de teste descartável.
\set ON_ERROR_STOP on
begin;
create temp table modelo as select * from data."Character" where "Name" = 'test300Dk';
create temp table bots as
  select 'b' || lpad(n::text, 4, '0') nome, n, gen_random_uuid() conta, gen_random_uuid() personagem,
         gen_random_uuid() inventario, gen_random_uuid() bau
  from generate_series(1, :total) n;

insert into data."ItemStorage" select (jsonb_populate_record(s, jsonb_build_object('Id', b.inventario))).*
  from bots b, data."ItemStorage" s where s."Id" = (select "InventoryId" from modelo);
insert into data."ItemStorage" select (jsonb_populate_record(s, jsonb_build_object('Id', b.bau, 'Money', 0))).*
  from bots b, data."ItemStorage" s where s."Id" = (select "InventoryId" from modelo);
insert into data."Account" select (jsonb_populate_record(a, jsonb_build_object('Id', b.conta, 'VaultId', b.bau, 'LoginName', b.nome))).*
  from bots b, data."Account" a where a."LoginName" = 'test0';
insert into data."Character" select (jsonb_populate_record(m::data."Character", jsonb_build_object(
    'Id', b.personagem, 'AccountId', b.conta, 'InventoryId', b.inventario, 'Name', b.nome, 'CharacterSlot', 0))).*
  from bots b, data."Character" m where m."Name" = 'test300Dk';
insert into data."StatAttribute" select (jsonb_populate_record(s, jsonb_build_object('Id', gen_random_uuid(), 'CharacterId', b.personagem))).*
  from bots b, data."StatAttribute" s where s."CharacterId" = (select "Id" from modelo);
insert into data."SkillEntry" select (jsonb_populate_record(s, jsonb_build_object('Id', gen_random_uuid(), 'CharacterId', b.personagem))).*
  from bots b, data."SkillEntry" s where s."CharacterId" = (select "Id" from modelo);

create temp table itens as select b.inventario, i."Id" antigo, gen_random_uuid() novo
  from bots b, data."Item" i where i."ItemStorageId" = (select "InventoryId" from modelo);
insert into data."Item" select (jsonb_populate_record(i, jsonb_build_object('Id', t.novo, 'ItemStorageId', t.inventario))).*
  from itens t join data."Item" i on i."Id" = t.antigo;
insert into data."ItemOptionLink" select (jsonb_populate_record(o, jsonb_build_object('Id', gen_random_uuid(), 'ItemId', t.novo))).*
  from itens t join data."ItemOptionLink" o on o."ItemId" = t.antigo;
-- Vida de sobra: bot que morre volta para a cidade e para de gerar carga de caça.
update data."StatAttribute" s set "Value" = 30000
  from config."AttributeDefinition" d, data."Character" c
  where d."Id" = s."DefinitionId" and c."Id" = s."CharacterId" and c."Name" ~ '^b[0-9]{4}$'
    and split_part(d."Designation", '||', 1) in ('Base Vitality', 'Base Agility', 'Current Health');
commit;
