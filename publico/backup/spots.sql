-- Spots: grupos de monstros que nascem todos no mesmo ponto, nas saídas das cidades, na Arena e nos mapas de caça.
-- Roda junto com o preparo.sql, na mesma transação. Os monstros de fábrica, espalhados pelos mapas, continuam.
-- Entra uma vez só, marcado em preparo.aplicado: o que for mudado ou apagado depois no painel fica.
-- Para trocar a lista mais tarde, mude o nome do lote ("spots-4"): todos os spots daqui saem e a lista nova entra.
-- Os lugares seguem os spots de outros servidores Season 6 (a lista aberta na discussão 1586 do OpenMU e guias de jogadores), conferidos no
-- terreno do nosso. Chefe não entra em spot. "fora do guia" é o spot que o F1 não mostra, para o jogador descobrir: ao mudar, rode launcher/extrair-ajuda.py.
-- Cada ponto de chegada do menu de mover tem quatro spots ou mais por perto, e o nome dele é o do menu ("Devias 3"). Os monstros ficam mais fortes
-- aos poucos, conforme se afasta da chegada: spot vizinho, ou no caminho até ele, nunca é muito mais forte. testes/testar_guia.py confere os vizinhos.
-- No fim, a chance dos itens das missões da segunda classe, do herói e do combo, a retirada das peças do Illusion Temple e os bosses.
-- As portas dos cercados da Arena são abertas pelo plugin (publico/jogo/trava/Arena.cs). Vale na próxima subida do jogo.
create schema if not exists preparo;
create table if not exists preparo.aplicado (lote text primary key, quando timestamptz not null default now());

select not exists (select from preparo.aplicado where lote = 'spots-4') as falta_spots \gset
\if :falta_spots

-- mapa, monstro, x, y, quantos nascem no ponto.
create temp table spot (n serial, mapa int, monstro int, x int, y int, quantos int) on commit drop;
insert into spot (mapa, monstro, x, y, quantos) values
  -- Lorencia
  (0, 3, 124, 78, 10), -- Spider, nível 2
  (0, 2, 134, 78, 10), -- Budge Dragon, nível 4
  (0, 2, 182, 118, 10), -- Budge Dragon, nível 4
  (0, 2, 188, 55, 10), -- Budge Dragon, nível 4, fora do guia
  (0, 2, 225, 115, 10), -- Budge Dragon, nível 4, fora do guia
  (0, 0, 144, 76, 10), -- Bull Fighter, nível 6
  (0, 0, 183, 128, 10), -- Bull Fighter, nível 6
  (0, 1, 174, 138, 10), -- Hound, nível 9
  (0, 1, 125, 175, 10), -- Hound, nível 9
  (0, 1, 140, 40, 10), -- Hound, nível 9, fora do guia
  (0, 4, 135, 177, 10), -- Elite Bull Fighter, nível 12
  (0, 4, 52, 128, 10), -- Elite Bull Fighter, nível 12, fora do guia
  (0, 6, 85, 118, 10), -- Lich, nível 14
  (0, 6, 145, 168, 10), -- Lich, nível 14
  (0, 7, 85, 128, 10), -- Giant, nível 17
  (0, 7, 35, 46, 10), -- Giant, nível 17, fora do guia
  (0, 14, 86, 138, 10), -- Skeleton Warrior, nível 19
  (0, 14, 115, 220, 10), -- Skeleton Warrior, nível 19, fora do guia
  -- Devias 1, perto da chegada
  (2, 24, 213, 86, 10), -- Worm, nível 20
  (2, 22, 223, 87, 10), -- Ice Monster, nível 22
  (2, 23, 159, 32, 10), -- Hommerd, nível 24
  (2, 23, 233, 85, 10), -- Hommerd, nível 24
  (2, 21, 170, 6, 10), -- Assassin, nível 26
  (2, 21, 180, 78, 10), -- Assassin, nível 26
  (2, 19, 159, 42, 10), -- Yeti, nível 30
  (2, 19, 157, 52, 10), -- Yeti, nível 30
  -- Devias 1, mais longe
  (2, 19, 190, 110, 10), -- Yeti, nível 30, fora do guia
  -- Devias 2, perto da chegada
  (2, 22, 36, 22, 10), -- Ice Monster, nível 22
  (2, 23, 37, 35, 10), -- Hommerd, nível 24
  (2, 21, 24, 40, 10), -- Assassin, nível 26
  (2, 21, 23, 12, 10), -- Assassin, nível 26
  -- Devias 3, perto da chegada
  (2, 23, 236, 217, 10), -- Hommerd, nível 24
  (2, 23, 215, 214, 10), -- Hommerd, nível 24
  (2, 21, 212, 227, 10), -- Assassin, nível 26
  (2, 21, 234, 199, 10), -- Assassin, nível 26
  -- Devias 3, mais longe
  (2, 19, 207, 183, 10), -- Yeti, nível 30, fora do guia
  (2, 19, 193, 231, 10), -- Yeti, nível 30, fora do guia
  (2, 20, 205, 140, 10), -- Elite Yeti, nível 36, fora do guia
  -- Devias 4, perto da chegada
  (2, 21, 66, 164, 10), -- Assassin, nível 26
  (2, 21, 80, 164, 10), -- Assassin, nível 26
  (2, 21, 83, 177, 10), -- Assassin, nível 26
  (2, 19, 61, 192, 10), -- Yeti, nível 30
  -- Devias 4, mais longe
  (2, 19, 44, 215, 10), -- Yeti, nível 30, fora do guia
  (2, 19, 109, 126, 10), -- Yeti, nível 30, fora do guia
  (2, 20, 28, 103, 10), -- Elite Yeti, nível 36, fora do guia
  (2, 20, 160, 135, 10), -- Elite Yeti, nível 36, fora do guia
  -- Noria
  (3, 26, 198, 140, 10), -- Goblin, nível 3
  (3, 26, 192, 181, 10), -- Goblin, nível 3, fora do guia
  (3, 27, 208, 142, 10), -- Chain Scorpion, nível 5
  (3, 33, 147, 106, 10), -- Elite Goblin, nível 8
  (3, 33, 145, 126, 10), -- Elite Goblin, nível 8
  (3, 33, 216, 124, 10), -- Elite Goblin, nível 8
  (3, 33, 177, 22, 10), -- Elite Goblin, nível 8, fora do guia
  (3, 28, 147, 116, 10), -- Beetle Monster, nível 10
  (3, 29, 155, 79, 10), -- Hunter, nível 13
  (3, 29, 156, 69, 10), -- Hunter, nível 13
  (3, 29, 94, 57, 10), -- Hunter, nível 13, fora do guia
  (3, 30, 36, 91, 10), -- Forest Monster, nível 15, fora do guia
  (3, 31, 166, 69, 10), -- Agon, nível 16
  (3, 31, 75, 145, 10), -- Agon, nível 16, fora do guia
  (3, 32, 60, 209, 10), -- Stone Golem, nível 18, fora do guia
  -- Elvenland 1, perto da chegada
  (51, 418, 37, 155, 10), -- Strange Rabbit, nível 4
  (51, 418, 47, 155, 10), -- Strange Rabbit, nível 4
  (51, 418, 57, 153, 10), -- Strange Rabbit, nível 4
  (51, 419, 108, 208, 10), -- Polluted Butterfly, nível 13
  (51, 419, 108, 226, 10), -- Polluted Butterfly, nível 13
  (51, 420, 98, 206, 10), -- Hideous Rabbit, nível 19
  -- Elvenland 2, perto da chegada
  (51, 420, 85, 48, 10), -- Hideous Rabbit, nível 19
  (51, 420, 85, 61, 10), -- Hideous Rabbit, nível 19
  (51, 421, 102, 41, 10), -- Werewolf, nível 24
  (51, 421, 104, 69, 10), -- Werewolf, nível 24
  -- Elvenland 2, mais longe
  (51, 422, 54, 95, 10), -- Cursed Lich, nível 30, fora do guia
  -- Elvenland 3, perto da chegada
  (51, 421, 184, 162, 10), -- Werewolf, nível 24
  (51, 421, 184, 134, 10), -- Werewolf, nível 24
  (51, 422, 213, 144, 10), -- Cursed Lich, nível 30
  (51, 422, 175, 175, 10), -- Cursed Lich, nível 30
  -- Elvenland 3, mais longe
  (51, 423, 142, 152, 10), -- Totem Golem, nível 36, fora do guia
  (51, 424, 185, 90, 10), -- Grizzly, nível 43, fora do guia
  (51, 425, 195, 45, 10), -- Captain Grizzly, nível 48, fora do guia
  -- Arena, dentro dos cercados, do mais perto da chegada para o mais longe
  (6, 35, 66, 67, 15), -- Death Gorgon, nível 64
  (6, 35, 66, 83, 15), -- Death Gorgon, nível 64
  (6, 48, 47, 75, 15), -- Lizard King, nível 70
  (6, 62, 47, 94, 15), -- Mutant, nível 72
  (6, 61, 47, 57, 15), -- Beam Knight, nível 84
  (6, 353, 47, 39, 15), -- Satyros, nível 85
  (6, 480, 30, 75, 15), -- Zombie Fighter, nível 90
  (6, 72, 30, 57, 15), -- Phantom Knight, nível 96
  (6, 350, 30, 39, 15), -- Berserker, nível 100
  (6, 357, 30, 92, 15), -- Genocider, nível 105
  (6, 359, 11, 75, 15), -- Twin Tale, nível 117
  (6, 359, 11, 92, 15), -- Twin Tale, nível 117
  (6, 553, 11, 57, 15), -- Berserker Warrior, nível 123
  (6, 555, 11, 39, 15), -- Gigantis Warrior, nível 128
  -- Arena, fora dos cercados, do mais perto da chegada para o mais longe
  (6, 36, 90, 104, 8), -- Shadow, nível 47
  (6, 39, 77, 116, 8), -- Poison Shadow, nível 50, fora do guia
  (6, 41, 79, 78, 8), -- Death Cow, nível 57
  (6, 37, 51, 109, 8), -- Devil, nível 60, fora do guia
  (6, 35, 59, 96, 8), -- Death Gorgon, nível 64
  (6, 51, 56, 83, 8), -- Great Bahamut, nível 66, fora do guia
  (6, 52, 91, 52, 8), -- Silver Valkyrie, nível 68
  (6, 57, 52, 48, 8), -- Iron Wheel, nível 80, fora do guia
  (6, 351, 65, 37, 8), -- Splinter Wolf, nível 80
  (6, 57, 38, 74, 8), -- Iron Wheel, nível 80
  (6, 70, 12, 109, 8), -- Queen Rainer, nível 82, fora do guia
  (6, 58, 78, 26, 8), -- Tantallos, nível 83
  (6, 73, 51, 30, 8), -- Drakan, nível 86, fora do guia
  (6, 480, 69, 13, 8), -- Zombie Fighter, nível 90, fora do guia
  (6, 480, 38, 34, 8), -- Zombie Fighter, nível 90, fora do guia
  (6, 355, 95, 13, 8), -- Kentauros, nível 93
  (6, 291, 26, 47, 8), -- Fire Golem, nível 102
  (6, 291, 56, 3, 8), -- Fire Golem, nível 102, fora do guia
  (6, 291, 19, 78, 8), -- Fire Golem, nível 102
  (6, 291, 25, 24, 8), -- Fire Golem, nível 102
  (6, 489, 12, 65, 8), -- Burning Lava Giant, nível 111, fora do guia
  (6, 359, 29, 8, 8), -- Twin Tale, nível 117, fora do guia
  (6, 457, 16, 3, 8), -- Coolutin, nível 132
  (6, 565, 3, 8, 8), -- Dark Iron Knight, nível 148, fora do guia
  -- Dungeon 1, perto da chegada
  (1, 14, 109, 233, 10), -- Skeleton Warrior, nível 19
  (1, 14, 105, 220, 10), -- Skeleton Warrior, nível 19
  (1, 14, 88, 223, 10), -- Skeleton Warrior, nível 19
  (1, 12, 85, 208, 10), -- Larva, nível 25
  -- Dungeon 1, mais longe
  (1, 12, 86, 196, 10), -- Larva, nível 25, fora do guia
  (1, 17, 29, 246, 10), -- Cyclops, nível 28, fora do guia
  (1, 17, 44, 162, 10), -- Cyclops, nível 28, fora do guia
  (1, 11, 119, 146, 10), -- Ghost, nível 32, fora do guia
  (1, 11, 145, 195, 10), -- Ghost, nível 32, fora do guia
  (1, 15, 206, 152, 10), -- Skeleton Archer, nível 34, fora do guia
  (1, 15, 247, 176, 10), -- Skeleton Archer, nível 34, fora do guia
  -- Dungeon 2, perto da chegada
  (1, 15, 217, 116, 10), -- Skeleton Archer, nível 34
  (1, 15, 230, 112, 10), -- Skeleton Archer, nível 34
  (1, 15, 204, 127, 10), -- Skeleton Archer, nível 34
  (1, 5, 188, 127, 10), -- Hell Hound, nível 38
  -- Dungeon 2, mais longe
  (1, 5, 86, 105, 10), -- Hell Hound, nível 38, fora do guia
  (1, 13, 68, 52, 10), -- Hell Spider, nível 40, fora do guia
  (1, 13, 124, 92, 10), -- Hell Spider, nível 40, fora do guia
  (1, 16, 168, 96, 10), -- Elite Skeleton, nível 42, fora do guia
  (1, 16, 160, 10, 10), -- Elite Skeleton, nível 42, fora do guia
  (1, 9, 116, 47, 10), -- Thunder Lich, nível 44, fora do guia
  (1, 9, 28, 18, 10), -- Thunder Lich, nível 44, fora do guia
  -- Dungeon 3, perto da chegada
  (1, 9, 10, 69, 10), -- Thunder Lich, nível 44
  (1, 8, 5, 97, 10), -- Poison Bull, nível 46
  (1, 10, 7, 56, 10), -- Dark Knight, nível 48
  (1, 18, 30, 90, 10), -- Gorgon, nível 55
  -- Lost Tower 1, perto da chegada
  (4, 36, 201, 87, 10), -- Shadow, nível 47
  (4, 36, 188, 111, 10), -- Shadow, nível 47
  (4, 36, 209, 125, 10), -- Shadow, nível 47
  (4, 39, 236, 125, 10), -- Poison Shadow, nível 50
  -- Lost Tower 1, mais longe
  (4, 36, 208, 43, 10), -- Shadow, nível 47, fora do guia
  (4, 39, 246, 73, 10), -- Poison Shadow, nível 50, fora do guia
  (4, 39, 163, 8, 10), -- Poison Shadow, nível 50, fora do guia
  (4, 39, 242, 6, 10), -- Poison Shadow, nível 50, fora do guia
  -- Lost Tower 2, perto da chegada
  (4, 39, 226, 243, 10), -- Poison Shadow, nível 50
  (4, 39, 198, 248, 10), -- Poison Shadow, nível 50
  (4, 39, 199, 230, 10), -- Poison Shadow, nível 50
  (4, 39, 185, 207, 10), -- Poison Shadow, nível 50
  -- Lost Tower 2, mais longe
  (4, 34, 245, 202, 10), -- Cursed Wizard, nível 54, fora do guia
  (4, 34, 247, 168, 10), -- Cursed Wizard, nível 54, fora do guia
  (4, 34, 207, 167, 10), -- Cursed Wizard, nível 54, fora do guia
  -- Lost Tower 3, perto da chegada
  (4, 34, 81, 181, 10), -- Cursed Wizard, nível 54
  (4, 34, 81, 207, 10), -- Cursed Wizard, nível 54
  (4, 34, 86, 234, 10), -- Cursed Wizard, nível 54
  (4, 41, 111, 237, 10), -- Death Cow, nível 57
  -- Lost Tower 3, mais longe
  (4, 41, 131, 203, 10), -- Death Cow, nível 57, fora do guia
  (4, 41, 134, 168, 10), -- Death Cow, nível 57, fora do guia
  -- Lost Tower 4, perto da chegada
  (4, 41, 94, 100, 10), -- Death Cow, nível 57
  (4, 41, 108, 107, 10), -- Death Cow, nível 57
  (4, 41, 119, 120, 10), -- Death Cow, nível 57
  (4, 37, 123, 132, 10), -- Devil, nível 60
  -- Lost Tower 4, mais longe
  (4, 37, 134, 88, 10), -- Devil, nível 60, fora do guia
  (4, 37, 83, 139, 10), -- Devil, nível 60, fora do guia
  -- Lost Tower 5, perto da chegada
  (4, 37, 123, 38, 10), -- Devil, nível 60
  (4, 37, 127, 25, 10), -- Devil, nível 60
  (4, 37, 113, 26, 10), -- Devil, nível 60
  (4, 40, 125, 9, 10), -- Death Knight, nível 62
  -- Lost Tower 5, mais longe
  (4, 40, 83, 59, 10), -- Death Knight, nível 62, fora do guia
  (4, 40, 81, 17, 10), -- Death Knight, nível 62, fora do guia
  -- Lost Tower 6, perto da chegada
  (4, 40, 39, 41, 10), -- Death Knight, nível 62
  (4, 40, 28, 28, 10), -- Death Knight, nível 62
  (4, 40, 24, 16, 10), -- Death Knight, nível 62
  (4, 35, 12, 14, 10), -- Death Gorgon, nível 64
  -- Lost Tower 6, mais longe
  (4, 35, 11, 56, 10), -- Death Gorgon, nível 64, fora do guia
  (4, 35, 56, 13, 10), -- Death Gorgon, nível 64, fora do guia
  -- Lost Tower 7, perto da chegada
  (4, 40, 23, 86, 10), -- Death Knight, nível 62
  (4, 40, 50, 89, 10), -- Death Knight, nível 62
  (4, 40, 39, 108, 10), -- Death Knight, nível 62
  (4, 40, 39, 122, 10), -- Death Knight, nível 62
  -- Lost Tower 7, mais longe
  (4, 40, 56, 173, 10), -- Death Knight, nível 62, fora do guia
  (4, 35, 8, 185, 10), -- Death Gorgon, nível 64, fora do guia
  (4, 35, 50, 211, 10), -- Death Gorgon, nível 64, fora do guia
  (4, 35, 3, 227, 10), -- Death Gorgon, nível 64, fora do guia
  (4, 35, 45, 249, 10), -- Death Gorgon, nível 64, fora do guia
  -- Atlans 1, perto da chegada
  (7, 45, 24, 30, 10), -- Bahamut, nível 43
  (7, 45, 38, 22, 10), -- Bahamut, nível 43
  (7, 45, 18, 43, 10), -- Bahamut, nível 43
  (7, 46, 49, 8, 10), -- Vepar, nível 45
  -- Atlans 1, mais longe
  (7, 46, 39, 63, 10), -- Vepar, nível 45, fora do guia
  (7, 46, 70, 55, 10), -- Vepar, nível 45, fora do guia
  (7, 47, 83, 15, 10), -- Valkyrie, nível 46, fora do guia
  (7, 47, 25, 105, 10), -- Valkyrie, nível 46, fora do guia
  -- Atlans 2, perto da chegada
  (7, 51, 216, 64, 10), -- Great Bahamut, nível 66
  (7, 51, 232, 64, 10), -- Great Bahamut, nível 66
  (7, 51, 239, 39, 10), -- Great Bahamut, nível 66
  (7, 51, 204, 51, 10), -- Great Bahamut, nível 66
  -- Atlans 2, mais longe
  (7, 52, 172, 55, 10), -- Silver Valkyrie, nível 68, fora do guia
  (7, 52, 225, 117, 10), -- Silver Valkyrie, nível 68, fora do guia
  (7, 52, 144, 60, 10), -- Silver Valkyrie, nível 68, fora do guia
  (7, 48, 159, 110, 10), -- Lizard King, nível 70, fora do guia
  (7, 48, 221, 158, 10), -- Lizard King, nível 70, fora do guia
  (7, 48, 122, 32, 10), -- Lizard King, nível 70, fora do guia
  -- Atlans 3, perto da chegada
  (7, 51, 62, 143, 10), -- Great Bahamut, nível 66
  (7, 51, 66, 171, 10), -- Great Bahamut, nível 66
  (7, 51, 48, 157, 10), -- Great Bahamut, nível 66
  (7, 52, 75, 143, 10), -- Silver Valkyrie, nível 68
  -- Atlans 3, mais longe
  (7, 52, 122, 178, 10), -- Silver Valkyrie, nível 68, fora do guia
  (7, 52, 129, 130, 10), -- Silver Valkyrie, nível 68, fora do guia
  (7, 48, 124, 90, 10), -- Lizard King, nível 70, fora do guia
  (7, 48, 175, 169, 10), -- Lizard King, nível 70, fora do guia
  (7, 48, 20, 218, 10), -- Lizard King, nível 70, fora do guia
  -- Tarkan 1, perto da chegada
  (8, 62, 204, 104, 10), -- Mutant, nível 72
  (8, 62, 145, 45, 10), -- Mutant, nível 72
  (8, 62, 155, 75, 10), -- Mutant, nível 72
  (8, 60, 190, 112, 10), -- Bloody Wolf, nível 76
  -- Tarkan 1, mais longe
  (8, 60, 134, 57, 10), -- Bloody Wolf, nível 76, fora do guia
  (8, 60, 175, 115, 10), -- Bloody Wolf, nível 76, fora do guia
  (8, 57, 132, 15, 10), -- Iron Wheel, nível 80, fora do guia
  (8, 57, 104, 87, 10), -- Iron Wheel, nível 80, fora do guia
  (8, 57, 90, 50, 10), -- Iron Wheel, nível 80, fora do guia
  -- Tarkan 2, perto da chegada
  (8, 57, 105, 163, 10), -- Iron Wheel, nível 80
  (8, 57, 90, 146, 10), -- Iron Wheel, nível 80
  (8, 57, 107, 149, 10), -- Iron Wheel, nível 80
  (8, 57, 120, 175, 10), -- Iron Wheel, nível 80
  -- Tarkan 2, mais longe
  (8, 57, 126, 129, 10), -- Iron Wheel, nível 80, fora do guia
  (8, 58, 73, 125, 10), -- Tantallos, nível 83, fora do guia
  (8, 58, 35, 175, 10), -- Tantallos, nível 83, fora do guia
  (8, 58, 83, 216, 10), -- Tantallos, nível 83, fora do guia
  (8, 58, 24, 120, 10), -- Tantallos, nível 83, fora do guia
  (8, 58, 70, 85, 10), -- Tantallos, nível 83, fora do guia
  (8, 61, 55, 75, 10), -- Beam Knight, nível 84, fora do guia
  (8, 61, 42, 244, 10), -- Beam Knight, nível 84, fora do guia
  (8, 61, 177, 207, 10), -- Beam Knight, nível 84, fora do guia
  (8, 61, 25, 83, 10), -- Beam Knight, nível 84, fora do guia
  (8, 61, 6, 228, 10), -- Beam Knight, nível 84, fora do guia
  -- Icarus
  (10, 69, 12, 27, 10), -- Alquamos, nível 75
  (10, 69, 25, 30, 10), -- Alquamos, nível 75
  (10, 71, 12, 40, 10), -- Mega Crust, nível 78
  (10, 71, 45, 35, 10), -- Mega Crust, nível 78
  (10, 70, 65, 35, 10), -- Queen Rainer, nível 82, fora do guia
  (10, 70, 90, 48, 10), -- Queen Rainer, nível 82, fora do guia
  (10, 73, 85, 75, 10), -- Drakan, nível 86, fora do guia
  (10, 73, 65, 75, 10), -- Drakan, nível 86, fora do guia
  (10, 74, 40, 75, 10), -- Alpha Crust, nível 92
  (10, 74, 35, 105, 10), -- Alpha Crust, nível 92, fora do guia
  (10, 72, 40, 130, 10), -- Phantom Knight, nível 96
  (10, 72, 45, 150, 10), -- Phantom Knight, nível 96, fora do guia
  (10, 75, 43, 187, 10), -- Great Drakan, nível 100
  (10, 75, 48, 228, 10), -- Great Drakan, nível 100, fora do guia
  -- Aida 1, perto da chegada
  (33, 308, 102, 11, 10), -- Death Tree, nível 72
  (33, 308, 107, 24, 10), -- Death Tree, nível 72
  (33, 307, 115, 11, 10), -- Forest Orc, nível 74
  (33, 306, 141, 19, 10), -- Death Rider, nível 78
  -- Aida 1, mais longe
  (33, 305, 183, 26, 10), -- Blue Golem, nível 84, fora do guia
  -- Aida 2, perto da chegada
  (33, 306, 172, 170, 10), -- Death Rider, nível 78
  (33, 306, 193, 196, 10), -- Death Rider, nível 78
  (33, 306, 166, 157, 10), -- Death Rider, nível 78
  (33, 305, 210, 167, 10), -- Blue Golem, nível 84
  -- Aida 2, mais longe
  (33, 305, 199, 215, 10), -- Blue Golem, nível 84, fora do guia
  (33, 304, 172, 127, 10), -- Witch Queen, nível 94, fora do guia
  (33, 304, 155, 234, 10), -- Witch Queen, nível 94, fora do guia
  (33, 549, 231, 117, 10), -- Bloody Orc, nível 114, fora do guia
  (33, 549, 126, 230, 10), -- Bloody Orc, nível 114, fora do guia
  (33, 549, 115, 155, 10), -- Bloody Orc, nível 114, fora do guia
  (33, 550, 66, 226, 10), -- Bloody Death Rider, nível 115, fora do guia
  (33, 550, 229, 41, 10), -- Bloody Death Rider, nível 115, fora do guia
  (33, 551, 20, 181, 10), -- Bloody Golem, nível 117, fora do guia
  (33, 551, 51, 121, 10), -- Bloody Golem, nível 117, fora do guia
  (33, 552, 120, 70, 10), -- Bloody Witch Queen, nível 120, fora do guia
  (33, 552, 27, 48, 10), -- Bloody Witch Queen, nível 120, fora do guia
  -- Crywolf Fortress
  (34, 310, 204, 53, 10), -- Hammer Scout, nível 97
  (34, 310, 201, 40, 10), -- Hammer Scout, nível 97
  (34, 311, 217, 63, 10), -- Lance Scout, nível 97
  (34, 311, 199, 66, 10), -- Lance Scout, nível 97
  (34, 312, 217, 94, 10), -- Bow Scout, nível 97, fora do guia
  (34, 312, 146, 68, 10), -- Bow Scout, nível 97, fora do guia
  (34, 313, 119, 108, 10), -- Werewolf, nível 118
  (34, 313, 171, 148, 10), -- Werewolf, nível 118, fora do guia
  (34, 314, 94, 54, 10), -- Scout(Hero), nível 123, fora do guia
  (34, 314, 79, 115, 10), -- Scout(Hero), nível 123, fora do guia
  (34, 315, 96, 164, 10), -- Werewolf(Hero), nível 127, fora do guia
  (34, 315, 100, 217, 10), -- Werewolf(Hero), nível 127
  (34, 316, 27, 122, 10), -- Balram, nível 132
  (34, 316, 25, 164, 10), -- Balram, nível 132, fora do guia
  (34, 317, 59, 211, 10), -- Soram, nível 134
  -- Kanturu Ruins 1, perto da chegada
  (37, 351, 44, 227, 10), -- Splinter Wolf, nível 80
  (37, 351, 57, 230, 10), -- Splinter Wolf, nível 80
  (37, 352, 70, 233, 10), -- Iron Rider, nível 82
  (37, 352, 83, 235, 10), -- Iron Rider, nível 82
  -- Kanturu Ruins 1, mais longe
  (37, 353, 119, 228, 10), -- Satyros, nível 85, fora do guia
  -- Kanturu Ruins 2, perto da chegada
  (37, 353, 219, 41, 10), -- Satyros, nível 85
  (37, 353, 191, 38, 10), -- Satyros, nível 85
  (37, 354, 223, 54, 10), -- Blade Hunter, nível 88
  (37, 354, 178, 39, 10), -- Blade Hunter, nível 88
  -- Kanturu Ruins 2, mais longe
  (37, 355, 137, 38, 10), -- Kentauros, nível 93, fora do guia
  (37, 356, 200, 150, 10), -- Gigantis, nível 98, fora do guia
  (37, 356, 93, 33, 10), -- Gigantis, nível 98, fora do guia
  (37, 350, 60, 30, 10), -- Berserker, nível 100, fora do guia
  (37, 350, 38, 51, 10), -- Berserker, nível 100, fora do guia
  (37, 357, 43, 91, 10), -- Genocider, nível 105, fora do guia
  -- Kanturu Ruins 3, perto da chegada
  (37, 553, 78, 165, 10), -- Berserker Warrior, nível 123
  (37, 553, 91, 161, 10), -- Berserker Warrior, nível 123
  (37, 553, 60, 156, 10), -- Berserker Warrior, nível 123
  (37, 554, 49, 140, 10), -- Kentauros Warrior, nível 126
  -- Kanturu Ruins 3, mais longe
  (37, 554, 61, 131, 10), -- Kentauros Warrior, nível 126, fora do guia
  (37, 555, 135, 130, 10), -- Gigantis Warrior, nível 128, fora do guia
  (37, 555, 101, 111, 10), -- Gigantis Warrior, nível 128, fora do guia
  (37, 555, 161, 114, 10), -- Gigantis Warrior, nível 128, fora do guia
  (37, 556, 130, 80, 10), -- Genocider Warrior, nível 129, fora do guia
  (37, 556, 190, 89, 10), -- Genocider Warrior, nível 129, fora do guia
  -- Kanturu Relics
  (38, 359, 97, 93, 10), -- Twin Tale, nível 117
  (38, 359, 113, 96, 10), -- Twin Tale, nível 117, fora do guia
  (38, 359, 97, 80, 10), -- Twin Tale, nível 117
  (38, 359, 110, 80, 10), -- Twin Tale, nível 117
  (38, 359, 131, 95, 10), -- Twin Tale, nível 117
  (38, 358, 138, 67, 10), -- Persona, nível 118
  (38, 358, 150, 100, 10), -- Persona, nível 118, fora do guia
  (38, 358, 170, 110, 10), -- Persona, nível 118
  (38, 358, 162, 129, 10), -- Persona, nível 118, fora do guia
  (38, 358, 159, 150, 10), -- Persona, nível 118, fora do guia
  (38, 360, 187, 145, 10), -- Dreadfear, nível 119
  (38, 360, 195, 115, 10), -- Dreadfear, nível 119
  (38, 360, 133, 149, 10), -- Dreadfear, nível 119, fora do guia
  (38, 360, 114, 133, 10), -- Dreadfear, nível 119, fora do guia
  (38, 360, 108, 148, 10), -- Dreadfear, nível 119, fora do guia
  -- Swamp Of Calmness 1, perto da chegada
  (56, 441, 205, 195, 10), -- Sapi-Unus, nível 95
  (56, 441, 199, 208, 10), -- Sapi-Unus, nível 95
  (56, 442, 228, 205, 10), -- Sapi-Duo, nível 96
  (56, 448, 171, 212, 10), -- Ghost Napin, nível 106
  -- Swamp Of Calmness 1, mais longe
  (56, 441, 185, 204, 10), -- Sapi-Unus, nível 95, fora do guia
  (56, 442, 207, 234, 10), -- Sapi-Duo, nível 96, fora do guia
  (56, 447, 236, 238, 10), -- Thunder Napin, nível 97, fora do guia
  (56, 559, 176, 129, 10), -- Shadow Master, nível 137, fora do guia
  -- Swamp Of Calmness 2, perto da chegada
  (56, 444, 218, 10, 10), -- Shadow Pawn, nível 98
  (56, 444, 217, 23, 10), -- Shadow Pawn, nível 98
  (56, 444, 231, 20, 10), -- Shadow Pawn, nível 98
  (56, 445, 215, 40, 10), -- Shadow Knight, nível 100
  -- Swamp Of Calmness 2, mais longe
  (56, 445, 227, 72, 10), -- Shadow Knight, nível 100, fora do guia
  -- Swamp Of Calmness 3, perto da chegada
  (56, 445, 51, 44, 10), -- Shadow Knight, nível 100
  (56, 445, 35, 45, 10), -- Shadow Knight, nível 100
  (56, 445, 42, 31, 10), -- Shadow Knight, nível 100
  (56, 443, 25, 25, 10), -- Sapi-Tres, nível 102
  -- Swamp Of Calmness 3, mais longe
  (56, 443, 12, 11, 10), -- Sapi-Tres, nível 102, fora do guia
  (56, 557, 12, 87, 10), -- Sapi Queen, nível 131, fora do guia
  (56, 558, 11, 118, 10), -- Ice Napin, nível 135, fora do guia
  -- Swamp Of Calmness 4, perto da chegada
  (56, 443, 70, 188, 10), -- Sapi-Tres, nível 102
  (56, 443, 57, 203, 10), -- Sapi-Tres, nível 102
  (56, 446, 70, 210, 10), -- Shadow Look, nível 104
  (56, 446, 44, 207, 10), -- Shadow Look, nível 104
  -- Swamp Of Calmness 4, mais longe
  (56, 448, 57, 237, 10), -- Ghost Napin, nível 106, fora do guia
  (56, 448, 27, 203, 10), -- Ghost Napin, nível 106, fora do guia
  (56, 558, 110, 185, 10), -- Ice Napin, nível 135, fora do guia
  -- LaCleon
  (57, 454, 196, 203, 10), -- Ice Walker, nível 102
  (57, 454, 179, 204, 10), -- Ice Walker, nível 102
  (57, 455, 168, 217, 10), -- Giant Mammoth, nível 112
  (57, 455, 170, 180, 10), -- Giant Mammoth, nível 112
  (57, 456, 101, 217, 10), -- Ice Giant, nível 122, fora do guia
  (57, 456, 142, 126, 10), -- Ice Giant, nível 122, fora do guia
  (57, 457, 134, 86, 10), -- Coolutin, nível 132, fora do guia
  (57, 457, 192, 133, 10), -- Coolutin, nível 132, fora do guia
  (57, 562, 204, 104, 10), -- Dark Mammoth, nível 140, fora do guia
  (57, 562, 211, 166, 10), -- Dark Mammoth, nível 140, fora do guia
  (57, 458, 60, 150, 10), -- Iron Knight, nível 142
  (57, 458, 59, 80, 10), -- Iron Knight, nível 142, fora do guia
  (57, 563, 33, 95, 10), -- Dark Giant, nível 143
  (57, 563, 179, 64, 10), -- Dark Giant, nível 143, fora do guia
  (57, 564, 31, 51, 10), -- Dark Coolutin, nível 145, fora do guia
  (57, 564, 29, 195, 10), -- Dark Coolutin, nível 145
  (57, 565, 143, 43, 10), -- Dark Iron Knight, nível 148
  -- Vulcanus
  (63, 480, 142, 112, 10), -- Zombie Fighter, nível 90
  (63, 480, 104, 104, 10), -- Zombie Fighter, nível 90
  (63, 480, 92, 158, 10), -- Zombie Fighter, nível 90
  (63, 482, 169, 144, 10), -- Resurrected Gladiator, nível 93
  (63, 482, 95, 75, 10), -- Resurrected Gladiator, nível 93, fora do guia
  (63, 482, 154, 196, 10), -- Resurrected Gladiator, nível 93, fora do guia
  (63, 484, 176, 54, 10), -- Ash Slaughterer, nível 100, fora do guia
  (63, 484, 215, 140, 10), -- Ash Slaughterer, nível 100, fora do guia
  (63, 486, 83, 48, 10), -- Blood Assassin, nível 107, fora do guia
  (63, 486, 49, 44, 10), -- Blood Assassin, nível 107
  (63, 486, 27, 139, 10), -- Blood Assassin, nível 107, fora do guia
  (63, 487, 32, 205, 10), -- Cruel Blood Assassin, nível 109
  (63, 487, 93, 212, 10), -- Cruel Blood Assassin, nível 109, fora do guia
  (63, 489, 192, 173, 10), -- Burning Lava Giant, nível 111, fora do guia
  (63, 489, 215, 45, 10), -- Burning Lava Giant, nível 111
  (63, 489, 31, 86, 10), -- Burning Lava Giant, nível 111, fora do guia
  (63, 490, 225, 175, 10), -- Ruthless Lava Giant, nível 113
  (63, 490, 174, 228, 10), -- Ruthless Lava Giant, nível 113, fora do guia
  -- Karutan 1
  (80, 569, 100, 127, 10), -- Venomous Chain Scorpion, nível 99
  (80, 569, 95, 114, 10), -- Venomous Chain Scorpion, nível 99
  (80, 569, 137, 152, 10), -- Venomous Chain Scorpion, nível 99
  (80, 569, 159, 154, 10), -- Venomous Chain Scorpion, nível 99
  (80, 570, 66, 117, 10), -- Bone Scorpion, nível 103, fora do guia
  (80, 570, 177, 93, 10), -- Bone Scorpion, nível 103, fora do guia
  (80, 570, 129, 59, 10), -- Bone Scorpion, nível 103
  (80, 571, 189, 131, 10), -- Orcus, nível 105, fora do guia
  (80, 571, 181, 189, 10), -- Orcus, nível 105, fora do guia
  (80, 571, 183, 43, 10), -- Orcus, nível 105
  (80, 573, 210, 188, 10), -- Crypta, nível 111
  (80, 573, 86, 64, 10), -- Crypta, nível 111, fora do guia
  (80, 573, 39, 186, 10), -- Crypta, nível 111, fora do guia
  (80, 574, 38, 143, 10), -- Crypos, nível 114, fora do guia
  (80, 574, 42, 56, 10), -- Crypos, nível 114
  (80, 574, 44, 90, 10), -- Crypos, nível 114, fora do guia
  -- Karutan 2
  (81, 571, 157, 30, 10), -- Orcus, nível 105
  (81, 571, 170, 30, 10), -- Orcus, nível 105
  (81, 571, 183, 37, 10), -- Orcus, nível 105
  (81, 571, 154, 43, 10), -- Orcus, nível 105
  (81, 571, 150, 80, 10), -- Orcus, nível 105, fora do guia
  (81, 572, 114, 68, 10), -- Gollock, nível 108, fora do guia
  (81, 572, 95, 100, 10), -- Gollock, nível 108, fora do guia
  (81, 572, 156, 111, 10), -- Gollock, nível 108
  (81, 572, 203, 127, 10), -- Gollock, nível 108, fora do guia
  (81, 575, 112, 125, 10), -- Condra, nível 117, fora do guia
  (81, 575, 65, 90, 10), -- Condra, nível 117, fora do guia
  (81, 575, 58, 59, 10), -- Condra, nível 117, fora do guia
  (81, 575, 134, 141, 10), -- Condra, nível 117
  (81, 576, 61, 145, 10), -- Narcondra, nível 120, fora do guia
  (81, 576, 197, 157, 10), -- Narcondra, nível 120
  (81, 576, 135, 160, 10), -- Narcondra, nível 120, fora do guia
  (81, 576, 67, 180, 10) -- Narcondra, nível 120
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

insert into preparo.aplicado (lote) values ('spots-4');
\endif

-- Itens das missões da segunda classe (Pergaminho do Imperador, Espada Quebrada, Lágrima do Elfo, Fragmento da Alma do Mago e Olho Abissal):
-- 5 em 1.000 por morte, e não 1. Continuam caindo só com a missão ativa. As missões do nível 220 estão no lote seguinte.
select not exists (select from preparo.aplicado where lote = 'segunda-classe-1') as falta_missao \gset
\if :falta_missao
do $$ declare grupos uuid[]; begin
  select array_agg(r."DropItemGroupId") into grupos from config."QuestDefinition" q join config."QuestItemRequirement" r on r."QuestDefinitionId" = q."Id"
    where q."Group" = 0 and q."Number" in (0, 1) and r."DropItemGroupId" is not null;
  if coalesce(cardinality(grupos), 0) <> 8 then -- duas missões, quatro classes
    raise exception 'segunda classe: esperava 8 grupos de drop, achei %', coalesce(cardinality(grupos), 0);
  end if;
  update config."DropItemGroup" set "Chance" = 0.005 where "Id" = any (grupos) and "Chance" = 0.001; -- valor mudado no painel fica
end $$;
insert into preparo.aplicado (lote) values ('segunda-classe-1');
\endif

-- Itens das missões do Marlon: Anel da Honra (herói) e Pedra Negra (combo), também 5 em 1.000 por morte. As missões do nível 380 não mudam.
select not exists (select from preparo.aplicado where lote = 'heroi-e-combo-1') as faltam_marlon \gset
\if :faltam_marlon
do $$ declare grupos uuid[]; begin
  select array_agg(r."DropItemGroupId") into grupos from config."QuestDefinition" q join config."QuestItemRequirement" r on r."QuestDefinitionId" = q."Id"
    where q."Group" = 0 and q."Number" in (2, 3) and r."DropItemGroupId" is not null;
  if coalesce(cardinality(grupos), 0) <> 5 then -- a do herói em quatro classes e a do combo em uma
    raise exception 'herói e combo: esperava 5 grupos de drop, achei %', coalesce(cardinality(grupos), 0);
  end if;
  update config."DropItemGroup" set "Chance" = 0.005 where "Id" = any (grupos) and "Chance" = 0.001; -- valor mudado no painel fica
end $$;
insert into preparo.aplicado (lote) values ('heroi-e-combo-1');
\endif

-- Illusion Temple: o OpenMU 0.10.1 tem os mapas e a combinação, mas não a partida. As peças do convite (Pergaminho Antigo, 13-49, e Pacto do
-- Feiticeiro da Ilusão, 13-50) saem dos mapas, e a combinação sai do Goblin do Caos. Nada é apagado e quem já tem as peças continua com elas.
-- Quando o evento existir, é só ligar de novo os 12 grupos aos mapas dos grupos do Osso de Sangue e a combinação 37 ao Goblin do Caos (238).
select not exists (select from preparo.aplicado where lote = 'sem-illusion-temple-1') as falta_templo \gset
\if :falta_templo
do $$ declare grupos uuid[]; begin
  select array_agg(distinct x."DropItemGroupId") into grupos from config."DropItemGroupItemDefinition" x
    join config."ItemDefinition" d on d."Id" = x."ItemDefinitionId" where d."Group" = 13 and d."Number" in (49, 50);
  if coalesce(cardinality(grupos), 0) <> 12 then -- duas peças, seis níveis
    raise exception 'illusion temple: esperava 12 grupos de drop, achei %', coalesce(cardinality(grupos), 0);
  end if;
  if exists (select from config."DropItemGroupItemDefinition" x join config."ItemDefinition" d on d."Id" = x."ItemDefinitionId"
      where x."DropItemGroupId" = any (grupos) and not (d."Group" = 13 and d."Number" in (49, 50))) then
    raise exception 'illusion temple: um dos grupos também solta outro item';
  end if;
  delete from config."GameMapDefinitionDropItemGroup" where "DropItemGroupId" = any (grupos);
  update config."ItemCrafting" c set "MonsterDefinitionId" = null from config."MonsterDefinition" m
    where m."Id" = c."MonsterDefinitionId" and m."Number" = 238 and c."Number" = 37;
end $$;
insert into preparo.aplicado (lote) values ('sem-illusion-temple-1');
\endif

-- Bosses. O prêmio (Caixas de Kundun e o drop especial) é do plugin publico/jogo/trava/Bosses.cs: aqui se desliga o sorteio comum deles, que dava
-- Zen ou um item qualquer, e aumenta o tempo dos que renasciam em 2 min 30 s. Death Beam Knight (63), Dark Phoenix (77) e Hell Maine (309) ficam
-- como estavam, com o item da missão do nível 380. Os dourados que não davam caixa ganham a do dourado de força parecida.
select not exists (select from preparo.aplicado where lote = 'bosses-1') as faltam_bosses \gset
\if :faltam_bosses
do $$ declare feitos int; begin
  update config."MonsterDefinition" set "NumberOfMaximumItemDrops" = 0
    where "Number" in (38, 49, 59, 161, 181, 189, 197, 267, 275, 295, 338, 349, 361, 362, 363, 459);
  get diagnostics feitos = row_count;
  if feitos <> 16 then raise exception 'bosses: esperava 16 monstros, achei %', feitos; end if;
  update config."MonsterDefinition" set "RespawnDelay" = case "Number" when 59 then interval '1 hour' else interval '30 minutes' end where "Number" in (38, 49, 59);
  -- Soldado Dourado: +1, do Goblin. Vepar Dourado: +2, do Titã. Roda Dourada: +3, do Dragão.
  insert into config."MonsterDefinitionDropItemGroup" ("MonsterDefinitionId", "DropItemGroupId")
    select sem."Id", x."DropItemGroupId" from (values (54, 78), (81, 53), (83, 79)) par(sem, com)
    join config."MonsterDefinition" sem on sem."Number" = par.sem join config."MonsterDefinition" com on com."Number" = par.com
    join config."MonsterDefinitionDropItemGroup" x on x."MonsterDefinitionId" = com."Id"
    join config."DropItemGroup" g on g."Id" = x."DropItemGroupId" and g."Chance" >= 1 and g."ItemLevel" between 8 and 12
    on conflict do nothing;
  get diagnostics feitos = row_count;
  if feitos <> 3 then raise exception 'bosses: esperava a caixa de 3 dourados, achei %', feitos; end if;
end $$;
insert into preparo.aplicado (lote) values ('bosses-1');
\endif
