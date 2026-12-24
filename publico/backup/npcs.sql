-- NPCs: o Lahap (junta e separa joias) ao lado de cada baú, e a loja de quem vende poção arrumada. Roda junto com o pocoes.sql, depois dele.
-- Entra uma vez só, marcado em preparo.aplicado: o que for mudado depois no painel fica. Vale na próxima subida do jogo.
create schema if not exists preparo;
create table if not exists preparo.aplicado (lote text primary key, quando timestamptz not null default now());

select not exists (select from preparo.aplicado where lote = 'npcs-1') as falta_lahap \gset
\if :falta_lahap

-- A três casas do Baz, em lugar seguro e livre. Os Lahap de Devias, Crywolf e Elvenland continuam onde estavam.
create temp table lahap (mapa int, x int, y int, lado int) on commit drop;
insert into lahap values
  (0, 150, 144, 2), (0, 146, 113, 4), -- Lorencia
  (2, 220, 66, 3),   -- Devias
  (3, 172, 93, 4),   -- Noria
  (4, 202, 79, 4),   -- Lost Tower
  (6, 55, 140, 2),   -- Arena
  (7, 20, 17, 2),    -- Atlans
  (34, 110, 56, 2),  -- Crywolf
  (51, 48, 229, 2),  -- Elvenland
  (80, 122, 93, 4), (80, 120, 132, 3), (80, 158, 123, 2); -- Karutan 1

do $$ begin
  if (select count(*) from lahap l join config."GameMapDefinition" m on m."Number" = l.mapa and m."Discriminator" = 0) <> 12
      or not exists (select from config."MonsterDefinition" where "Number" = 256) then
    raise exception 'npcs: falta um mapa ou o Lahap no banco';
  end if;
end $$;

insert into config."MonsterSpawnArea" ("Id", "MonsterDefinitionId", "GameMapId", "X1", "Y1", "X2", "Y2", "Direction", "Quantity", "SpawnTrigger", "WaveNumber")
select ('f3e41701-0003-4000-8000-' || lpad(l.mapa::text, 4, '0') || lpad(l.x::text, 4, '0') || lpad(l.y::text, 4, '0'))::uuid,
  n."Id", m."Id", l.x, l.y, l.x, l.y, l.lado, 1, 0, 0
from lahap l
join config."GameMapDefinition" m on m."Number" = l.mapa and m."Discriminator" = 0
join config."MonsterDefinition" n on n."Number" = 256;

insert into preparo.aplicado (lote) values ('npcs-1');
\endif

select not exists (select from preparo.aplicado where lote = 'npcs-2') as falta_arrumar \gset
\if :falta_arrumar

-- A loja tem 8 colunas, e a casa é linha x 8 + coluna. Todos começam igual (o Hanzo, no fim da loja dele):
--   maçã, vida pequena, média, grande, grande x3 | mana pequena, média, grande
--   as mesmas de cima, +1                        | antídoto embaixo da mana
--   flechas +0, +1, +2                           | virotes +0, +1, +2
create temp table arrumada (npc int, casa int, grupo int, numero int, nivel int, qtd int) on commit drop;
insert into arrumada
  select n.npc, n.inicio + p.casa, p.grupo, p.numero, p.nivel, p.qtd
  from (values (231, 0), (242, 0), (245, 0), (251, 96), (253, 0), (259, 0), (376, 0), (377, 0), (415, 0), (545, 0), (577, 0)) n(npc, inicio)
  cross join (values (0, 14, 0, 0, 255), (1, 14, 1, 0, 255), (2, 14, 2, 0, 255), (3, 14, 3, 0, 255), (4, 14, 3, 0, 3),
    (5, 14, 4, 0, 255), (6, 14, 5, 0, 255), (7, 14, 6, 0, 255),
    (8, 14, 0, 1, 255), (9, 14, 1, 1, 255), (10, 14, 2, 1, 255), (11, 14, 3, 1, 255), (13, 14, 8, 0, 255),
    (16, 4, 15, 0, 255), (17, 4, 15, 1, 255), (18, 4, 15, 2, 255), (21, 4, 7, 0, 255), (22, 4, 7, 1, 255), (23, 4, 7, 2, 255)) p(casa, grupo, numero, nivel, qtd)
  where n.npc <> 251 or p.grupo = 14;
-- Embaixo, a Armadura do Guarda e o Pergaminho do Portal.
insert into arrumada select npc, 24, 13, 29, 0, 1 from (values (231), (253), (259), (376), (377), (415), (545), (577)) n(npc);
insert into arrumada select npc, 26, 14, 10, 0, 1 from (values (231), (253), (259), (376), (377), (415), (545), (577)) n(npc);
-- Lala: os orbes em uma linha e cada set em uma coluna (Vinha, Seda e Vento), do elmo às botas.
insert into arrumada select 242, 24 + o, 12, case when o < 3 then 8 + o else 11 end, greatest(o - 3, 0), 1 from generate_series(0, 7) o;
insert into arrumada select 242, 32 + 2 * s + 16 * p, 7 + p, 10 + s, case s when 0 then case when p < 3 then 0 else 3 end when 1 then 2 else 3 end, null
  from generate_series(0, 2) s, generate_series(0, 4) p;
insert into arrumada values (242, 38, 13, 29, 0, 1), (242, 54, 14, 10, 0, 1);
-- Izabel: o set Lendário em uma coluna; cajados, escudo e pergaminhos ao lado.
insert into arrumada select 245, 24 + 16 * p, 7 + p, 3, 3, null from generate_series(0, 4) p;
insert into arrumada values (245, 26, 5, 4, 3, null), (245, 28, 5, 5, 3, null), (245, 58, 6, 14, 3, null),
  (245, 60, 15, 4, 0, 1), (245, 61, 15, 7, 0, 1), (245, 30, 13, 29, 0, 1), (245, 46, 14, 10, 0, 1);
-- Hanzo: duas espadas estavam na mesma casa, uma escondida embaixo da outra. O resto das armas dele fica onde está.
insert into arrumada values (251, 74, 0, 7, 3, null), (251, 75, 0, 8, 3, null), (251, 76, 0, 5, 3, null);

create temp table mudanca on commit drop as
  select m."Number" npc, i."Id" id, a.casa,
    row_number() over (partition by i."Id" order by a.casa) opcao, row_number() over (partition by m."Number", a.casa order by i."Id") repetido
  from config."MonsterDefinition" m
  join data."Item" i on i."ItemStorageId" = m."MerchantStoreId"
  join config."ItemDefinition" d on d."Id" = i."DefinitionId"
  left join arrumada a on a.npc = m."Number" and a.grupo = d."Group" and a.numero = d."Number" and a.nivel = i."Level" and (a.qtd is null or a.qtd = i."Durability")
  where m."Number" in (select npc from arrumada);

-- Loja mudada no painel fica como está: só arruma quando cada item dela é um dos de fábrica, sem faltar nem sobrar.
create temp table mexida on commit drop as
  select npc from mudanca where opcao > 1 or casa is not null and repetido > 1 or casa is null and npc <> 251
  union select a.npc from arrumada a where not exists (select from mudanca m where m.npc = a.npc and m.casa = a.casa);
update data."Item" i set "ItemSlot" = m.casa from mudanca m
  where m.id = i."Id" and m.casa is not null and m.npc not in (select npc from mexida);
do $$ declare fora text := (select string_agg(npc::text, ', ' order by npc) from mexida); begin
  if fora is not null then raise warning 'npcs: loja mudada, não arrumei os NPCs %', fora; end if;
end $$;

insert into preparo.aplicado (lote) values ('npcs-2');
\endif
