-- Spots: grupos de monstros que nascem todos no mesmo ponto, nas saídas das cidades, na Arena e nos mapas de caça.
-- Roda junto com o preparo.sql, na mesma transação. Os monstros de fábrica, espalhados pelos mapas, continuam.
-- Entra uma vez só, marcado em preparo.aplicado: o que for mudado ou apagado depois no painel fica.
-- Para trocar a lista mais tarde, mude o nome do lote ("spots-2"): todos os spots daqui saem e a lista nova entra.
-- As portas dos cercados da Arena são abertas pelo plugin (publico/jogo/trava/Arena.cs). Vale na próxima subida do jogo.
create schema if not exists preparo;
create table if not exists preparo.aplicado (lote text primary key, quando timestamptz not null default now());

select not exists (select from preparo.aplicado where lote = 'spots-2') as falta_spots \gset
\if :falta_spots

-- mapa, monstro, x, y, quantos nascem no ponto.
create temp table spot (n serial, mapa int, monstro int, x int, y int, quantos int) on commit drop;
insert into spot (mapa, monstro, x, y, quantos) values
  -- Lorencia, saída norte
  (0, 3, 124, 78, 10), -- Spider, nível 2
  (0, 2, 134, 78, 10), -- Budge Dragon, nível 4
  (0, 0, 144, 76, 10), -- Bull Fighter, nível 6
  -- Lorencia, saída sul
  (0, 1, 125, 175, 10), -- Hound, nível 9
  (0, 4, 135, 177, 10), -- Elite Bull Fighter, nível 12
  (0, 6, 145, 168, 10), -- Lich, nível 14
  -- Lorencia, saída leste
  (0, 2, 182, 118, 10), -- Budge Dragon, nível 4
  (0, 0, 183, 128, 10), -- Bull Fighter, nível 6
  (0, 1, 174, 138, 10), -- Hound, nível 9
  -- Lorencia, saída oeste
  (0, 4, 85, 118, 10), -- Elite Bull Fighter, nível 12
  (0, 7, 85, 128, 10), -- Giant, nível 17
  (0, 14, 86, 138, 10), -- Skeleton Warrior, nível 19
  -- Devias, saída sul
  (2, 24, 213, 86, 10), -- Worm, nível 20
  (2, 22, 223, 87, 10), -- Ice Monster, nível 22
  (2, 21, 233, 85, 10), -- Assassin, nível 26
  -- Devias, saída oeste
  (2, 23, 159, 32, 10), -- Hommerd, nível 24
  (2, 19, 159, 42, 10), -- Yeti, nível 30
  (2, 20, 157, 52, 10), -- Elite Yeti, nível 36
  -- Noria, saída leste
  (3, 26, 198, 140, 10), -- Goblin, nível 3
  (3, 27, 208, 142, 10), -- Chain Scorpion, nível 5
  (3, 33, 216, 124, 10), -- Elite Goblin, nível 8
  -- Noria, saída oeste
  (3, 33, 147, 106, 10), -- Elite Goblin, nível 8
  (3, 28, 147, 116, 10), -- Beetle Monster, nível 10
  (3, 29, 145, 126, 10), -- Hunter, nível 13
  -- Noria, saída norte
  (3, 30, 156, 69, 10), -- Forest Monster, nível 15
  (3, 31, 166, 69, 10), -- Agon, nível 16
  (3, 32, 155, 79, 10), -- Stone Golem, nível 18
  -- Elvenland, saída norte
  (51, 418, 37, 155, 10), -- Strange Rabbit, nível 4
  (51, 419, 47, 155, 10), -- Polluted Butterfly, nível 13
  (51, 420, 57, 153, 10), -- Hideous Rabbit, nível 19
  -- Elvenland, saída leste
  (51, 418, 108, 208, 10), -- Strange Rabbit, nível 4
  (51, 419, 108, 226, 10), -- Polluted Butterfly, nível 13
  (51, 421, 98, 206, 10), -- Werewolf, nível 24
  -- Arena, dentro dos cercados: do mais perto da chegada para o mais longe
  (6, 39, 47, 75, 15), -- Poison Shadow, nível 50
  (6, 37, 47, 94, 15), -- Devil, nível 60
  (6, 51, 66, 67, 15), -- Great Bahamut, nível 66
  (6, 62, 66, 83, 15), -- Mutant, nível 72
  (6, 69, 47, 57, 15), -- Alquamos, nível 75
  (6, 57, 47, 39, 15), -- Iron Wheel, nível 80
  (6, 70, 30, 75, 15), -- Queen Rainer, nível 82
  (6, 58, 30, 57, 15), -- Tantallos, nível 83
  (6, 480, 30, 39, 15), -- Zombie Fighter, nível 90
  (6, 72, 30, 92, 15), -- Phantom Knight, nível 96
  (6, 291, 11, 75, 15), -- Fire Golem, nível 102
  (6, 357, 11, 57, 15), -- Genocider, nível 105
  (6, 555, 11, 39, 15), -- Gigantis Warrior, nível 128
  (6, 457, 11, 92, 15), -- Coolutin, nível 132
  -- Arena, fora dos cercados
  (6, 36, 90, 104, 8), -- Shadow, nível 47
  (6, 41, 77, 116, 8), -- Death Cow, nível 57
  (6, 35, 79, 78, 8), -- Death Gorgon, nível 64
  (6, 52, 51, 109, 8), -- Silver Valkyrie, nível 68
  (6, 48, 59, 96, 8), -- Lizard King, nível 70
  (6, 60, 56, 83, 8), -- Bloody Wolf, nível 76
  (6, 351, 91, 52, 8), -- Splinter Wolf, nível 80
  (6, 61, 52, 48, 8), -- Beam Knight, nível 84
  (6, 353, 65, 37, 8), -- Satyros, nível 85
  (6, 73, 12, 109, 8), -- Drakan, nível 86
  (6, 354, 78, 26, 8), -- Blade Hunter, nível 88
  (6, 355, 51, 30, 8), -- Kentauros, nível 93
  (6, 304, 38, 74, 8), -- Witch Queen, nível 94
  (6, 356, 69, 13, 8), -- Gigantis, nível 98
  (6, 350, 95, 13, 8), -- Berserker, nível 100
  (6, 571, 38, 34, 8), -- Orcus, nível 105
  (6, 486, 26, 47, 8), -- Blood Assassin, nível 107
  (6, 489, 56, 3, 8), -- Burning Lava Giant, nível 111
  (6, 549, 19, 78, 8), -- Bloody Orc, nível 114
  (6, 359, 12, 65, 8), -- Twin Tale, nível 117
  (6, 360, 25, 24, 8), -- Dreadfear, nível 119
  (6, 553, 29, 8, 8), -- Berserker Warrior, nível 123
  (6, 559, 16, 3, 8), -- Shadow Master, nível 137
  (6, 565, 3, 8, 8), -- Dark Iron Knight, nível 148
  -- Dungeon
  (1, 14, 3, 219, 10), -- Skeleton Warrior, nível 19
  (1, 17, 128, 232, 10), -- Cyclops, nível 28
  (1, 11, 240, 247, 10), -- Ghost, nível 32
  (1, 15, 212, 151, 10), -- Skeleton Archer, nível 34
  (1, 5, 123, 120, 10), -- Hell Hound, nível 38
  (1, 16, 248, 20, 10), -- Elite Skeleton, nível 42
  (1, 9, 34, 4, 10), -- Thunder Lich, nível 44
  (1, 8, 15, 113, 10), -- Poison Bull, nível 46
  -- Lost Tower
  (4, 36, 164, 16, 10), -- Shadow, nível 47
  (4, 36, 245, 117, 10), -- Shadow, nível 47
  (4, 39, 245, 224, 10), -- Poison Shadow, nível 50
  (4, 34, 133, 215, 10), -- Cursed Wizard, nível 54
  (4, 41, 116, 134, 10), -- Death Cow, nível 57
  (4, 37, 7, 52, 10), -- Devil, nível 60
  (4, 40, 47, 247, 10), -- Death Knight, nível 62
  (4, 35, 14, 137, 10), -- Death Gorgon, nível 64
  -- Atlans
  (7, 45, 19, 125, 10), -- Bahamut, nível 43
  (7, 46, 48, 9, 10), -- Vepar, nível 45
  (7, 47, 240, 11, 10), -- Valkyrie, nível 46
  (7, 47, 142, 15, 10), -- Valkyrie, nível 46
  (7, 51, 126, 167, 10), -- Great Bahamut, nível 66
  (7, 52, 29, 231, 10), -- Silver Valkyrie, nível 68
  (7, 52, 224, 108, 10), -- Silver Valkyrie, nível 68
  (7, 48, 232, 206, 10), -- Lizard King, nível 70
  -- Tarkan
  (8, 62, 132, 15, 10), -- Mutant, nível 72
  (8, 60, 181, 123, 10), -- Bloody Wolf, nível 76
  (8, 57, 21, 92, 10), -- Iron Wheel, nível 80
  (8, 57, 123, 73, 10), -- Iron Wheel, nível 80
  (8, 58, 176, 214, 10), -- Tantallos, nível 83
  (8, 58, 105, 130, 10), -- Tantallos, nível 83
  (8, 61, 11, 246, 10), -- Beam Knight, nível 84
  (8, 61, 98, 207, 10), -- Beam Knight, nível 84
  -- Icarus
  (10, 69, 12, 27, 10), -- Alquamos, nível 75
  (10, 71, 93, 47, 10), -- Mega Crust, nível 78
  (10, 70, 85, 88, 10), -- Queen Rainer, nível 82
  (10, 73, 36, 79, 10), -- Drakan, nível 86
  (10, 74, 29, 104, 10), -- Alpha Crust, nível 92
  (10, 72, 42, 135, 10), -- Phantom Knight, nível 96
  (10, 75, 43, 238, 10), -- Great Drakan, nível 100
  (10, 75, 47, 189, 10), -- Great Drakan, nível 100
  -- Aida
  (33, 308, 118, 16, 10), -- Death Tree, nível 72
  (33, 307, 236, 135, 10), -- Forest Orc, nível 74
  (33, 306, 237, 38, 10), -- Death Rider, nível 78
  (33, 305, 133, 133, 10), -- Blue Golem, nível 84
  (33, 549, 215, 238, 10), -- Bloody Orc, nível 114
  (33, 550, 127, 224, 10), -- Bloody Death Rider, nível 115
  (33, 551, 25, 61, 10), -- Bloody Golem, nível 117
  (33, 552, 32, 205, 10), -- Bloody Witch Queen, nível 120
  -- Crywolf Fortress
  (34, 312, 21, 88, 10), -- Bow Scout, nível 97
  (34, 310, 178, 22, 10), -- Hammer Scout, nível 97
  (34, 311, 117, 99, 10), -- Lance Scout, nível 97
  (34, 313, 240, 131, 10), -- Werewolf, nível 118
  (34, 314, 16, 156, 10), -- Scout(Hero), nível 123
  (34, 315, 222, 189, 10), -- Werewolf(Hero), nível 127
  (34, 316, 153, 215, 10), -- Balram, nível 132
  (34, 317, 65, 234, 10), -- Soram, nível 134
  -- Kanturu I
  (37, 351, 36, 234, 10), -- Splinter Wolf, nível 80
  (37, 352, 207, 187, 10), -- Iron Rider, nível 82
  (37, 353, 231, 96, 10), -- Satyros, nível 85
  (37, 354, 187, 7, 10), -- Blade Hunter, nível 88
  (37, 357, 32, 76, 10), -- Genocider, nível 105
  (37, 554, 52, 153, 10), -- Kentauros Warrior, nível 126
  (37, 555, 120, 160, 10), -- Gigantis Warrior, nível 128
  (37, 556, 131, 81, 10), -- Genocider Warrior, nível 129
  -- Kanturu III
  (38, 359, 99, 85, 10), -- Twin Tale, nível 117
  (38, 359, 149, 85, 10), -- Twin Tale, nível 117
  (38, 359, 197, 136, 10), -- Twin Tale, nível 117
  (38, 358, 195, 105, 10), -- Persona, nível 118
  (38, 358, 171, 141, 10), -- Persona, nível 118
  (38, 360, 137, 142, 10), -- Dreadfear, nível 119
  (38, 360, 110, 140, 10), -- Dreadfear, nível 119
  (38, 360, 164, 112, 10), -- Dreadfear, nível 119
  -- Swamp Of Calmness
  (56, 441, 173, 215, 10), -- Sapi-Unus, nível 95
  (56, 445, 234, 9, 10), -- Shadow Knight, nível 100
  (56, 443, 86, 220, 10), -- Sapi-Tres, nível 102
  (56, 446, 24, 10, 10), -- Shadow Look, nível 104
  (56, 449, 10, 192, 10), -- Blaze Napin, nível 107
  (56, 557, 23, 102, 10), -- Sapi Queen, nível 131
  (56, 558, 128, 29, 10), -- Ice Napin, nível 135
  (56, 559, 182, 124, 10), -- Shadow Master, nível 137
  -- LaCleon
  (57, 454, 141, 113, 10), -- Ice Walker, nível 102
  (57, 456, 168, 217, 10), -- Ice Giant, nível 122
  (57, 457, 207, 26, 10), -- Coolutin, nível 132
  (57, 562, 102, 109, 10), -- Dark Mammoth, nível 140
  (57, 458, 233, 113, 10), -- Iron Knight, nível 142
  (57, 563, 26, 216, 10), -- Dark Giant, nível 143
  (57, 564, 62, 135, 10), -- Dark Coolutin, nível 145
  (57, 565, 31, 51, 10), -- Dark Iron Knight, nível 148
  -- Vulcanus
  (63, 480, 27, 98, 10), -- Zombie Fighter, nível 90
  (63, 480, 50, 14, 10), -- Zombie Fighter, nível 90
  (63, 482, 39, 230, 10), -- Resurrected Gladiator, nível 93
  (63, 484, 140, 215, 10), -- Ash Slaughterer, nível 100
  (63, 486, 241, 126, 10), -- Blood Assassin, nível 107
  (63, 487, 178, 115, 10), -- Cruel Blood Assassin, nível 109
  (63, 489, 165, 11, 10), -- Burning Lava Giant, nível 111
  (63, 490, 237, 52, 10), -- Ruthless Lava Giant, nível 113
  -- Karutan 1
  (80, 569, 62, 123, 10), -- Venomous Chain Scorpion, nível 99
  (80, 569, 136, 65, 10), -- Venomous Chain Scorpion, nível 99
  (80, 570, 230, 162, 10), -- Bone Scorpion, nível 103
  (80, 570, 146, 165, 10), -- Bone Scorpion, nível 103
  (80, 571, 206, 34, 10), -- Orcus, nível 105
  (80, 571, 180, 102, 10), -- Orcus, nível 105
  (80, 573, 42, 56, 10), -- Crypta, nível 111
  (80, 574, 38, 173, 10), -- Crypos, nível 114
  -- Karutan 2
  (81, 571, 53, 165, 10), -- Orcus, nível 105
  (81, 571, 131, 146, 10), -- Orcus, nível 105
  (81, 572, 208, 171, 10), -- Gollock, nível 108
  (81, 572, 140, 117, 10), -- Gollock, nível 108
  (81, 575, 221, 48, 10), -- Condra, nível 117
  (81, 575, 152, 47, 10), -- Condra, nível 117
  (81, 576, 87, 42, 10), -- Narcondra, nível 120
  (81, 576, 206, 110, 10) -- Narcondra, nível 120
;

-- Sem os mapas ou os monstros (banco ainda sendo criado), falha e a rotina tenta de novo.
do $$ begin
  if exists (select from spot s where not exists (select from config."MonsterDefinition" where "Number" = s.monstro)
      or not exists (select from config."GameMapDefinition" where "Number" = s.mapa)) then
    raise exception 'spots: falta mapa ou monstro no banco';
  end if;
end $$;

delete from config."MonsterSpawnArea" where "Id"::text like 'f3e41700-%';
insert into config."MonsterSpawnArea" ("Id", "MonsterDefinitionId", "GameMapId", "X1", "Y1", "X2", "Y2", "Direction", "Quantity", "SpawnTrigger", "WaveNumber")
select ('f3e41700-0001-4000-8000-' || lpad(s.n::text, 12, '0'))::uuid, d."Id", m."Id", s.x, s.y, s.x, s.y, 0, s.quantos, 0, 0
from spot s
join config."MonsterDefinition" d on d."Number" = s.monstro
join config."GameMapDefinition" m on m."Number" = s.mapa;

-- Respawn de 1 segundo. O tempo é do monstro, não do spot: ele também volta mais rápido fora do spot e na Devil Square.
update config."MonsterDefinition" set "RespawnDelay" = '1 second'
  where "Number" in (select monstro from spot) and "RespawnDelay" > '1 second';

-- Dois dos três pontos de entrada da Arena, (107, 114) e (107, 115), ficam em terreno bloqueado, a 5 casas do chão livre: quem
-- renascia ali não conseguia andar. Fica só o do teleporte, em (101, 115).
update config."ExitGate" g set "IsSpawnGate" = false from config."GameMapDefinition" m
  where m."Id" = g."MapId" and m."Number" = 6 and g."X1" = 107 and g."Y1" in (114, 115) and g."IsSpawnGate";

insert into preparo.aplicado (lote) values ('spots-2');
\endif
