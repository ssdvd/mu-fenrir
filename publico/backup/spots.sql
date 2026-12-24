-- Spots: grupos de monstros que nascem todos no mesmo ponto, nas saídas das cidades, na Arena e nos mapas de caça.
-- Roda junto com o preparo.sql, na mesma transação. Os monstros de fábrica, espalhados pelos mapas, continuam.
-- Entra uma vez só, marcado em preparo.aplicado: o que for mudado ou apagado depois no painel fica.
-- Para trocar a lista mais tarde, mude o nome do lote ("spots-3"): todos os spots daqui saem e a lista nova entra.
-- Os lugares seguem os spots de outros servidores Season 6 (a lista aberta na discussão 1586 do OpenMU e guias de jogadores), conferidos no
-- terreno do nosso. Chefe não entra em spot. "fora do guia" é o spot que o F1 não mostra, para o jogador descobrir: ao mudar, rode launcher/extrair-ajuda.py.
-- As portas dos cercados da Arena são abertas pelo plugin (publico/jogo/trava/Arena.cs). Vale na próxima subida do jogo.
create schema if not exists preparo;
create table if not exists preparo.aplicado (lote text primary key, quando timestamptz not null default now());

select not exists (select from preparo.aplicado where lote = 'spots-3') as falta_spots \gset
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
  (6, 41, 77, 116, 8), -- Death Cow, nível 57, fora do guia
  (6, 35, 79, 78, 8), -- Death Gorgon, nível 64
  (6, 52, 51, 109, 8), -- Silver Valkyrie, nível 68, fora do guia
  (6, 48, 59, 96, 8), -- Lizard King, nível 70
  (6, 60, 56, 83, 8), -- Bloody Wolf, nível 76, fora do guia
  (6, 351, 91, 52, 8), -- Splinter Wolf, nível 80
  (6, 61, 52, 48, 8), -- Beam Knight, nível 84, fora do guia
  (6, 353, 65, 37, 8), -- Satyros, nível 85
  (6, 73, 12, 109, 8), -- Drakan, nível 86, fora do guia
  (6, 354, 78, 26, 8), -- Blade Hunter, nível 88
  (6, 355, 51, 30, 8), -- Kentauros, nível 93, fora do guia
  (6, 304, 38, 74, 8), -- Witch Queen, nível 94
  (6, 356, 69, 13, 8), -- Gigantis, nível 98, fora do guia
  (6, 350, 95, 13, 8), -- Berserker, nível 100
  (6, 571, 38, 34, 8), -- Orcus, nível 105, fora do guia
  (6, 486, 26, 47, 8), -- Blood Assassin, nível 107
  (6, 489, 56, 3, 8), -- Burning Lava Giant, nível 111, fora do guia
  (6, 549, 19, 78, 8), -- Bloody Orc, nível 114
  (6, 359, 12, 65, 8), -- Twin Tale, nível 117, fora do guia
  (6, 360, 25, 24, 8), -- Dreadfear, nível 119
  (6, 553, 29, 8, 8), -- Berserker Warrior, nível 123, fora do guia
  (6, 559, 16, 3, 8), -- Shadow Master, nível 137
  (6, 565, 3, 8, 8), -- Dark Iron Knight, nível 148, fora do guia
  -- Lorencia, longe da cidade
  (0, 2, 188, 55, 10), -- Budge Dragon, nível 4, fora do guia
  (0, 2, 225, 115, 10), -- Budge Dragon, nível 4, fora do guia
  (0, 1, 140, 40, 10), -- Hound, nível 9, fora do guia
  (0, 4, 52, 128, 10), -- Elite Bull Fighter, nível 12, fora do guia
  (0, 7, 35, 46, 10), -- Giant, nível 17, fora do guia
  (0, 14, 115, 220, 10), -- Skeleton Warrior, nível 19, fora do guia
  -- Devias, longe da cidade
  (2, 24, 170, 6, 10), -- Worm, nível 20, fora do guia
  (2, 24, 180, 78, 10), -- Worm, nível 20, fora do guia
  (2, 24, 205, 140, 10), -- Worm, nível 20, fora do guia
  (2, 23, 160, 135, 10), -- Hommerd, nível 24, fora do guia
  (2, 21, 109, 126, 10), -- Assassin, nível 26, fora do guia
  (2, 21, 190, 110, 10), -- Assassin, nível 26, fora do guia
  (2, 20, 28, 103, 10), -- Elite Yeti, nível 36, fora do guia
  (2, 20, 44, 215, 10), -- Elite Yeti, nível 36, fora do guia
  (2, 20, 193, 231, 10), -- Elite Yeti, nível 36, fora do guia
  (2, 20, 207, 183, 10), -- Elite Yeti, nível 36, fora do guia
  -- Noria, longe da cidade
  (3, 26, 192, 181, 10), -- Goblin, nível 3, fora do guia
  (3, 33, 177, 22, 10), -- Elite Goblin, nível 8, fora do guia
  (3, 29, 94, 57, 10), -- Hunter, nível 13, fora do guia
  (3, 30, 36, 91, 10), -- Forest Monster, nível 15, fora do guia
  (3, 31, 75, 145, 10), -- Agon, nível 16, fora do guia
  (3, 32, 60, 209, 10), -- Stone Golem, nível 18, fora do guia
  -- Elvenland, longe da cidade
  (51, 419, 54, 95, 10), -- Polluted Butterfly, nível 13, fora do guia
  (51, 421, 142, 152, 10), -- Werewolf, nível 24, fora do guia
  (51, 423, 175, 175, 10), -- Totem Golem, nível 36, fora do guia
  (51, 423, 222, 142, 10), -- Totem Golem, nível 36, fora do guia
  (51, 424, 185, 90, 10), -- Grizzly, nível 43, fora do guia
  (51, 425, 195, 45, 10), -- Captain Grizzly, nível 48, fora do guia
  -- Dungeon
  (1, 14, 29, 246, 10), -- Skeleton Warrior, nível 19
  (1, 12, 86, 196, 10), -- Larva, nível 25, fora do guia
  (1, 17, 145, 195, 10), -- Cyclops, nível 28
  (1, 11, 44, 162, 10), -- Ghost, nível 32
  (1, 11, 119, 146, 10), -- Ghost, nível 32, fora do guia
  (1, 15, 206, 152, 10), -- Skeleton Archer, nível 34, fora do guia
  (1, 15, 247, 176, 10), -- Skeleton Archer, nível 34
  (1, 5, 124, 92, 10), -- Hell Hound, nível 38
  (1, 13, 168, 96, 10), -- Hell Spider, nível 40, fora do guia
  (1, 16, 86, 105, 10), -- Elite Skeleton, nível 42, fora do guia
  (1, 9, 28, 18, 10), -- Thunder Lich, nível 44, fora do guia
  (1, 9, 160, 10, 10), -- Thunder Lich, nível 44
  (1, 8, 68, 52, 10), -- Poison Bull, nível 46
  (1, 8, 116, 47, 10), -- Poison Bull, nível 46, fora do guia
  (1, 10, 30, 90, 10), -- Dark Knight, nível 48, fora do guia
  (1, 18, 7, 56, 10), -- Gorgon, nível 55
  -- Lost Tower
  (4, 36, 200, 95, 10), -- Shadow, nível 47, fora do guia
  (4, 36, 229, 127, 10), -- Shadow, nível 47, fora do guia
  (4, 36, 244, 8, 10), -- Shadow, nível 47
  (4, 39, 196, 54, 10), -- Poison Shadow, nível 50, fora do guia
  (4, 39, 209, 165, 10), -- Poison Shadow, nível 50
  (4, 39, 246, 212, 10), -- Poison Shadow, nível 50, fora do guia
  (4, 34, 163, 204, 10), -- Cursed Wizard, nível 54, fora do guia
  (4, 34, 209, 190, 10), -- Cursed Wizard, nível 54, fora do guia
  (4, 41, 85, 116, 10), -- Death Cow, nível 57, fora do guia
  (4, 41, 86, 245, 10), -- Death Cow, nível 57, fora do guia
  (4, 41, 97, 196, 10), -- Death Cow, nível 57, fora do guia
  (4, 41, 108, 168, 10), -- Death Cow, nível 57
  (4, 37, 53, 39, 10), -- Devil, nível 60
  (4, 37, 81, 59, 10), -- Devil, nível 60, fora do guia
  (4, 37, 97, 6, 10), -- Devil, nível 60
  (4, 37, 133, 109, 10), -- Devil, nível 60
  (4, 40, 14, 224, 10), -- Death Knight, nível 62
  (4, 40, 42, 87, 10), -- Death Knight, nível 62, fora do guia
  (4, 40, 47, 247, 10), -- Death Knight, nível 62, fora do guia
  (4, 35, 23, 138, 10), -- Death Gorgon, nível 64
  (4, 35, 43, 170, 10), -- Death Gorgon, nível 64, fora do guia
  -- Atlans
  (7, 45, 39, 63, 10), -- Bahamut, nível 43
  (7, 45, 49, 8, 10), -- Bahamut, nível 43, fora do guia
  (7, 46, 25, 105, 10), -- Vepar, nível 45
  (7, 46, 70, 55, 10), -- Vepar, nível 45, fora do guia
  (7, 46, 83, 15, 10), -- Vepar, nível 45
  (7, 47, 122, 32, 10), -- Valkyrie, nível 46, fora do guia
  (7, 47, 144, 60, 10), -- Valkyrie, nível 46, fora do guia
  (7, 47, 172, 55, 10), -- Valkyrie, nível 46
  (7, 51, 124, 90, 10), -- Great Bahamut, nível 66, fora do guia
  (7, 51, 159, 110, 10), -- Great Bahamut, nível 66
  (7, 51, 225, 117, 10), -- Great Bahamut, nível 66, fora do guia
  (7, 52, 122, 178, 10), -- Silver Valkyrie, nível 68
  (7, 52, 129, 130, 10), -- Silver Valkyrie, nível 68, fora do guia
  (7, 48, 20, 218, 10), -- Lizard King, nível 70
  (7, 48, 175, 169, 10), -- Lizard King, nível 70, fora do guia
  (7, 48, 221, 158, 10), -- Lizard King, nível 70
  -- Tarkan
  (8, 62, 132, 15, 10), -- Mutant, nível 72
  (8, 62, 134, 57, 10), -- Mutant, nível 72, fora do guia
  (8, 62, 205, 100, 10), -- Mutant, nível 72, fora do guia
  (8, 60, 104, 87, 10), -- Bloody Wolf, nível 76
  (8, 60, 126, 129, 10), -- Bloody Wolf, nível 76, fora do guia
  (8, 60, 175, 115, 10), -- Bloody Wolf, nível 76
  (8, 57, 25, 83, 10), -- Iron Wheel, nível 80
  (8, 57, 55, 75, 10), -- Iron Wheel, nível 80, fora do guia
  (8, 57, 70, 85, 10), -- Iron Wheel, nível 80, fora do guia
  (8, 57, 90, 50, 10), -- Iron Wheel, nível 80, fora do guia
  (8, 58, 24, 120, 10), -- Tantallos, nível 83, fora do guia
  (8, 58, 35, 175, 10), -- Tantallos, nível 83
  (8, 58, 42, 244, 10), -- Tantallos, nível 83
  (8, 58, 120, 175, 10), -- Tantallos, nível 83, fora do guia
  (8, 61, 6, 228, 10), -- Beam Knight, nível 84, fora do guia
  (8, 61, 73, 125, 10), -- Beam Knight, nível 84, fora do guia
  (8, 61, 83, 216, 10), -- Beam Knight, nível 84
  (8, 61, 177, 207, 10), -- Beam Knight, nível 84
  -- Icarus
  (10, 69, 25, 30, 10), -- Alquamos, nível 75
  (10, 69, 45, 35, 10), -- Alquamos, nível 75, fora do guia
  (10, 71, 65, 35, 10), -- Mega Crust, nível 78
  (10, 70, 65, 75, 10), -- Queen Rainer, nível 82, fora do guia
  (10, 70, 85, 75, 10), -- Queen Rainer, nível 82, fora do guia
  (10, 70, 90, 48, 10), -- Queen Rainer, nível 82
  (10, 73, 40, 75, 10), -- Drakan, nível 86
  (10, 74, 35, 105, 10), -- Alpha Crust, nível 92
  (10, 72, 40, 130, 10), -- Phantom Knight, nível 96
  (10, 72, 45, 150, 10), -- Phantom Knight, nível 96, fora do guia
  (10, 75, 43, 187, 10), -- Great Drakan, nível 100
  (10, 75, 48, 228, 10), -- Great Drakan, nível 100, fora do guia
  -- Aida
  (33, 308, 141, 19, 10), -- Death Tree, nível 72
  (33, 308, 183, 26, 10), -- Death Tree, nível 72, fora do guia
  (33, 307, 97, 12, 10), -- Forest Orc, nível 74, fora do guia
  (33, 307, 229, 41, 10), -- Forest Orc, nível 74
  (33, 306, 115, 155, 10), -- Death Rider, nível 78, fora do guia
  (33, 306, 172, 127, 10), -- Death Rider, nível 78
  (33, 305, 120, 70, 10), -- Blue Golem, nível 84, fora do guia
  (33, 305, 231, 117, 10), -- Blue Golem, nível 84
  (33, 304, 210, 167, 10), -- Witch Queen, nível 94, fora do guia
  (33, 549, 126, 230, 10), -- Bloody Orc, nível 114
  (33, 549, 199, 215, 10), -- Bloody Orc, nível 114, fora do guia
  (33, 550, 20, 181, 10), -- Bloody Death Rider, nível 115
  (33, 550, 155, 234, 10), -- Bloody Death Rider, nível 115, fora do guia
  (33, 551, 51, 121, 10), -- Bloody Golem, nível 117
  (33, 551, 66, 226, 10), -- Bloody Golem, nível 117, fora do guia
  (33, 552, 27, 48, 10), -- Bloody Witch Queen, nível 120
  -- Crywolf Fortress
  (34, 311, 27, 122, 10), -- Lance Scout, nível 97
  (34, 312, 79, 115, 10), -- Bow Scout, nível 97, fora do guia
  (34, 310, 94, 54, 10), -- Hammer Scout, nível 97, fora do guia
  (34, 311, 146, 68, 10), -- Lance Scout, nível 97, fora do guia
  (34, 310, 201, 40, 10), -- Hammer Scout, nível 97
  (34, 312, 217, 94, 10), -- Bow Scout, nível 97
  (34, 313, 119, 108, 10), -- Werewolf, nível 118
  (34, 314, 171, 148, 10), -- Scout(Hero), nível 123
  (34, 315, 59, 211, 10), -- Werewolf(Hero), nível 127
  (34, 316, 100, 217, 10), -- Balram, nível 132
  (34, 317, 25, 164, 10), -- Soram, nível 134, fora do guia
  (34, 317, 96, 164, 10), -- Soram, nível 134
  -- Kanturu I
  (37, 351, 49, 226, 10), -- Splinter Wolf, nível 80
  (37, 351, 119, 228, 10), -- Splinter Wolf, nível 80, fora do guia
  (37, 352, 200, 150, 10), -- Iron Rider, nível 82
  (37, 353, 190, 89, 10), -- Satyros, nível 85
  (37, 354, 137, 38, 10), -- Blade Hunter, nível 88
  (37, 354, 194, 37, 10), -- Blade Hunter, nível 88, fora do guia
  (37, 355, 93, 33, 10), -- Kentauros, nível 93
  (37, 356, 60, 30, 10), -- Gigantis, nível 98, fora do guia
  (37, 350, 38, 51, 10), -- Berserker, nível 100
  (37, 350, 130, 80, 10), -- Berserker, nível 100, fora do guia
  (37, 357, 43, 91, 10), -- Genocider, nível 105, fora do guia
  (37, 553, 60, 156, 10), -- Berserker Warrior, nível 123, fora do guia
  (37, 554, 61, 131, 10), -- Kentauros Warrior, nível 126
  (37, 554, 101, 111, 10), -- Kentauros Warrior, nível 126, fora do guia
  (37, 555, 135, 130, 10), -- Gigantis Warrior, nível 128
  (37, 556, 161, 114, 10), -- Genocider Warrior, nível 129, fora do guia
  -- Kanturu III
  (38, 359, 113, 96, 10), -- Twin Tale, nível 117
  (38, 359, 114, 133, 10), -- Twin Tale, nível 117, fora do guia
  (38, 359, 187, 145, 10), -- Twin Tale, nível 117
  (38, 359, 195, 115, 10), -- Twin Tale, nível 117
  (38, 358, 108, 148, 10), -- Persona, nível 118
  (38, 358, 131, 95, 10), -- Persona, nível 118, fora do guia
  (38, 358, 138, 67, 10), -- Persona, nível 118
  (38, 358, 150, 100, 10), -- Persona, nível 118, fora do guia
  (38, 358, 170, 110, 10), -- Persona, nível 118
  (38, 360, 133, 149, 10), -- Dreadfear, nível 119
  (38, 360, 159, 150, 10), -- Dreadfear, nível 119
  (38, 360, 162, 129, 10), -- Dreadfear, nível 119, fora do guia
  -- Swamp Of Calmness
  (56, 441, 185, 204, 10), -- Sapi-Unus, nível 95
  (56, 442, 207, 234, 10), -- Sapi-Duo, nível 96, fora do guia
  (56, 442, 228, 205, 10), -- Sapi-Duo, nível 96, fora do guia
  (56, 447, 236, 238, 10), -- Thunder Napin, nível 97
  (56, 444, 215, 40, 10), -- Shadow Pawn, nível 98
  (56, 444, 227, 72, 10), -- Shadow Pawn, nível 98, fora do guia
  (56, 445, 12, 11, 10), -- Shadow Knight, nível 100
  (56, 445, 35, 45, 10), -- Shadow Knight, nível 100, fora do guia
  (56, 443, 27, 203, 10), -- Sapi-Tres, nível 102
  (56, 446, 25, 25, 10), -- Shadow Look, nível 104, fora do guia
  (56, 448, 57, 237, 10), -- Ghost Napin, nível 106, fora do guia
  (56, 449, 70, 210, 10), -- Blaze Napin, nível 107
  (56, 557, 12, 87, 10), -- Sapi Queen, nível 131, fora do guia
  (56, 558, 11, 118, 10), -- Ice Napin, nível 135
  (56, 558, 110, 185, 10), -- Ice Napin, nível 135, fora do guia
  (56, 559, 176, 129, 10), -- Shadow Master, nível 137
  -- LaCleon
  (57, 454, 192, 133, 10), -- Ice Walker, nível 102, fora do guia
  (57, 454, 204, 104, 10), -- Ice Walker, nível 102
  (57, 454, 205, 203, 10), -- Ice Walker, nível 102, fora do guia
  (57, 455, 33, 95, 10), -- Giant Mammoth, nível 112
  (57, 455, 211, 166, 10), -- Giant Mammoth, nível 112, fora do guia
  (57, 456, 157, 217, 10), -- Ice Giant, nível 122
  (57, 456, 170, 180, 10), -- Ice Giant, nível 122, fora do guia
  (57, 457, 143, 43, 10), -- Coolutin, nível 132
  (57, 457, 179, 64, 10), -- Coolutin, nível 132, fora do guia
  (57, 458, 101, 217, 10), -- Iron Knight, nível 142, fora do guia
  (57, 458, 134, 86, 10), -- Iron Knight, nível 142
  (57, 563, 29, 195, 10), -- Dark Giant, nível 143
  (57, 563, 59, 80, 10), -- Dark Giant, nível 143, fora do guia
  (57, 564, 142, 126, 10), -- Dark Coolutin, nível 145
  (57, 565, 31, 51, 10), -- Dark Iron Knight, nível 148, fora do guia
  (57, 565, 60, 150, 10), -- Dark Iron Knight, nível 148
  -- Vulcanus
  (63, 480, 49, 44, 10), -- Zombie Fighter, nível 90
  (63, 480, 83, 48, 10), -- Zombie Fighter, nível 90, fora do guia
  (63, 480, 135, 111, 10), -- Zombie Fighter, nível 90, fora do guia
  (63, 482, 27, 139, 10), -- Resurrected Gladiator, nível 93
  (63, 482, 31, 86, 10), -- Resurrected Gladiator, nível 93, fora do guia
  (63, 482, 95, 75, 10), -- Resurrected Gladiator, nível 93, fora do guia
  (63, 484, 32, 205, 10), -- Ash Slaughterer, nível 100
  (63, 484, 93, 212, 10), -- Ash Slaughterer, nível 100, fora do guia
  (63, 484, 154, 196, 10), -- Ash Slaughterer, nível 100
  (63, 486, 169, 144, 10), -- Blood Assassin, nível 107
  (63, 486, 174, 228, 10), -- Blood Assassin, nível 107, fora do guia
  (63, 486, 192, 173, 10), -- Blood Assassin, nível 107, fora do guia
  (63, 487, 215, 140, 10), -- Cruel Blood Assassin, nível 109, fora do guia
  (63, 487, 225, 175, 10), -- Cruel Blood Assassin, nível 109
  (63, 489, 176, 54, 10), -- Burning Lava Giant, nível 111
  (63, 490, 215, 45, 10), -- Ruthless Lava Giant, nível 113
  -- Karutan 1
  (80, 569, 86, 64, 10), -- Venomous Chain Scorpion, nível 99, fora do guia
  (80, 569, 105, 126, 10), -- Venomous Chain Scorpion, nível 99, fora do guia
  (80, 569, 129, 59, 10), -- Venomous Chain Scorpion, nível 99
  (80, 569, 183, 43, 10), -- Venomous Chain Scorpion, nível 99
  (80, 570, 66, 117, 10), -- Bone Scorpion, nível 103
  (80, 570, 177, 93, 10), -- Bone Scorpion, nível 103, fora do guia
  (80, 570, 189, 131, 10), -- Bone Scorpion, nível 103
  (80, 571, 159, 154, 10), -- Orcus, nível 105, fora do guia
  (80, 571, 181, 189, 10), -- Orcus, nível 105, fora do guia
  (80, 571, 210, 188, 10), -- Orcus, nível 105
  (80, 573, 39, 186, 10), -- Crypta, nível 111
  (80, 573, 42, 56, 10), -- Crypta, nível 111
  (80, 574, 38, 143, 10), -- Crypos, nível 114
  (80, 574, 44, 90, 10), -- Crypos, nível 114, fora do guia
  -- Karutan 2
  (81, 571, 67, 180, 10), -- Orcus, nível 105
  (81, 571, 135, 160, 10), -- Orcus, nível 105, fora do guia
  (81, 571, 197, 157, 10), -- Orcus, nível 105
  (81, 572, 61, 145, 10), -- Gollock, nível 108
  (81, 572, 112, 125, 10), -- Gollock, nível 108, fora do guia
  (81, 572, 134, 141, 10), -- Gollock, nível 108
  (81, 575, 58, 59, 10), -- Condra, nível 117, fora do guia
  (81, 575, 114, 68, 10), -- Condra, nível 117, fora do guia
  (81, 575, 150, 80, 10), -- Condra, nível 117
  (81, 575, 160, 28, 10), -- Condra, nível 117
  (81, 576, 65, 90, 10), -- Narcondra, nível 120
  (81, 576, 95, 100, 10), -- Narcondra, nível 120, fora do guia
  (81, 576, 156, 111, 10), -- Narcondra, nível 120
  (81, 576, 203, 127, 10) -- Narcondra, nível 120, fora do guia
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

-- Respawn de 6 segundos. O tempo é do monstro, não do spot: vale também fora do spot e na Devil Square.
-- Nunca ponha 1 segundo ou menos: o item só cai 1 segundo depois da morte, no lugar em que o monstro está. Se ele já renasceu, o item cai no spot.
update config."MonsterDefinition" set "RespawnDelay" = '6 seconds'
  where "Number" in (select monstro from spot) or "RespawnDelay" = '1 second'; -- 1 segundo era o tempo do lote anterior

-- Dois dos três pontos de entrada da Arena, (107, 114) e (107, 115), ficam em terreno bloqueado, a 5 casas do chão livre: quem
-- renascia ali não conseguia andar. Fica só o do teleporte, em (101, 115).
update config."ExitGate" g set "IsSpawnGate" = false from config."GameMapDefinition" m
  where m."Id" = g."MapId" and m."Number" = 6 and g."X1" = 107 and g."Y1" in (114, 115) and g."IsSpawnGate";

insert into preparo.aplicado (lote) values ('spots-3');
\endif
