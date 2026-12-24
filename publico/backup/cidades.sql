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
  (230, 0, 3, 5, 3, null), (230, 2, 3, 1, 3, null), (230, 4, 3, 3, 3, null), (230, 6, 3, 7, 3, null), (230, 32, 3, 4, 3, null), (230, 34, 3, 0, 3, null), (230, 36, 0, 10, 3, null), (230, 38, 2, 3, 3, null),
  (231, 0, 14, 0, 0, 255), (231, 1, 14, 1, 0, 255), (231, 2, 14, 2, 0, 255), (231, 3, 14, 3, 0, 255), (231, 4, 14, 4, 0, 255), (231, 5, 14, 5, 0, 255), (231, 6, 14, 6, 0, 255), (231, 7, 14, 8, 0, 255),
  (231, 8, 14, 0, 1, 255), (231, 9, 14, 1, 1, 255), (231, 10, 14, 2, 1, 255), (231, 11, 14, 3, 1, 255), (231, 12, 4, 15, 0, null), (231, 13, 4, 15, 1, null), (231, 14, 4, 15, 2, null), (231, 15, 14, 10, 0, null),
  (231, 16, 4, 7, 0, null), (231, 17, 4, 7, 1, null), (231, 18, 4, 7, 2, null), (242, 0, 14, 0, 0, 255), (242, 1, 14, 1, 0, 255), (242, 2, 14, 2, 0, 255), (242, 3, 14, 3, 0, 255), (242, 4, 14, 4, 0, 255),
  (242, 5, 14, 5, 0, 255), (242, 6, 14, 6, 0, 255), (242, 7, 14, 8, 0, 255), (242, 8, 14, 0, 1, 255), (242, 9, 14, 1, 1, 255), (242, 10, 14, 2, 1, 255), (242, 11, 14, 3, 1, 255), (242, 12, 4, 15, 0, null),
  (242, 13, 4, 15, 1, null), (242, 14, 4, 15, 2, null), (242, 15, 4, 7, 0, null), (242, 16, 12, 8, 0, null), (242, 17, 12, 9, 0, null), (242, 18, 12, 10, 0, null), (242, 19, 12, 11, 0, null), (242, 20, 12, 11, 1, null),
  (242, 21, 12, 11, 2, null), (242, 22, 12, 11, 3, null), (242, 23, 12, 11, 4, null), (242, 24, 7, 10, 0, null), (242, 26, 8, 10, 0, null), (242, 28, 9, 10, 0, null), (242, 30, 10, 10, 3, null), (242, 40, 11, 10, 3, null),
  (242, 42, 7, 11, 2, null), (242, 44, 8, 11, 2, null), (242, 46, 9, 11, 2, null), (242, 56, 10, 11, 2, null), (242, 58, 11, 11, 2, null), (242, 60, 7, 12, 3, null), (242, 62, 8, 12, 3, null), (242, 72, 9, 12, 3, null),
  (242, 74, 10, 12, 3, null), (242, 76, 11, 12, 3, null), (242, 78, 14, 10, 0, null), (242, 79, 4, 7, 1, null), (242, 87, 4, 7, 2, null), (242, 88, 14, 3, 0, 3), (243, 0, 7, 13, 3, null), (243, 2, 8, 13, 3, null),
  (243, 4, 9, 13, 3, null), (243, 6, 10, 13, 3, null), (243, 16, 11, 13, 3, null), (243, 18, 7, 14, 3, null), (243, 20, 8, 14, 3, null), (243, 22, 9, 14, 3, null), (243, 32, 10, 14, 3, null), (243, 34, 11, 14, 3, null),
  (243, 36, 4, 8, 1, null), (243, 38, 4, 9, 3, null), (243, 48, 4, 0, 0, null), (243, 50, 4, 1, 0, null), (243, 52, 4, 2, 2, null), (243, 54, 4, 3, 3, null), (243, 72, 4, 11, 3, null), (243, 74, 4, 4, 3, null),
  (243, 76, 4, 10, 3, null), (243, 78, 6, 3, 3, null), (244, 0, 14, 0, 0, 255), (244, 1, 14, 1, 0, 255), (244, 2, 14, 2, 0, 255), (244, 3, 14, 3, 0, 255), (244, 4, 14, 4, 0, 255), (244, 5, 14, 5, 0, 255),
  (244, 6, 14, 6, 0, 255), (244, 7, 14, 8, 0, 255), (244, 8, 14, 0, 1, 255), (244, 9, 14, 1, 1, 255), (244, 10, 14, 2, 1, 255), (244, 11, 14, 3, 1, 255), (244, 12, 14, 9, 0, null), (244, 13, 14, 10, 0, null),
  (245, 0, 14, 0, 0, 255), (245, 1, 14, 1, 0, 255), (245, 2, 14, 2, 0, 255), (245, 3, 14, 3, 0, 255), (245, 4, 14, 4, 0, 255), (245, 5, 14, 5, 0, 255), (245, 6, 14, 6, 0, 255), (245, 7, 14, 8, 0, 255),
  (245, 8, 14, 0, 1, 255), (245, 9, 14, 1, 1, 255), (245, 10, 14, 2, 1, 255), (245, 11, 14, 3, 1, 255), (245, 12, 4, 15, 0, null), (245, 13, 4, 15, 1, null), (245, 14, 4, 15, 2, null), (245, 15, 14, 10, 0, null),
  (245, 16, 4, 7, 0, null), (245, 17, 4, 7, 1, null), (245, 18, 4, 7, 2, null), (245, 19, 7, 3, 3, null), (245, 21, 8, 3, 3, null), (245, 24, 9, 3, 3, null), (245, 26, 5, 5, 3, null), (245, 31, 15, 4, 0, null),
  (245, 35, 10, 3, 3, null), (245, 37, 11, 3, 3, null), (245, 40, 5, 4, 3, null), (245, 47, 15, 7, 0, null), (245, 51, 6, 14, 3, null), (246, 0, 7, 1, 3, null), (246, 2, 8, 1, 3, null), (246, 4, 9, 1, 3, null),
  (246, 6, 10, 1, 3, null), (246, 16, 11, 1, 3, null), (246, 20, 0, 9, 3, null), (246, 22, 0, 11, 3, null), (246, 26, 0, 15, 3, null), (246, 32, 0, 13, 3, null), (246, 33, 0, 14, 3, null), (246, 44, 0, 12, 3, null),
  (246, 46, 4, 12, 3, null), (246, 50, 3, 8, 3, null), (246, 56, 3, 9, 3, null), (246, 68, 4, 5, 3, null), (246, 70, 4, 13, 3, null), (248, 0, 7, 0, 2, null), (248, 2, 8, 0, 2, null), (248, 4, 9, 0, 2, null),
  (248, 6, 10, 0, 2, null), (248, 16, 11, 0, 2, null), (248, 18, 7, 5, 0, null), (248, 20, 8, 5, 0, null), (248, 22, 9, 5, 0, null), (248, 32, 10, 5, 0, null), (248, 34, 11, 5, 0, null), (248, 38, 7, 6, 3, null),
  (248, 44, 8, 6, 3, null), (248, 48, 9, 6, 3, null), (248, 50, 10, 6, 3, null), (248, 54, 11, 6, 3, null), (248, 60, 7, 8, 3, null), (248, 64, 8, 8, 3, null), (248, 66, 9, 8, 3, null), (248, 70, 10, 8, 3, null),
  (248, 76, 11, 8, 3, null), (248, 80, 7, 9, 3, null), (248, 82, 8, 9, 3, null), (248, 86, 9, 9, 3, null), (248, 92, 10, 9, 3, null), (248, 96, 11, 9, 3, null), (250, 0, 7, 0, 2, null), (250, 2, 8, 0, 2, null),
  (250, 4, 9, 0, 2, null), (250, 6, 10, 0, 2, null), (250, 16, 11, 0, 2, null), (250, 18, 7, 5, 0, null), (250, 20, 8, 5, 0, null), (250, 22, 9, 5, 0, null), (250, 32, 10, 5, 0, null), (250, 34, 11, 5, 0, null),
  (250, 38, 7, 6, 3, null), (250, 44, 8, 6, 3, null), (250, 48, 9, 6, 3, null), (250, 50, 10, 6, 3, null), (250, 54, 11, 6, 3, null), (250, 60, 7, 8, 3, null), (250, 64, 8, 8, 3, null), (250, 66, 9, 8, 3, null),
  (250, 70, 10, 8, 3, null), (250, 76, 11, 8, 3, null), (250, 80, 7, 9, 3, null), (250, 82, 8, 9, 3, null), (250, 86, 9, 9, 3, null), (250, 92, 10, 9, 3, null), (250, 96, 11, 9, 3, null), (251, 0, 6, 0, 0, null),
  (251, 2, 6, 4, 1, null), (251, 4, 6, 1, 2, null), (251, 6, 6, 2, 3, null), (251, 16, 6, 6, 3, null), (251, 18, 6, 10, 3, null), (251, 20, 6, 9, 3, null), (251, 22, 6, 7, 3, null), (251, 32, 6, 5, 3, null),
  (251, 34, 6, 8, 3, null), (251, 36, 6, 11, 3, null), (251, 38, 6, 12, 3, null), (251, 48, 0, 1, 0, null), (251, 49, 1, 1, 1, null), (251, 50, 2, 1, 2, null), (251, 51, 0, 2, 2, null), (251, 52, 1, 2, 2, null),
  (251, 53, 0, 4, 3, null), (251, 54, 2, 1, 3, null), (251, 55, 1, 3, 3, null), (251, 72, 0, 6, 3, null), (251, 73, 0, 7, 3, null), (251, 74, 0, 8, 3, null), (251, 75, 0, 5, 3, null), (251, 76, 0, 0, 2, null),
  (251, 77, 14, 0, 0, 255), (251, 78, 14, 1, 0, 255), (251, 79, 14, 2, 0, 255), (251, 85, 14, 3, 0, 255), (251, 86, 14, 4, 0, 255), (251, 87, 14, 5, 0, 255), (251, 92, 14, 6, 0, 255), (251, 93, 14, 8, 0, 255),
  (251, 94, 14, 0, 1, 255), (251, 95, 14, 1, 1, 255), (251, 96, 14, 2, 1, 255), (251, 97, 14, 3, 1, 255), (253, 0, 14, 0, 0, 255), (253, 1, 14, 1, 0, 255), (253, 2, 14, 2, 0, 255), (253, 3, 14, 3, 0, 255),
  (253, 4, 14, 4, 0, 255), (253, 5, 14, 5, 0, 255), (253, 6, 14, 6, 0, 255), (253, 7, 14, 8, 0, 255), (253, 8, 14, 0, 1, 255), (253, 9, 14, 1, 1, 255), (253, 10, 14, 2, 1, 255), (253, 11, 14, 3, 1, 255),
  (253, 12, 4, 15, 0, null), (253, 13, 4, 15, 1, null), (253, 14, 4, 15, 2, null), (253, 15, 14, 10, 0, null), (253, 16, 4, 7, 0, null), (253, 17, 4, 7, 1, null), (253, 18, 4, 7, 2, null), (254, 0, 7, 2, 0, null),
  (254, 2, 8, 2, 0, null), (254, 4, 9, 2, 0, null), (254, 6, 10, 2, 0, null), (254, 16, 11, 2, 0, null), (254, 18, 7, 4, 2, null), (254, 20, 8, 4, 2, null), (254, 22, 9, 4, 2, null), (254, 32, 10, 4, 2, null),
  (254, 34, 11, 4, 2, null), (254, 36, 7, 7, 3, null), (254, 38, 8, 7, 3, null), (254, 48, 9, 7, 3, null), (254, 50, 10, 7, 3, null), (254, 52, 11, 7, 3, null), (254, 62, 15, 3, 0, null), (254, 63, 15, 10, 0, null),
  (254, 64, 15, 2, 0, null), (254, 65, 15, 1, 0, null), (254, 66, 15, 5, 0, null), (254, 67, 15, 6, 0, null), (254, 68, 15, 0, 0, null), (254, 69, 12, 13, 0, null), (254, 77, 12, 7, 0, null), (254, 78, 5, 1, 2, null),
  (254, 80, 5, 0, 0, null), (254, 81, 5, 2, 3, null), (254, 83, 5, 3, 3, null), (255, 0, 14, 0, 0, 255), (255, 1, 14, 1, 0, 255), (255, 2, 14, 2, 0, 255), (255, 3, 14, 3, 0, 255), (255, 4, 14, 4, 0, 255),
  (255, 5, 14, 5, 0, 255), (255, 6, 14, 6, 0, 255), (255, 7, 14, 8, 0, 255), (255, 8, 14, 0, 1, 255), (255, 9, 14, 1, 1, 255), (255, 10, 14, 2, 1, 255), (255, 11, 14, 3, 1, 255), (255, 12, 14, 9, 0, null),
  (255, 13, 14, 10, 0, null), (259, 0, 14, 0, 0, 255), (259, 1, 14, 1, 0, 255), (259, 2, 14, 2, 0, 255), (259, 3, 14, 3, 0, 255), (259, 4, 14, 4, 0, 255), (259, 5, 14, 5, 0, 255), (259, 6, 14, 6, 0, 255),
  (259, 7, 14, 8, 0, 255), (259, 8, 14, 0, 1, 255), (259, 9, 14, 1, 1, 255), (259, 10, 14, 2, 1, 255), (259, 11, 14, 3, 1, 255), (259, 12, 4, 15, 0, null), (259, 13, 4, 15, 1, null), (259, 14, 4, 15, 2, null),
  (259, 15, 14, 10, 0, null), (259, 16, 4, 7, 0, null), (259, 17, 4, 7, 1, null), (259, 18, 4, 7, 2, null), (376, 0, 14, 0, 0, 255), (376, 1, 14, 1, 0, 255), (376, 2, 14, 2, 0, 255), (376, 3, 14, 3, 0, 255),
  (376, 4, 14, 4, 0, 255), (376, 5, 14, 5, 0, 255), (376, 6, 14, 6, 0, 255), (376, 7, 14, 8, 0, 255), (376, 8, 14, 0, 1, 255), (376, 9, 14, 1, 1, 255), (376, 10, 14, 2, 1, 255), (376, 11, 14, 3, 1, 255),
  (376, 12, 4, 15, 0, null), (376, 13, 4, 15, 1, null), (376, 14, 4, 15, 2, null), (376, 15, 14, 10, 0, null), (376, 16, 4, 7, 0, null), (376, 17, 4, 7, 1, null), (376, 18, 4, 7, 2, null), (377, 0, 14, 0, 0, 255),
  (377, 1, 14, 1, 0, 255), (377, 2, 14, 2, 0, 255), (377, 3, 14, 3, 0, 255), (377, 4, 14, 4, 0, 255), (377, 5, 14, 5, 0, 255), (377, 6, 14, 6, 0, 255), (377, 7, 14, 8, 0, 255), (377, 8, 14, 0, 1, 255),
  (377, 9, 14, 1, 1, 255), (377, 10, 14, 2, 1, 255), (377, 11, 14, 3, 1, 255), (377, 12, 4, 15, 0, null), (377, 13, 4, 15, 1, null), (377, 14, 4, 15, 2, null), (377, 15, 14, 10, 0, null), (377, 16, 4, 7, 0, null),
  (377, 17, 4, 7, 1, null), (377, 18, 4, 7, 2, null), (415, 0, 14, 0, 0, 255), (415, 1, 14, 1, 0, 255), (415, 2, 14, 2, 0, 255), (415, 3, 14, 3, 0, 255), (415, 4, 14, 4, 0, 255), (415, 5, 14, 5, 0, 255),
  (415, 6, 14, 6, 0, 255), (415, 7, 14, 8, 0, 255), (415, 8, 14, 0, 1, 255), (415, 9, 14, 1, 1, 255), (415, 10, 14, 2, 1, 255), (415, 11, 14, 3, 1, 255), (415, 12, 4, 15, 0, null), (415, 13, 4, 15, 1, null),
  (415, 14, 4, 15, 2, null), (415, 15, 14, 10, 0, null), (415, 16, 4, 7, 0, null), (415, 17, 4, 7, 1, null), (415, 18, 4, 7, 2, null), (416, 0, 7, 39, 2, null), (416, 2, 8, 39, 2, null), (416, 4, 9, 39, 2, null),
  (416, 6, 10, 39, 2, null), (416, 16, 11, 39, 2, null), (416, 18, 7, 40, 3, null), (416, 20, 8, 40, 3, null), (416, 22, 9, 40, 3, null), (416, 32, 10, 40, 3, null), (416, 34, 11, 40, 3, null), (416, 36, 1, 0, 1, null),
  (416, 37, 0, 1, 0, null), (416, 38, 1, 1, 1, null), (416, 39, 0, 2, 2, null), (416, 48, 1, 4, 1, null), (416, 49, 0, 0, 1, null), (416, 50, 5, 0, 1, null), (416, 51, 5, 14, 1, null), (416, 60, 5, 15, 2, null),
  (416, 61, 5, 16, 3, null), (417, 0, 15, 3, 0, null), (417, 1, 15, 10, 0, null), (417, 2, 15, 1, 0, null), (417, 3, 15, 6, 0, null), (417, 4, 15, 20, 0, null), (545, 0, 14, 0, 0, 255), (545, 1, 14, 1, 0, 255),
  (545, 2, 14, 2, 0, 255), (545, 3, 14, 3, 0, 255), (545, 4, 14, 4, 0, 255), (545, 5, 14, 5, 0, 255), (545, 6, 14, 6, 0, 255), (545, 7, 14, 8, 0, 255), (545, 8, 14, 0, 1, 255), (545, 9, 14, 1, 1, 255),
  (545, 10, 14, 2, 1, 255), (545, 11, 14, 3, 1, 255), (545, 12, 4, 15, 0, null), (545, 13, 4, 15, 1, null), (545, 14, 4, 15, 2, null), (545, 15, 14, 10, 0, null), (545, 16, 4, 7, 0, null), (545, 17, 4, 7, 1, null),
  (545, 18, 4, 7, 2, null), (577, 0, 14, 0, 0, 255), (577, 1, 14, 1, 0, 255), (577, 2, 14, 2, 0, 255), (577, 3, 14, 3, 0, 255), (577, 4, 14, 4, 0, 255), (577, 5, 14, 5, 0, 255), (577, 6, 14, 6, 0, 255),
  (577, 7, 14, 8, 0, 255), (577, 8, 14, 0, 1, 255), (577, 9, 14, 1, 1, 255), (577, 10, 14, 2, 1, 255), (577, 11, 14, 3, 1, 255), (577, 12, 4, 15, 0, null), (577, 13, 4, 15, 1, null), (577, 14, 4, 15, 2, null),
  (577, 15, 14, 10, 0, null), (577, 16, 4, 7, 0, null), (577, 17, 4, 7, 1, null), (577, 18, 4, 7, 2, null), (578, 0, 0, 16, 3, null), (578, 1, 2, 8, 3, null), (578, 2, 2, 9, 3, null), (578, 3, 4, 14, 3, null),
  (578, 5, 4, 16, 3, null), (578, 7, 5, 6, 3, null), (590, 0, 7, 0, 2, null), (590, 2, 7, 6, 3, null), (590, 4, 7, 8, 3, null), (590, 6, 7, 9, 3, null), (590, 16, 8, 0, 2, null), (590, 18, 8, 6, 3, null),
  (590, 20, 8, 8, 3, null), (590, 22, 8, 9, 3, null), (590, 32, 9, 0, 2, null), (590, 34, 9, 6, 3, null), (590, 36, 9, 8, 3, null), (590, 38, 9, 9, 3, null), (590, 48, 10, 0, 2, null), (590, 50, 10, 6, 3, null),
  (590, 52, 10, 8, 3, null), (590, 54, 10, 9, 3, null), (590, 64, 11, 0, 2, null), (590, 66, 11, 6, 3, null), (590, 68, 11, 8, 3, null), (590, 70, 11, 9, 3, null), (590, 80, 0, 1, 0, null), (590, 81, 0, 2, 2, null),
  (590, 82, 0, 4, 3, null), (590, 83, 0, 3, 3, null), (590, 84, 0, 6, 3, null), (590, 85, 0, 7, 3, null), (590, 86, 0, 8, 3, null), (590, 87, 0, 5, 3, null), (590, 104, 6, 0, 0, null), (590, 106, 6, 2, 3, null),
  (590, 108, 6, 8, 3, null), (590, 110, 12, 7, 0, null), (590, 111, 14, 10, 0, null), (590, 118, 12, 13, 0, null), (591, 0, 15, 3, 0, null), (591, 1, 15, 10, 0, null), (591, 2, 15, 2, 0, null), (591, 3, 15, 5, 0, null),
  (591, 4, 15, 1, 0, null), (591, 5, 15, 6, 0, null), (591, 6, 15, 0, 0, null), (591, 7, 15, 4, 0, null), (591, 16, 7, 2, 0, null), (591, 18, 7, 4, 2, null), (591, 20, 7, 3, 3, null), (591, 22, 5, 1, 2, null),
  (591, 32, 8, 2, 0, null), (591, 34, 8, 4, 2, null), (591, 36, 8, 3, 3, null), (591, 46, 5, 2, 3, null), (591, 48, 9, 2, 0, null), (591, 50, 9, 4, 2, null), (591, 52, 9, 3, 3, null), (591, 64, 10, 2, 0, null),
  (591, 66, 10, 4, 2, null), (591, 68, 10, 3, 3, null), (591, 70, 5, 3, 3, null), (591, 80, 11, 2, 0, null), (591, 82, 11, 4, 2, null), (591, 84, 11, 3, 3, null), (591, 96, 5, 0, 0, null), (591, 97, 0, 1, 0, null),
  (591, 98, 6, 14, 3, null), (591, 100, 15, 7, 0, null), (591, 101, 14, 10, 0, null), (591, 102, 6, 0, 0, null), (591, 116, 14, 3, 0, 255), (591, 117, 14, 4, 0, 255), (591, 118, 14, 5, 0, 255), (591, 119, 14, 6, 0, 255),
  (592, 0, 12, 8, 0, null), (592, 1, 12, 9, 0, null), (592, 2, 12, 10, 0, null), (592, 3, 12, 11, 0, null), (592, 4, 12, 11, 1, null), (592, 5, 12, 11, 2, null), (592, 6, 12, 11, 3, null), (592, 7, 12, 11, 4, null),
  (592, 8, 7, 10, 0, null), (592, 10, 7, 11, 2, null), (592, 12, 7, 12, 3, null), (592, 14, 7, 13, 3, null), (592, 24, 8, 10, 0, null), (592, 26, 8, 11, 2, null), (592, 28, 8, 12, 3, null), (592, 30, 8, 13, 3, null),
  (592, 40, 9, 10, 0, null), (592, 42, 9, 11, 2, null), (592, 44, 9, 12, 3, null), (592, 46, 9, 13, 3, null), (592, 56, 10, 10, 0, null), (592, 58, 10, 11, 2, null), (592, 60, 10, 12, 3, null), (592, 62, 10, 13, 3, null),
  (592, 72, 11, 10, 0, null), (592, 74, 11, 11, 2, null), (592, 76, 11, 12, 3, null), (592, 78, 11, 13, 3, null), (592, 88, 4, 0, 0, null), (592, 90, 4, 2, 2, null), (592, 92, 4, 3, 3, null), (592, 94, 4, 11, 3, null),
  (592, 112, 4, 15, 0, null), (592, 113, 4, 15, 1, null), (592, 114, 4, 15, 2, null), (592, 115, 4, 7, 0, null), (592, 116, 4, 7, 1, null), (592, 117, 4, 7, 2, null), (592, 118, 14, 3, 0, 255), (592, 119, 14, 6, 0, 255),
  (593, 0, 15, 3, 0, null), (593, 1, 15, 10, 0, null), (593, 2, 15, 2, 0, null), (593, 3, 15, 1, 0, null), (593, 4, 15, 6, 0, null), (593, 5, 15, 0, 0, null), (593, 6, 15, 4, 0, null), (593, 7, 15, 7, 0, null),
  (593, 16, 8, 0, 2, null), (593, 18, 8, 9, 3, null), (593, 20, 8, 4, 2, null), (593, 22, 8, 3, 3, null), (593, 32, 9, 0, 2, null), (593, 34, 9, 9, 3, null), (593, 36, 9, 4, 2, null), (593, 38, 9, 3, 3, null),
  (593, 48, 10, 0, 2, null), (593, 50, 10, 9, 3, null), (593, 52, 10, 4, 2, null), (593, 54, 10, 3, 3, null), (593, 64, 11, 0, 2, null), (593, 66, 11, 9, 3, null), (593, 68, 11, 4, 2, null), (593, 70, 11, 3, 3, null),
  (593, 80, 0, 1, 0, null), (593, 81, 0, 2, 2, null), (593, 82, 0, 3, 3, null), (593, 83, 0, 6, 3, null), (593, 84, 0, 7, 3, null), (593, 85, 0, 8, 3, null), (593, 86, 0, 5, 3, null), (593, 87, 5, 0, 0, null),
  (593, 104, 6, 0, 0, null), (593, 106, 6, 2, 3, null), (593, 108, 6, 8, 3, null), (593, 110, 12, 7, 0, null), (593, 111, 14, 10, 0, null), (593, 118, 12, 13, 0, null), (594, 0, 7, 5, 0, null), (594, 2, 7, 25, 3, null),
  (594, 4, 7, 0, 2, null), (594, 6, 7, 6, 3, null), (594, 16, 8, 5, 0, null), (594, 18, 8, 25, 3, null), (594, 20, 8, 0, 2, null), (594, 22, 8, 6, 3, null), (594, 36, 9, 0, 2, null), (594, 38, 9, 6, 3, null),
  (594, 40, 9, 5, 0, null), (594, 42, 9, 25, 3, null), (594, 52, 10, 0, 2, null), (594, 54, 10, 6, 3, null), (594, 56, 10, 5, 0, null), (594, 58, 10, 25, 3, null), (594, 68, 11, 0, 2, null), (594, 70, 11, 6, 3, null),
  (594, 72, 11, 5, 0, null), (594, 74, 11, 25, 3, null), (594, 84, 14, 1, 0, 255), (594, 85, 14, 2, 0, 255), (594, 86, 14, 3, 0, 255), (594, 87, 14, 6, 0, 255), (594, 88, 2, 0, 0, null), (594, 89, 2, 1, 3, null),
  (594, 90, 2, 2, 3, null), (594, 91, 2, 8, 3, null), (594, 92, 12, 21, 0, null), (594, 93, 14, 10, 0, null), (594, 94, 6, 2, 3, null), (594, 108, 14, 4, 0, 255), (594, 109, 14, 5, 0, 255), (594, 110, 14, 0, 0, 255),
  (594, 111, 14, 8, 0, 255), (595, 0, 15, 3, 0, null), (595, 1, 15, 10, 0, null), (595, 2, 15, 1, 0, null), (595, 3, 15, 6, 0, null), (595, 4, 15, 20, 0, null), (595, 5, 15, 24, 0, null), (595, 6, 5, 21, 0, null),
  (595, 7, 14, 10, 0, null), (595, 16, 7, 39, 2, null), (595, 18, 7, 40, 3, null), (595, 20, 7, 41, 3, null), (595, 22, 5, 14, 1, null), (595, 23, 5, 15, 2, null), (595, 32, 8, 39, 2, null), (595, 34, 8, 40, 3, null),
  (595, 36, 8, 41, 3, null), (595, 48, 9, 39, 2, null), (595, 50, 9, 40, 3, null), (595, 52, 9, 41, 3, null), (595, 54, 5, 16, 3, null), (595, 55, 5, 17, 3, null), (595, 64, 10, 39, 2, null), (595, 66, 10, 40, 3, null),
  (595, 68, 10, 41, 3, null), (595, 80, 11, 39, 2, null), (595, 82, 11, 40, 3, null), (595, 84, 11, 41, 3, null), (595, 86, 5, 22, 0, null), (595, 87, 5, 23, 0, null), (596, 0, 7, 6, 3, null), (596, 2, 7, 8, 3, null),
  (596, 4, 7, 9, 3, null), (596, 6, 7, 59, 3, null), (596, 16, 8, 6, 3, null), (596, 18, 8, 8, 3, null), (596, 20, 8, 9, 3, null), (596, 22, 8, 59, 3, null), (596, 32, 9, 6, 3, null), (596, 34, 9, 8, 3, null),
  (596, 36, 9, 9, 3, null), (596, 46, 9, 59, 3, null), (596, 48, 11, 6, 3, null), (596, 50, 11, 8, 3, null), (596, 52, 11, 9, 3, null), (596, 62, 11, 59, 3, null), (596, 64, 14, 0, 0, 255), (596, 65, 14, 1, 0, 255),
  (596, 66, 14, 2, 0, 255), (596, 67, 14, 3, 0, 255), (596, 68, 14, 4, 0, 255), (596, 69, 14, 6, 0, 255), (596, 72, 0, 1, 0, null), (596, 73, 2, 0, 0, null), (596, 74, 2, 1, 3, null), (596, 75, 2, 2, 3, null),
  (596, 76, 1, 3, 3, null), (596, 77, 0, 32, 0, null), (596, 78, 15, 36, 0, null), (596, 79, 14, 10, 0, null), (596, 93, 14, 5, 0, 255), (596, 94, 14, 8, 0, 255), (596, 95, 14, 3, 1, 255);

-- Quem vendia convite e ficaria sem nada passa a ter poções.
create temp table a_mais (npc int, grupo int, numero int, nivel int, qtd int) on commit drop;
insert into a_mais values
  (244, 14, 0, 0, 255), (244, 14, 1, 0, 255), (244, 14, 2, 0, 255), (244, 14, 3, 0, 255), (244, 14, 4, 0, 255), (244, 14, 5, 0, 255), (244, 14, 6, 0, 255), (244, 14, 8, 0, 255),
  (244, 14, 0, 1, 255), (244, 14, 1, 1, 255), (244, 14, 2, 1, 255), (244, 14, 3, 1, 255), (255, 14, 0, 0, 255), (255, 14, 1, 0, 255), (255, 14, 2, 0, 255), (255, 14, 3, 0, 255),
  (255, 14, 4, 0, 255), (255, 14, 5, 0, 255), (255, 14, 6, 0, 255), (255, 14, 8, 0, 255), (255, 14, 0, 1, 255), (255, 14, 1, 1, 255), (255, 14, 2, 1, 255), (255, 14, 3, 1, 255);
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
  (590, 'Loja do Cavaleiro (BK)'), (591, 'Loja do Mago (SM)'), (592, 'Loja da Elfa (ME)'),
  (593, 'Loja do Gladiador (MG)'), (594, 'Loja do Lorde (DL)'), (595, 'Loja da Invocadora (SUM)'),
  (596, 'Loja do Lutador (RF)');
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
  (590, 0, 114, 131, 4), (591, 0, 114, 121, 4), (592, 0, 114, 119, 4), (593, 0, 114, 133, 4), (594, 0, 114, 135, 4), (595, 0, 114, 117, 4), (596, 0, 114, 137, 4),
  (590, 2, 204, 23, 4), (591, 2, 207, 30, 2), (592, 2, 209, 30, 2), (593, 2, 204, 21, 4), (594, 2, 204, 19, 4), (595, 2, 211, 30, 2), (596, 2, 213, 30, 2),
  (590, 3, 183, 104, 4), (591, 3, 193, 113, 4), (592, 3, 193, 115, 4), (593, 3, 184, 106, 4), (594, 3, 185, 108, 4), (595, 3, 193, 117, 4), (596, 3, 187, 110, 4),
  (590, 51, 26, 231, 3), (591, 51, 33, 239, 3), (592, 51, 38, 241, 3), (593, 51, 28, 233, 3), (594, 51, 28, 235, 3), (595, 51, 31, 238, 3), (596, 51, 24, 229, 3)
  ) l(npc, mapa, x, y, lado) join config."GameMapDefinition" m on m."Number" = l.mapa and m."Discriminator" = 0;

do $$ begin
  if (select count(*) from data."Item" i join vendedor v on i."ItemStorageId" = pg_temp.id_do_vendedor(1, v.npc)) <> (select count(*) from casa_da_loja where npc >= 590)
      or (select count(*) from config."MonsterSpawnArea" where "Id"::text like 'f3e41701-0008-%') <> 28 then
    raise exception 'cidades: faltou item ou lugar de algum vendedor de classe';
  end if;
end $$;

insert into preparo.aplicado (lote) values ('cidades-1');
\endif
