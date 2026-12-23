-- Spots: grupos de monstros nas saídas das cidades e na Arena. Roda junto com o preparo.sql, na mesma transação.
-- Entra uma vez só, marcado em preparo.aplicado: o que for mudado ou apagado depois no painel fica.
-- Para trocar a lista mais tarde, mude o nome do lote ("spots-1"): os spots deste arquivo saem e a lista nova entra.
-- Vale na próxima subida do jogo.
create schema if not exists preparo;
create table if not exists preparo.aplicado (lote text primary key, quando timestamptz not null default now());

select not exists (select from preparo.aplicado where lote = 'spots-1') as falta_spots \gset
\if :falta_spots

-- mapa, monstro, centro x, centro y, quantos por vez. O spot é um quadrado de 7 por 7 em volta do centro.
create temp table spot (n serial, mapa int, monstro int, x int, y int, quantos int) on commit drop;
insert into spot (mapa, monstro, x, y, quantos) values
  -- Lorencia, saída norte
  (0, 3, 124, 78, 6), -- Spider, nível 2
  (0, 2, 134, 78, 6), -- Budge Dragon, nível 4
  (0, 0, 144, 76, 6), -- Bull Fighter, nível 6
  -- Lorencia, saída sul
  (0, 1, 125, 175, 6), -- Hound, nível 9
  (0, 4, 135, 177, 6), -- Elite Bull Fighter, nível 12
  (0, 6, 145, 168, 6), -- Lich, nível 14
  -- Lorencia, saída leste
  (0, 2, 182, 118, 6), -- Budge Dragon, nível 4
  (0, 0, 183, 128, 6), -- Bull Fighter, nível 6
  (0, 1, 174, 138, 6), -- Hound, nível 9
  -- Lorencia, saída oeste
  (0, 4, 85, 118, 6), -- Elite Bull Fighter, nível 12
  (0, 7, 85, 128, 6), -- Giant, nível 17
  (0, 14, 86, 138, 6), -- Skeleton Warrior, nível 19
  -- Devias, saída sul
  (2, 24, 213, 86, 6), -- Worm, nível 20
  (2, 22, 223, 87, 6), -- Ice Monster, nível 22
  (2, 21, 233, 85, 6), -- Assassin, nível 26
  -- Devias, saída oeste
  (2, 23, 159, 32, 6), -- Hommerd, nível 24
  (2, 19, 159, 42, 6), -- Yeti, nível 30
  (2, 20, 157, 52, 6), -- Elite Yeti, nível 36
  -- Noria, saída leste
  (3, 26, 198, 140, 6), -- Goblin, nível 3
  (3, 27, 208, 142, 6), -- Chain Scorpion, nível 5
  (3, 33, 216, 124, 6), -- Elite Goblin, nível 8
  -- Noria, saída oeste
  (3, 33, 147, 106, 6), -- Elite Goblin, nível 8
  (3, 28, 147, 116, 6), -- Beetle Monster, nível 10
  (3, 29, 145, 126, 6), -- Hunter, nível 13
  -- Noria, saída norte
  (3, 30, 156, 69, 6), -- Forest Monster, nível 15
  (3, 31, 166, 69, 6), -- Agon, nível 16
  (3, 32, 155, 79, 6), -- Stone Golem, nível 18
  -- Elvenland, saída norte
  (51, 418, 37, 155, 6), -- Strange Rabbit, nível 4
  (51, 419, 47, 155, 6), -- Polluted Butterfly, nível 13
  (51, 420, 57, 153, 6), -- Hideous Rabbit, nível 19
  -- Elvenland, saída leste
  (51, 418, 108, 208, 6), -- Strange Rabbit, nível 4
  (51, 419, 108, 226, 6), -- Polluted Butterfly, nível 13
  (51, 421, 98, 206, 6), -- Werewolf, nível 24
  -- Arena, lista antiga, trocada pelo lote "arena-2" no fim do arquivo. Da chegada (102, 116) para o fundo: quanto mais longe, mais forte
  (6, 36, 90, 104, 5), -- Shadow, nível 47
  (6, 39, 90, 117, 5), -- Poison Shadow, nível 50
  (6, 34, 77, 103, 5), -- Cursed Wizard, nível 54
  (6, 41, 77, 116, 5), -- Death Cow, nível 57
  (6, 37, 90, 91, 5), -- Devil, nível 60
  (6, 40, 64, 109, 5), -- Death Knight, nível 62
  (6, 35, 79, 78, 5), -- Death Gorgon, nível 64
  (6, 51, 92, 78, 5), -- Great Bahamut, nível 66
  (6, 52, 51, 109, 5), -- Silver Valkyrie, nível 68
  (6, 48, 59, 96, 5), -- Lizard King, nível 70
  (6, 62, 80, 65, 5), -- Mutant, nível 72
  (6, 307, 93, 65, 5), -- Forest Orc, nível 74
  (6, 69, 38, 109, 5), -- Alquamos, nível 75
  (6, 60, 56, 83, 5), -- Bloody Wolf, nível 76
  (6, 71, 78, 52, 5), -- Mega Crust, nível 78
  (6, 351, 91, 52, 5), -- Splinter Wolf, nível 80
  (6, 57, 65, 50, 5), -- Iron Wheel, nível 80
  (6, 352, 25, 109, 5), -- Iron Rider, nível 82
  (6, 70, 56, 70, 5), -- Queen Rainer, nível 82
  (6, 58, 80, 39, 5), -- Tantallos, nível 83
  (6, 293, 93, 39, 5), -- Poison Golem, nível 84
  (6, 61, 52, 48, 5), -- Beam Knight, nível 84
  (6, 353, 65, 37, 5), -- Satyros, nível 85
  (6, 73, 12, 109, 5), -- Drakan, nível 86
  (6, 354, 78, 26, 5), -- Blade Hunter, nível 88
  (6, 480, 91, 26, 5), -- Zombie Fighter, nível 90
  (6, 292, 38, 61, 5), -- Queen Bee, nível 92
  (6, 355, 51, 30, 5), -- Kentauros, nível 93
  (6, 304, 38, 74, 5), -- Witch Queen, nível 94
  (6, 72, 39, 48, 5), -- Phantom Knight, nível 96
  (6, 356, 69, 13, 5), -- Gigantis, nível 98
  (6, 75, 82, 13, 5), -- Great Drakan, nível 100
  (6, 350, 95, 13, 5), -- Berserker, nível 100
  (6, 291, 25, 65, 5), -- Fire Golem, nível 102
  (6, 357, 38, 21, 5), -- Genocider, nível 105
  (6, 571, 38, 34, 5), -- Orcus, nível 105
  (6, 448, 38, 87, 5), -- Ghost Napin, nível 106
  (6, 486, 26, 47, 5), -- Blood Assassin, nível 107
  (6, 489, 56, 3, 5), -- Burning Lava Giant, nível 111
  (6, 549, 19, 78, 5), -- Bloody Orc, nível 114
  (6, 359, 12, 65, 5), -- Twin Tale, nível 117
  (6, 360, 25, 24, 5), -- Dreadfear, nível 119
  (6, 553, 29, 8, 5), -- Berserker Warrior, nível 123
  (6, 555, 42, 8, 5), -- Gigantis Warrior, nível 128
  (6, 557, 13, 47, 5), -- Sapi Queen, nível 131
  (6, 457, 12, 24, 5), -- Coolutin, nível 132
  (6, 559, 16, 3, 5), -- Shadow Master, nível 137
  (6, 565, 3, 8, 5) -- Dark Iron Knight, nível 148
;

-- Sem os mapas ou os monstros (banco ainda sendo criado), falha e a rotina tenta de novo.
do $$ begin
  if exists (select from spot s where not exists (select from config."MonsterDefinition" where "Number" = s.monstro)
      or not exists (select from config."GameMapDefinition" where "Number" = s.mapa)) then
    raise exception 'spots: falta mapa ou monstro no banco';
  end if;
end $$;

delete from config."MonsterSpawnArea" where "Id"::text like 'f3e41700-0001-4000-8000-%';
insert into config."MonsterSpawnArea" ("Id", "MonsterDefinitionId", "GameMapId", "X1", "Y1", "X2", "Y2", "Direction", "Quantity", "SpawnTrigger", "WaveNumber")
select ('f3e41700-0001-4000-8000-' || lpad(s.n::text, 12, '0'))::uuid, d."Id", m."Id", s.x - 3, s.y - 3, s.x + 3, s.y + 3, 0, s.quantos, 0, 0
from spot s
join config."MonsterDefinition" d on d."Number" = s.monstro
join config."GameMapDefinition" m on m."Number" = s.mapa;

-- Respawn de 3 segundos. O tempo é do monstro, não do spot: ele também volta mais rápido nos outros mapas.
update config."MonsterDefinition" set "RespawnDelay" = '3 seconds'
  where "Number" in (select monstro from spot) and "RespawnDelay" > '3 seconds';

insert into preparo.aplicado (lote) values ('spots-1');
\endif

-- Arena: 14 spots dentro dos cercados e 24 fora. As portas dos cercados são abertas pelo plugin (publico/jogo/trava/Arena.cs).
-- Lote à parte, para não mexer nas cidades: apaga os spots antigos da Arena e põe estes. Também entra uma vez só.
select not exists (select from preparo.aplicado where lote = 'arena-2') as falta_arena \gset
\if :falta_arena

-- monstro, centro x, centro y, quantos por vez.
create temp table spot_arena (n serial, monstro int, x int, y int, quantos int) on commit drop;
insert into spot_arena (monstro, x, y, quantos) values
  -- Dentro dos cercados: 8 por vez, dos mais perto da chegada para os mais longe
  (39, 47, 75, 8), -- Poison Shadow, nível 50
  (37, 47, 94, 8), -- Devil, nível 60
  (51, 66, 67, 8), -- Great Bahamut, nível 66
  (62, 66, 83, 8), -- Mutant, nível 72
  (69, 47, 57, 8), -- Alquamos, nível 75
  (57, 47, 39, 8), -- Iron Wheel, nível 80
  (70, 30, 75, 8), -- Queen Rainer, nível 82
  (58, 30, 57, 8), -- Tantallos, nível 83
  (480, 30, 39, 8), -- Zombie Fighter, nível 90
  (72, 30, 92, 8), -- Phantom Knight, nível 96
  (291, 11, 75, 8), -- Fire Golem, nível 102
  (357, 11, 57, 8), -- Genocider, nível 105
  (555, 11, 39, 8), -- Gigantis Warrior, nível 128
  (457, 11, 92, 8), -- Coolutin, nível 132
  -- Fora dos cercados: metade dos que havia, nos mesmos lugares
  (36, 90, 104, 5), -- Shadow, nível 47
  (41, 77, 116, 5), -- Death Cow, nível 57
  (35, 79, 78, 5), -- Death Gorgon, nível 64
  (52, 51, 109, 5), -- Silver Valkyrie, nível 68
  (48, 59, 96, 5), -- Lizard King, nível 70
  (60, 56, 83, 5), -- Bloody Wolf, nível 76
  (351, 91, 52, 5), -- Splinter Wolf, nível 80
  (61, 52, 48, 5), -- Beam Knight, nível 84
  (353, 65, 37, 5), -- Satyros, nível 85
  (73, 12, 109, 5), -- Drakan, nível 86
  (354, 78, 26, 5), -- Blade Hunter, nível 88
  (355, 51, 30, 5), -- Kentauros, nível 93
  (304, 38, 74, 5), -- Witch Queen, nível 94
  (356, 69, 13, 5), -- Gigantis, nível 98
  (350, 95, 13, 5), -- Berserker, nível 100
  (571, 38, 34, 5), -- Orcus, nível 105
  (486, 26, 47, 5), -- Blood Assassin, nível 107
  (489, 56, 3, 5), -- Burning Lava Giant, nível 111
  (549, 19, 78, 5), -- Bloody Orc, nível 114
  (359, 12, 65, 5), -- Twin Tale, nível 117
  (360, 25, 24, 5), -- Dreadfear, nível 119
  (553, 29, 8, 5), -- Berserker Warrior, nível 123
  (559, 16, 3, 5), -- Shadow Master, nível 137
  (565, 3, 8, 5) -- Dark Iron Knight, nível 148
;

do $$ begin
  if exists (select from spot_arena s where not exists (select from config."MonsterDefinition" where "Number" = s.monstro))
      or not exists (select from config."GameMapDefinition" where "Number" = 6) then
    raise exception 'spots: falta a Arena ou um monstro no banco';
  end if;
end $$;

delete from config."MonsterSpawnArea" s using config."GameMapDefinition" m
  where m."Id" = s."GameMapId" and m."Number" = 6 and s."Id"::text like 'f3e41700-%';
insert into config."MonsterSpawnArea" ("Id", "MonsterDefinitionId", "GameMapId", "X1", "Y1", "X2", "Y2", "Direction", "Quantity", "SpawnTrigger", "WaveNumber")
select ('f3e41700-0002-4000-8000-' || lpad(s.n::text, 12, '0'))::uuid, d."Id", m."Id", s.x - 3, s.y - 3, s.x + 3, s.y + 3, 0, s.quantos, 0, 0
from spot_arena s
join config."MonsterDefinition" d on d."Number" = s.monstro
join config."GameMapDefinition" m on m."Number" = 6;

update config."MonsterDefinition" set "RespawnDelay" = '3 seconds'
  where "Number" in (select monstro from spot_arena) and "RespawnDelay" > '3 seconds';

insert into preparo.aplicado (lote) values ('arena-2');
\endif
