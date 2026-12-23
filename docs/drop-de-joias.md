# Drop de joias

Como está no OpenMU 0.10.1 com a configuração de fábrica e os spots da 1.1.2. O banco de produção não foi consultado: se alguém mudou um drop pelo painel, não aparece aqui.

## Como o jogo sorteia

- Cada morte dá um sorteio só (menos nos chefes do evento de Kanturu): 50% zen, 30% item comum, cerca de 15% nada, e 0,1% o "grupo das joias".
- Esse grupo tem 10 itens, e só 5 são joias: Caos, Bênção, Alma, Vida e Criação. Os outros são Ale, Anjo da Guarda, Imp, Uniria e Town Portal. Todos os que o nível do monstro permite têm a mesma chance.
- A joia só cai de monstro do nível dela para cima. A Joia do Caos também tem teto: acima do nível 66 não cai de monstro comum.

| Nível do monstro | Joias que podem cair | Chance de cada uma | Mortes por joia, de qualquer tipo |
|---|---|---|---|
| 1 a 11 | nenhuma | - | - |
| 12 a 14 | Caos | 0,1000% | 1.000 |
| 15 a 22 | Caos | 0,0500% | 2.000 |
| 23 a 24 | Caos | 0,0333% | 3.000 |
| 25 a 27 | Caos, Bênção | 0,0200% | 2.500 |
| 28 a 29 | Caos, Bênção | 0,0167% | 3.000 |
| 30 a 66 | Caos, Bênção, Alma | 0,0125% | 2.667 |
| 67 a 71 | Bênção, Alma | 0,0143% | 3.500 |
| 72 a 148 | Bênção, Alma, Vida, Criação | 0,0111% | 2.250 |

Guardião: 0,1% por morte, só em Land of Trials, de monstro do nível 75 para cima. Harmonia e Gemstone não caem de monstro na 1.1.2.

## Por que quase não cai

- A chance é de fábrica. Os nossos arquivos (`preparo.sql`, `spots.sql`, taxas) não mexem em drop; os spots até ajudam, porque dão mais mortes por hora.
- A experiência 400x não muda a chance, mas corta o número de mortes. Do nível 1 ao 400, matando sempre o monstro mais forte até o limite indicado:

| Monstros até o nível | Mortes até o 400 | Joias no caminho todo |
|---|---|---|
| 80 | 7.350 | 3,3 |
| 100 | 3.460 | 1,5 |
| 148 | 1.110 | 0,5 |

A conta usa a fórmula do jogo, sozinho, sem bônus de experiência.

## Proposta (nada foi mudado)

Tirar as joias do grupo atual e dar a elas um grupo só delas, sem Ale, Anjo, Imp, Uniria e Town Portal, e deixar a Joia do Caos cair também acima do nível 66. Suposição: 3.000 mortes por hora em um spot da Arena (5 monstros mortos a cada 6 segundos; o máximo, com respawn de 3 s, é 6.000). Para monstros do nível 72 para cima:

| Chance por morte | Mortes por joia | Joias por hora | De cada tipo por hora |
|---|---|---|---|
| Hoje (0,044% somadas, sem Caos) | 2.250 | 1,3 | 0,3 |
| 0,3% | 333 | 9 | 1,8 |
| 0,5% | 200 | 15 | 3,0 |
| 1,0% | 100 | 30 | 6,0 |

Recomendação: 0,5%. A conta é 3.000 × 0,005 = 15 joias por hora, 3 de cada tipo.

## Outras fontes

- Dragão Vermelho (invasão): sempre uma entre Caos, Bênção e Alma. Mago Branco (invasão): sempre uma Bênção.
- Chaos Castle: 90% de chance de uma joia no prêmio. Blood Castle: Joia do Caos no prêmio.
- Box of Luck, estojos de joias, missões e caixas de compensação do evento Doppelganger.

## Monstros e mapas, por joia

Entre parênteses, o nível. Blood Castle, Devil Square, Chaos Castle, Kalima, Kanturu Event e Imperial Guardian só têm monstros durante o evento ou com o ingresso. No Chaos Castle, o drop dos monstros é próprio (Bênção e Alma em mortes sorteadas), então ele fica fora das listas.

### Joia do Caos: monstros do nível 12 ao 66

- **Lorencia:** Touro Guerreiro de Elite (12), Liche (14), Gigante (17), Guerreiro Esqueleto (19)
- **Dungeon:** Guerreiro Esqueleto (19), Larva (25), Ciclope (28), Fantasma (32), Arqueiro Esqueleto (34), Cão do Inferno (38), Aranha do Inferno (40), Esqueleto de Elite (42), Liche do Trovão (44), Touro Venenoso (46), Cavaleiro Negro (48), Górgone (55)
- **Devias:** Verme (20), Monstro de Gelo (22), Hommerd (24), Assassino (26), Ieti (30), Ieti de Elite (36), Rainha de Gelo (52)
- **Noria:** Caçador (13), Monstro da Floresta (15), Agon (16), Golem de Pedra (18)
- **Lost Tower:** Sombra (47), Sombra Venenosa (50), Mago Amaldiçoado (54), Vaca da Morte (57), Demônio (60), Cavaleiro da Morte (62), Górgone da Morte (64), Balrog (66)
- **Arena:** Sombra (47), Sombra Venenosa (50), Mago Amaldiçoado (54), Vaca da Morte (57), Demônio (60), Cavaleiro da Morte (62), Górgone da Morte (64), Grande Bahamut (66)
- **Atlans:** Bahamut (43), Vepar (45), Valquíria (46), Grande Bahamut (66)
- **Devil Square 1:** Ciclope (28), Arqueiro Esqueleto (34), Cão do Inferno (38), Aranha do Inferno (40), Touro Venenoso (46), Sombra (47), Górgone (55)
- **Devil Square 2:** Cavaleiro Negro (48), Sombra Venenosa (50), Mago Amaldiçoado (54), Vaca da Morte (57), Cavaleiro da Morte (62), Górgone da Morte (64)
- **Devil Square 3:** Schriker 2 (53), Vaca da Morte (57), Demônio (60), Górgone da Morte (64)
- **Blood Castle 1:** Guerreiro Esqueleto Chefe 1 (56), Arqueiro Esqueleto Chefe 1 (61), Soldado Caveira Negra 1 (66)
- **Blood Castle 2:** Guerreiro Esqueleto Chefe 2 (64)
- **Kalima 1:** Aegis 1 (17), Centurião Renegado 1 (19), Soldado Sanguinário 1 (21), Anjo da Morte 1 (24), Necron 1 (28), Centurião da Morte 1 (33), Schriker 1 (40), Ilusão de Kundun 1 (52)
- **Kalima 2:** Aegis 2 (32), Centurião Renegado 2 (34), Soldado Sanguinário 2 (37), Anjo da Morte 2 (40), Necron 2 (44), Centurião da Morte 2 (48), Schriker 2 (53), Ilusão de Kundun 2 (65)
- **Kalima 3:** Aegis 3 (46), Centurião Renegado 3 (48), Soldado Sanguinário 3 (50), Anjo da Morte 3 (53), Necron 3 (58), Centurião da Morte 3 (63)
- **Kalima 4:** Aegis 4 (62), Centurião Renegado 4 (66)
- **Elvenland:** Borboleta Poluída (13), Coelho Horrendo (19), Lobisomem (24), Liche Amaldiçoado (30), Golem Totem (36), Grizzly (43), Capitão Grizzly (48)

### Joia da Bênção: monstros do nível 25 para cima

- **Dungeon:** Larva (25), Ciclope (28), Fantasma (32), Arqueiro Esqueleto (34), Cão do Inferno (38), Aranha do Inferno (40), Esqueleto de Elite (42), Liche do Trovão (44), Touro Venenoso (46), Cavaleiro Negro (48), Górgone (55)
- **Devias:** Assassino (26), Ieti (30), Ieti de Elite (36), Rainha de Gelo (52)
- **Lost Tower:** Sombra (47), Sombra Venenosa (50), Mago Amaldiçoado (54), Vaca da Morte (57), Demônio (60), Cavaleiro da Morte (62), Górgone da Morte (64), Balrog (66)
- **Arena:** Sombra (47), Sombra Venenosa (50), Mago Amaldiçoado (54), Vaca da Morte (57), Demônio (60), Cavaleiro da Morte (62), Górgone da Morte (64), Grande Bahamut (66), Valquíria Prateada (68), Rei Lagarto (70), Mutante (72), Orc da Floresta (74), Alquamos (75), Lobo Sanguinário (76), Mega Crust (78), Lobo de Espinhos (80), Roda de Ferro (80), Ginete de Ferro (82), Queen Rainer (82), Tantallos (83), Cavaleiro do Raio (84), Golem Venenoso (84), Sátiro (85), Drakan (86), Caçador da Lâmina (88), Lutador Zumbi (90), Abelha Rainha (92), Kentauros (93), Rainha Bruxa (94), Cavaleiro Fantasma (96), Gigantis (98), Berserker (100), Grande Drakan (100), Golem de Fogo (102), Genocida (105), Orcus (105), Napin Fantasma (106), Assassino Sanguinário (107), Gigante de Lava Incandescente (111), Orc Sanguinário (114), Cauda Dupla (117), Terror (119), Guerreiro Berserker (123), Guerreiro Gigantis (128), Rainha Sapi (131), Coolutin (132), Mestre das Sombras (137), Cavaleiro de Ferro Negro (148)
- **Atlans:** Bahamut (43), Vepar (45), Valquíria (46), Grande Bahamut (66), Valquíria Prateada (68), Rei Lagarto (70), Hidra (74)
- **Tarkan:** Mutante (72), Lobo Sanguinário (76), Roda de Ferro (80), Tantallos (83), Cavaleiro do Raio (84), Zaikan (90), Cavaleiro do Raio da Morte (93)
- **Devil Square 1:** Ciclope (28), Arqueiro Esqueleto (34), Cão do Inferno (38), Aranha do Inferno (40), Touro Venenoso (46), Sombra (47), Górgone (55)
- **Devil Square 2:** Cavaleiro Negro (48), Sombra Venenosa (50), Mago Amaldiçoado (54), Vaca da Morte (57), Cavaleiro da Morte (62), Górgone da Morte (64), Hidra (74)
- **Devil Square 3:** Schriker 2 (53), Vaca da Morte (57), Demônio (60), Górgone da Morte (64), Orc Arqueiro (70), Orc de Elite (74), Balrog de Metal (77)
- **Devil Square 4:** Orc Arqueiro (70), Orc de Elite (74), Guerreiro do Machado (75), Lobo Sanguinário (76), Roda de Ferro (80), Queen Rainer (82), Rei Amaldiçoado (86)
- **Icarus:** Alquamos (75), Mega Crust (78), Queen Rainer (82), Drakan (86), Crust Alfa (92), Cavaleiro Fantasma (96), Grande Drakan (100), Fênix Negra (108)
- **Blood Castle 1:** Guerreiro Esqueleto Chefe 1 (56), Arqueiro Esqueleto Chefe 1 (61), Soldado Caveira Negra 1 (66), Ogro Gigante 1 (70), Cavaleiro Esqueleto Vermelho 1 (74), Esqueleto Mágico 1 (79)
- **Blood Castle 2:** Guerreiro Esqueleto Chefe 2 (64), Arqueiro Esqueleto Chefe 2 (69), Soldado Caveira Negra 2 (75), Ogro Gigante 2 (79), Cavaleiro Esqueleto Vermelho 2 (82), Esqueleto Mágico 2 (88)
- **Blood Castle 3:** Guerreiro Esqueleto Chefe 3 (70), Arqueiro Esqueleto Chefe 3 (75), Soldado Caveira Negra 3 (80), Ogro Gigante 3 (85), Cavaleiro Esqueleto Vermelho 3 (87), Esqueleto Mágico 3 (90)
- **Blood Castle 4:** Guerreiro Esqueleto Chefe 4 (76), Arqueiro Esqueleto Chefe 4 (81), Soldado Caveira Negra 4 (86), Ogro Gigante 4 (90), Cavaleiro Esqueleto Vermelho 4 (94), Esqueleto Mágico 4 (99)
- **Blood Castle 5:** Guerreiro Esqueleto Chefe 5 (85), Arqueiro Esqueleto Chefe 5 (87), Soldado Caveira Negra 5 (90), Ogro Gigante 5 (93), Cavaleiro Esqueleto Vermelho 5 (98), Esqueleto Mágico 5 (102)
- **Blood Castle 6:** Guerreiro Esqueleto Chefe 6 (110), Arqueiro Esqueleto Chefe 6 (112), Soldado Caveira Negra 6 (118), Ogro Gigante 6 (120), Cavaleiro Esqueleto Vermelho 6 (127), Esqueleto Mágico 6 (135)
- **Blood Castle 7:** Guerreiro Esqueleto Chefe 7 (105), Arqueiro Esqueleto Chefe 7 (106), Soldado Caveira Negra 7 (110), Ogro Gigante 7 (112), Cavaleiro Esqueleto Vermelho 7 (119), Esqueleto Mágico 7 (125)
- **Kalima 1:** Necron 1 (28), Centurião da Morte 1 (33), Schriker 1 (40), Ilusão de Kundun 1 (52)
- **Kalima 2:** Aegis 2 (32), Centurião Renegado 2 (34), Soldado Sanguinário 2 (37), Anjo da Morte 2 (40), Necron 2 (44), Centurião da Morte 2 (48), Schriker 2 (53), Ilusão de Kundun 2 (65)
- **Kalima 3:** Aegis 3 (46), Centurião Renegado 3 (48), Soldado Sanguinário 3 (50), Anjo da Morte 3 (53), Necron 3 (58), Centurião da Morte 3 (63), Schriker 3 (69), Ilusão de Kundun 3 (81)
- **Kalima 4:** Aegis 4 (62), Centurião Renegado 4 (66), Soldado Sanguinário 4 (70), Anjo da Morte 4 (74), Necron 4 (78), Centurião da Morte 4 (83), Schriker 4 (88), Ilusão de Kundun 4 (100)
- **Kalima 5:** Aegis 5 (79), Centurião Renegado 5 (82), Soldado Sanguinário 5 (85), Anjo da Morte 5 (88), Necron 5 (93), Centurião da Morte 5 (98), Schriker 5 (105), Ilusão de Kundun 5 (117)
- **Kalima 6:** Aegis 6 (95), Centurião Renegado 6 (98), Soldado Sanguinário 6 (101), Anjo da Morte 6 (105), Necron 6 (109), Centurião da Morte 6 (114), Schriker 6 (119), Ilusão de Kundun 6 (140)
- **Land_of_Trials:** Guerreiro do Machado (75), Guerreiro Lagarto (78), Golem Venenoso (84), Abelha Rainha (92), Golem de Fogo (102), Erohim (128)
- **Devil Square 5:** Anjo da Morte 4 (74), Guerreiro do Machado (75), Lobo Sanguinário (76), Mega Crust (78), Cavaleiro do Raio (84), Drakan (86), Golem de Fogo (102)
- **Devil Square 6:** Guerreiro Lagarto (78), Roda de Ferro (80), Queen Rainer (82), Golem Venenoso (84), Abelha Rainha (92), Crust Alfa (92), Ilusão de Kundun 4 (100)
- **Devil Square 7:** Gigantis (98), Berserker (100), Persona (118), Terror (119), Balram (Trainee) (134), Soram (Trainee) (134), Elfo Negro (135)
- **Aida:** Árvore da Morte (72), Orc da Floresta (74), Ginete da Morte (78), Golem Azul (84), Rainha Bruxa (94), Maine do Inferno (98), Orc Sanguinário (114), Ginete da Morte Sanguinário (115), Golem Sanguinário (117), Rainha Bruxa Sanguinária (120)
- **Crywolf Fortress:** Batedor de Arco (97), Batedor de Lança (97), Batedor de Martelo (97), Lobisomem (118), Batedor (Herói) (123), Lobisomem (Herói) (127), Balram (132), Tanker (133), Balram (134), Espírito da Morte (134), Soram (134), Balgass (135), Elfo Negro (135)
- **Kalima 7:** Aegis 7 (111), Centurião Renegado 7 (114), Soldado Sanguinário 7 (117), Anjo da Morte 7 (121), Necron 7 (125), Centurião da Morte 7 (130), Schriker 7 (135), Ilusão de Kundun 7 (140)
- **Kanturu_I:** Lobo de Espinhos (80), Ginete de Ferro (82), Sátiro (85), Caçador da Lâmina (88), Kentauros (93), Gigantis (98), Berserker (100), Genocida (105), Guerreiro Berserker (123), Guerreiro Kentauros (126), Guerreiro Gigantis (128), Guerreiro Genocida (129)
- **Kanturu_III:** Cauda Dupla (117), Persona (118), Terror (119)
- **Kanturu Event:** Caçador da Lâmina (88), Genocida (105), Cauda Dupla (117), Persona (118), Terror (119), Maya (Mão Direita) (130), Maya (Mão Esquerda) (130), Maya (140), Pesadelo (145)
- **Barracks of Balgass:** Balram (Recruta) (117), Espírito da Morte (Recruta) (119), Soram (Recruta) (119)
- **Balgass Refuge:** Espírito da Morte (Recruta) (119), Soram (Recruta) (119), Elfo Negro (Recruta) (128)
- **Elvenland:** Liche Amaldiçoado (30), Golem Totem (36), Grizzly (43), Capitão Grizzly (48)
- **Blood Castle 8:** Guerreiro Esqueleto Chefe 8 (114), Arqueiro Esqueleto Chefe 8 (117), Soldado Caveira Negra 8 (125), Ogro Gigante 8 (129), Cavaleiro Esqueleto Vermelho 8 (132), Esqueleto Mágico 8 (140)
- **Swamp Of Calmness:** Sapi-Unus (95), Sapi-Duo (96), Napin do Trovão (97), Peão das Sombras (98), Cavaleiro das Sombras (100), Sapi-Tres (102), Visão das Sombras (104), Napin Fantasma (106), Napin Flamejante (107), Rainha Sapi (131), Napin de Gelo (135), Mestre das Sombras (137)
- **LaCleon:** Caminhante do Gelo (102), Mamute Gigante (112), Gigante de Gelo (122), Coolutin (132), Mamute Negro (140), Cavaleiro de Ferro (142), Gigante Negro (143), Coolutin Negro (145), Cavaleiro de Ferro Negro (148)
- **LaCleon Boss:** Coolutin (132), Selupan (145)
- **Vulcanus:** Lutador Zumbi (90), Gladiador Ressuscitado (93), Matador das Cinzas (100), Assassino Sanguinário (107), Assassino Sanguinário Cruel (109), Gigante de Lava Incandescente (111), Gigante de Lava Impiedoso (113), Lutador Zumbi (120), Gladiador Ressuscitado (121), Matador das Cinzas (122), Assassino Sanguinário Cruel (123), Gigante de Lava Impiedoso (124)
- **Fortress of Imperial Guardian 1:** Ocelot the Lord (113), Forsaker (115), Defensor (118), Instrutor de Combate (118), Eric the Guard (120), Quarter Master (134), Lorde Demônio (141), Fred (145)
- **Fortress of Imperial Guardian 2:** Ocelot the Lord (113), Forsaker (115), Defensor (118), Eric the Guard (120), Fantasma Negro (134), Aticle's Head (135), Lucas (142), Hammerize (143)
- **Fortress of Imperial Guardian 3:** Ocelot the Lord (113), Forsaker (115), Defensor (118), Banshee (119), Eric the Guard (120), Caçador de Cabeças (140), Berserker Duplo (144), Raymond (146)
- **Fortress of Imperial Guardian 4:** Forsaker (115), Defensor (118), Eric the Guard (120), Gayion The Gladiator (138), Jerry (140), Lucas (142), Raymond (146)
- **Karutan 1:** Escorpião de Correntes Venenoso (99), Escorpião de Osso (103), Orcus (105), Crypta (111), Crypos (114)
- **Karutan 2:** Orcus (105), Gollock (108), Condra (117), Narcondra (120)

### Joia da Alma: monstros do nível 30 para cima

- **Dungeon:** Fantasma (32), Arqueiro Esqueleto (34), Cão do Inferno (38), Aranha do Inferno (40), Esqueleto de Elite (42), Liche do Trovão (44), Touro Venenoso (46), Cavaleiro Negro (48), Górgone (55)
- **Devias:** Ieti (30), Ieti de Elite (36), Rainha de Gelo (52)
- **Lost Tower:** Sombra (47), Sombra Venenosa (50), Mago Amaldiçoado (54), Vaca da Morte (57), Demônio (60), Cavaleiro da Morte (62), Górgone da Morte (64), Balrog (66)
- **Arena:** Sombra (47), Sombra Venenosa (50), Mago Amaldiçoado (54), Vaca da Morte (57), Demônio (60), Cavaleiro da Morte (62), Górgone da Morte (64), Grande Bahamut (66), Valquíria Prateada (68), Rei Lagarto (70), Mutante (72), Orc da Floresta (74), Alquamos (75), Lobo Sanguinário (76), Mega Crust (78), Lobo de Espinhos (80), Roda de Ferro (80), Ginete de Ferro (82), Queen Rainer (82), Tantallos (83), Cavaleiro do Raio (84), Golem Venenoso (84), Sátiro (85), Drakan (86), Caçador da Lâmina (88), Lutador Zumbi (90), Abelha Rainha (92), Kentauros (93), Rainha Bruxa (94), Cavaleiro Fantasma (96), Gigantis (98), Berserker (100), Grande Drakan (100), Golem de Fogo (102), Genocida (105), Orcus (105), Napin Fantasma (106), Assassino Sanguinário (107), Gigante de Lava Incandescente (111), Orc Sanguinário (114), Cauda Dupla (117), Terror (119), Guerreiro Berserker (123), Guerreiro Gigantis (128), Rainha Sapi (131), Coolutin (132), Mestre das Sombras (137), Cavaleiro de Ferro Negro (148)
- **Atlans:** Bahamut (43), Vepar (45), Valquíria (46), Grande Bahamut (66), Valquíria Prateada (68), Rei Lagarto (70), Hidra (74)
- **Tarkan:** Mutante (72), Lobo Sanguinário (76), Roda de Ferro (80), Tantallos (83), Cavaleiro do Raio (84), Zaikan (90), Cavaleiro do Raio da Morte (93)
- **Devil Square 1:** Arqueiro Esqueleto (34), Cão do Inferno (38), Aranha do Inferno (40), Touro Venenoso (46), Sombra (47), Górgone (55)
- **Devil Square 2:** Cavaleiro Negro (48), Sombra Venenosa (50), Mago Amaldiçoado (54), Vaca da Morte (57), Cavaleiro da Morte (62), Górgone da Morte (64), Hidra (74)
- **Devil Square 3:** Schriker 2 (53), Vaca da Morte (57), Demônio (60), Górgone da Morte (64), Orc Arqueiro (70), Orc de Elite (74), Balrog de Metal (77)
- **Devil Square 4:** Orc Arqueiro (70), Orc de Elite (74), Guerreiro do Machado (75), Lobo Sanguinário (76), Roda de Ferro (80), Queen Rainer (82), Rei Amaldiçoado (86)
- **Icarus:** Alquamos (75), Mega Crust (78), Queen Rainer (82), Drakan (86), Crust Alfa (92), Cavaleiro Fantasma (96), Grande Drakan (100), Fênix Negra (108)
- **Blood Castle 1:** Guerreiro Esqueleto Chefe 1 (56), Arqueiro Esqueleto Chefe 1 (61), Soldado Caveira Negra 1 (66), Ogro Gigante 1 (70), Cavaleiro Esqueleto Vermelho 1 (74), Esqueleto Mágico 1 (79)
- **Blood Castle 2:** Guerreiro Esqueleto Chefe 2 (64), Arqueiro Esqueleto Chefe 2 (69), Soldado Caveira Negra 2 (75), Ogro Gigante 2 (79), Cavaleiro Esqueleto Vermelho 2 (82), Esqueleto Mágico 2 (88)
- **Blood Castle 3:** Guerreiro Esqueleto Chefe 3 (70), Arqueiro Esqueleto Chefe 3 (75), Soldado Caveira Negra 3 (80), Ogro Gigante 3 (85), Cavaleiro Esqueleto Vermelho 3 (87), Esqueleto Mágico 3 (90)
- **Blood Castle 4:** Guerreiro Esqueleto Chefe 4 (76), Arqueiro Esqueleto Chefe 4 (81), Soldado Caveira Negra 4 (86), Ogro Gigante 4 (90), Cavaleiro Esqueleto Vermelho 4 (94), Esqueleto Mágico 4 (99)
- **Blood Castle 5:** Guerreiro Esqueleto Chefe 5 (85), Arqueiro Esqueleto Chefe 5 (87), Soldado Caveira Negra 5 (90), Ogro Gigante 5 (93), Cavaleiro Esqueleto Vermelho 5 (98), Esqueleto Mágico 5 (102)
- **Blood Castle 6:** Guerreiro Esqueleto Chefe 6 (110), Arqueiro Esqueleto Chefe 6 (112), Soldado Caveira Negra 6 (118), Ogro Gigante 6 (120), Cavaleiro Esqueleto Vermelho 6 (127), Esqueleto Mágico 6 (135)
- **Blood Castle 7:** Guerreiro Esqueleto Chefe 7 (105), Arqueiro Esqueleto Chefe 7 (106), Soldado Caveira Negra 7 (110), Ogro Gigante 7 (112), Cavaleiro Esqueleto Vermelho 7 (119), Esqueleto Mágico 7 (125)
- **Kalima 1:** Centurião da Morte 1 (33), Schriker 1 (40), Ilusão de Kundun 1 (52)
- **Kalima 2:** Aegis 2 (32), Centurião Renegado 2 (34), Soldado Sanguinário 2 (37), Anjo da Morte 2 (40), Necron 2 (44), Centurião da Morte 2 (48), Schriker 2 (53), Ilusão de Kundun 2 (65)
- **Kalima 3:** Aegis 3 (46), Centurião Renegado 3 (48), Soldado Sanguinário 3 (50), Anjo da Morte 3 (53), Necron 3 (58), Centurião da Morte 3 (63), Schriker 3 (69), Ilusão de Kundun 3 (81)
- **Kalima 4:** Aegis 4 (62), Centurião Renegado 4 (66), Soldado Sanguinário 4 (70), Anjo da Morte 4 (74), Necron 4 (78), Centurião da Morte 4 (83), Schriker 4 (88), Ilusão de Kundun 4 (100)
- **Kalima 5:** Aegis 5 (79), Centurião Renegado 5 (82), Soldado Sanguinário 5 (85), Anjo da Morte 5 (88), Necron 5 (93), Centurião da Morte 5 (98), Schriker 5 (105), Ilusão de Kundun 5 (117)
- **Kalima 6:** Aegis 6 (95), Centurião Renegado 6 (98), Soldado Sanguinário 6 (101), Anjo da Morte 6 (105), Necron 6 (109), Centurião da Morte 6 (114), Schriker 6 (119), Ilusão de Kundun 6 (140)
- **Land_of_Trials:** Guerreiro do Machado (75), Guerreiro Lagarto (78), Golem Venenoso (84), Abelha Rainha (92), Golem de Fogo (102), Erohim (128)
- **Devil Square 5:** Anjo da Morte 4 (74), Guerreiro do Machado (75), Lobo Sanguinário (76), Mega Crust (78), Cavaleiro do Raio (84), Drakan (86), Golem de Fogo (102)
- **Devil Square 6:** Guerreiro Lagarto (78), Roda de Ferro (80), Queen Rainer (82), Golem Venenoso (84), Abelha Rainha (92), Crust Alfa (92), Ilusão de Kundun 4 (100)
- **Devil Square 7:** Gigantis (98), Berserker (100), Persona (118), Terror (119), Balram (Trainee) (134), Soram (Trainee) (134), Elfo Negro (135)
- **Aida:** Árvore da Morte (72), Orc da Floresta (74), Ginete da Morte (78), Golem Azul (84), Rainha Bruxa (94), Maine do Inferno (98), Orc Sanguinário (114), Ginete da Morte Sanguinário (115), Golem Sanguinário (117), Rainha Bruxa Sanguinária (120)
- **Crywolf Fortress:** Batedor de Arco (97), Batedor de Lança (97), Batedor de Martelo (97), Lobisomem (118), Batedor (Herói) (123), Lobisomem (Herói) (127), Balram (132), Tanker (133), Balram (134), Espírito da Morte (134), Soram (134), Balgass (135), Elfo Negro (135)
- **Kalima 7:** Aegis 7 (111), Centurião Renegado 7 (114), Soldado Sanguinário 7 (117), Anjo da Morte 7 (121), Necron 7 (125), Centurião da Morte 7 (130), Schriker 7 (135), Ilusão de Kundun 7 (140)
- **Kanturu_I:** Lobo de Espinhos (80), Ginete de Ferro (82), Sátiro (85), Caçador da Lâmina (88), Kentauros (93), Gigantis (98), Berserker (100), Genocida (105), Guerreiro Berserker (123), Guerreiro Kentauros (126), Guerreiro Gigantis (128), Guerreiro Genocida (129)
- **Kanturu_III:** Cauda Dupla (117), Persona (118), Terror (119)
- **Kanturu Event:** Caçador da Lâmina (88), Genocida (105), Cauda Dupla (117), Persona (118), Terror (119), Maya (Mão Direita) (130), Maya (Mão Esquerda) (130), Maya (140), Pesadelo (145)
- **Barracks of Balgass:** Balram (Recruta) (117), Espírito da Morte (Recruta) (119), Soram (Recruta) (119)
- **Balgass Refuge:** Espírito da Morte (Recruta) (119), Soram (Recruta) (119), Elfo Negro (Recruta) (128)
- **Elvenland:** Liche Amaldiçoado (30), Golem Totem (36), Grizzly (43), Capitão Grizzly (48)
- **Blood Castle 8:** Guerreiro Esqueleto Chefe 8 (114), Arqueiro Esqueleto Chefe 8 (117), Soldado Caveira Negra 8 (125), Ogro Gigante 8 (129), Cavaleiro Esqueleto Vermelho 8 (132), Esqueleto Mágico 8 (140)
- **Swamp Of Calmness:** Sapi-Unus (95), Sapi-Duo (96), Napin do Trovão (97), Peão das Sombras (98), Cavaleiro das Sombras (100), Sapi-Tres (102), Visão das Sombras (104), Napin Fantasma (106), Napin Flamejante (107), Rainha Sapi (131), Napin de Gelo (135), Mestre das Sombras (137)
- **LaCleon:** Caminhante do Gelo (102), Mamute Gigante (112), Gigante de Gelo (122), Coolutin (132), Mamute Negro (140), Cavaleiro de Ferro (142), Gigante Negro (143), Coolutin Negro (145), Cavaleiro de Ferro Negro (148)
- **LaCleon Boss:** Coolutin (132), Selupan (145)
- **Vulcanus:** Lutador Zumbi (90), Gladiador Ressuscitado (93), Matador das Cinzas (100), Assassino Sanguinário (107), Assassino Sanguinário Cruel (109), Gigante de Lava Incandescente (111), Gigante de Lava Impiedoso (113), Lutador Zumbi (120), Gladiador Ressuscitado (121), Matador das Cinzas (122), Assassino Sanguinário Cruel (123), Gigante de Lava Impiedoso (124)
- **Fortress of Imperial Guardian 1:** Ocelot the Lord (113), Forsaker (115), Defensor (118), Instrutor de Combate (118), Eric the Guard (120), Quarter Master (134), Lorde Demônio (141), Fred (145)
- **Fortress of Imperial Guardian 2:** Ocelot the Lord (113), Forsaker (115), Defensor (118), Eric the Guard (120), Fantasma Negro (134), Aticle's Head (135), Lucas (142), Hammerize (143)
- **Fortress of Imperial Guardian 3:** Ocelot the Lord (113), Forsaker (115), Defensor (118), Banshee (119), Eric the Guard (120), Caçador de Cabeças (140), Berserker Duplo (144), Raymond (146)
- **Fortress of Imperial Guardian 4:** Forsaker (115), Defensor (118), Eric the Guard (120), Gayion The Gladiator (138), Jerry (140), Lucas (142), Raymond (146)
- **Karutan 1:** Escorpião de Correntes Venenoso (99), Escorpião de Osso (103), Orcus (105), Crypta (111), Crypos (114)
- **Karutan 2:** Orcus (105), Gollock (108), Condra (117), Narcondra (120)

### Joia da Vida: monstros do nível 72 para cima

- **Arena:** Mutante (72), Orc da Floresta (74), Alquamos (75), Lobo Sanguinário (76), Mega Crust (78), Lobo de Espinhos (80), Roda de Ferro (80), Ginete de Ferro (82), Queen Rainer (82), Tantallos (83), Cavaleiro do Raio (84), Golem Venenoso (84), Sátiro (85), Drakan (86), Caçador da Lâmina (88), Lutador Zumbi (90), Abelha Rainha (92), Kentauros (93), Rainha Bruxa (94), Cavaleiro Fantasma (96), Gigantis (98), Berserker (100), Grande Drakan (100), Golem de Fogo (102), Genocida (105), Orcus (105), Napin Fantasma (106), Assassino Sanguinário (107), Gigante de Lava Incandescente (111), Orc Sanguinário (114), Cauda Dupla (117), Terror (119), Guerreiro Berserker (123), Guerreiro Gigantis (128), Rainha Sapi (131), Coolutin (132), Mestre das Sombras (137), Cavaleiro de Ferro Negro (148)
- **Atlans:** Hidra (74)
- **Tarkan:** Mutante (72), Lobo Sanguinário (76), Roda de Ferro (80), Tantallos (83), Cavaleiro do Raio (84), Zaikan (90), Cavaleiro do Raio da Morte (93)
- **Devil Square 2:** Hidra (74)
- **Devil Square 3:** Orc de Elite (74), Balrog de Metal (77)
- **Devil Square 4:** Orc de Elite (74), Guerreiro do Machado (75), Lobo Sanguinário (76), Roda de Ferro (80), Queen Rainer (82), Rei Amaldiçoado (86)
- **Icarus:** Alquamos (75), Mega Crust (78), Queen Rainer (82), Drakan (86), Crust Alfa (92), Cavaleiro Fantasma (96), Grande Drakan (100), Fênix Negra (108)
- **Blood Castle 1:** Cavaleiro Esqueleto Vermelho 1 (74), Esqueleto Mágico 1 (79)
- **Blood Castle 2:** Soldado Caveira Negra 2 (75), Ogro Gigante 2 (79), Cavaleiro Esqueleto Vermelho 2 (82), Esqueleto Mágico 2 (88)
- **Blood Castle 3:** Arqueiro Esqueleto Chefe 3 (75), Soldado Caveira Negra 3 (80), Ogro Gigante 3 (85), Cavaleiro Esqueleto Vermelho 3 (87), Esqueleto Mágico 3 (90)
- **Blood Castle 4:** Guerreiro Esqueleto Chefe 4 (76), Arqueiro Esqueleto Chefe 4 (81), Soldado Caveira Negra 4 (86), Ogro Gigante 4 (90), Cavaleiro Esqueleto Vermelho 4 (94), Esqueleto Mágico 4 (99)
- **Blood Castle 5:** Guerreiro Esqueleto Chefe 5 (85), Arqueiro Esqueleto Chefe 5 (87), Soldado Caveira Negra 5 (90), Ogro Gigante 5 (93), Cavaleiro Esqueleto Vermelho 5 (98), Esqueleto Mágico 5 (102)
- **Blood Castle 6:** Guerreiro Esqueleto Chefe 6 (110), Arqueiro Esqueleto Chefe 6 (112), Soldado Caveira Negra 6 (118), Ogro Gigante 6 (120), Cavaleiro Esqueleto Vermelho 6 (127), Esqueleto Mágico 6 (135)
- **Blood Castle 7:** Guerreiro Esqueleto Chefe 7 (105), Arqueiro Esqueleto Chefe 7 (106), Soldado Caveira Negra 7 (110), Ogro Gigante 7 (112), Cavaleiro Esqueleto Vermelho 7 (119), Esqueleto Mágico 7 (125)
- **Kalima 3:** Ilusão de Kundun 3 (81)
- **Kalima 4:** Anjo da Morte 4 (74), Necron 4 (78), Centurião da Morte 4 (83), Schriker 4 (88), Ilusão de Kundun 4 (100)
- **Kalima 5:** Aegis 5 (79), Centurião Renegado 5 (82), Soldado Sanguinário 5 (85), Anjo da Morte 5 (88), Necron 5 (93), Centurião da Morte 5 (98), Schriker 5 (105), Ilusão de Kundun 5 (117)
- **Kalima 6:** Aegis 6 (95), Centurião Renegado 6 (98), Soldado Sanguinário 6 (101), Anjo da Morte 6 (105), Necron 6 (109), Centurião da Morte 6 (114), Schriker 6 (119), Ilusão de Kundun 6 (140)
- **Land_of_Trials:** Guerreiro do Machado (75), Guerreiro Lagarto (78), Golem Venenoso (84), Abelha Rainha (92), Golem de Fogo (102), Erohim (128)
- **Devil Square 5:** Anjo da Morte 4 (74), Guerreiro do Machado (75), Lobo Sanguinário (76), Mega Crust (78), Cavaleiro do Raio (84), Drakan (86), Golem de Fogo (102)
- **Devil Square 6:** Guerreiro Lagarto (78), Roda de Ferro (80), Queen Rainer (82), Golem Venenoso (84), Abelha Rainha (92), Crust Alfa (92), Ilusão de Kundun 4 (100)
- **Devil Square 7:** Gigantis (98), Berserker (100), Persona (118), Terror (119), Balram (Trainee) (134), Soram (Trainee) (134), Elfo Negro (135)
- **Aida:** Árvore da Morte (72), Orc da Floresta (74), Ginete da Morte (78), Golem Azul (84), Rainha Bruxa (94), Maine do Inferno (98), Orc Sanguinário (114), Ginete da Morte Sanguinário (115), Golem Sanguinário (117), Rainha Bruxa Sanguinária (120)
- **Crywolf Fortress:** Batedor de Arco (97), Batedor de Lança (97), Batedor de Martelo (97), Lobisomem (118), Batedor (Herói) (123), Lobisomem (Herói) (127), Balram (132), Tanker (133), Balram (134), Espírito da Morte (134), Soram (134), Balgass (135), Elfo Negro (135)
- **Kalima 7:** Aegis 7 (111), Centurião Renegado 7 (114), Soldado Sanguinário 7 (117), Anjo da Morte 7 (121), Necron 7 (125), Centurião da Morte 7 (130), Schriker 7 (135), Ilusão de Kundun 7 (140)
- **Kanturu_I:** Lobo de Espinhos (80), Ginete de Ferro (82), Sátiro (85), Caçador da Lâmina (88), Kentauros (93), Gigantis (98), Berserker (100), Genocida (105), Guerreiro Berserker (123), Guerreiro Kentauros (126), Guerreiro Gigantis (128), Guerreiro Genocida (129)
- **Kanturu_III:** Cauda Dupla (117), Persona (118), Terror (119)
- **Kanturu Event:** Caçador da Lâmina (88), Genocida (105), Cauda Dupla (117), Persona (118), Terror (119), Maya (Mão Direita) (130), Maya (Mão Esquerda) (130), Maya (140), Pesadelo (145)
- **Barracks of Balgass:** Balram (Recruta) (117), Espírito da Morte (Recruta) (119), Soram (Recruta) (119)
- **Balgass Refuge:** Espírito da Morte (Recruta) (119), Soram (Recruta) (119), Elfo Negro (Recruta) (128)
- **Blood Castle 8:** Guerreiro Esqueleto Chefe 8 (114), Arqueiro Esqueleto Chefe 8 (117), Soldado Caveira Negra 8 (125), Ogro Gigante 8 (129), Cavaleiro Esqueleto Vermelho 8 (132), Esqueleto Mágico 8 (140)
- **Swamp Of Calmness:** Sapi-Unus (95), Sapi-Duo (96), Napin do Trovão (97), Peão das Sombras (98), Cavaleiro das Sombras (100), Sapi-Tres (102), Visão das Sombras (104), Napin Fantasma (106), Napin Flamejante (107), Rainha Sapi (131), Napin de Gelo (135), Mestre das Sombras (137)
- **LaCleon:** Caminhante do Gelo (102), Mamute Gigante (112), Gigante de Gelo (122), Coolutin (132), Mamute Negro (140), Cavaleiro de Ferro (142), Gigante Negro (143), Coolutin Negro (145), Cavaleiro de Ferro Negro (148)
- **LaCleon Boss:** Coolutin (132), Selupan (145)
- **Vulcanus:** Lutador Zumbi (90), Gladiador Ressuscitado (93), Matador das Cinzas (100), Assassino Sanguinário (107), Assassino Sanguinário Cruel (109), Gigante de Lava Incandescente (111), Gigante de Lava Impiedoso (113), Lutador Zumbi (120), Gladiador Ressuscitado (121), Matador das Cinzas (122), Assassino Sanguinário Cruel (123), Gigante de Lava Impiedoso (124)
- **Fortress of Imperial Guardian 1:** Ocelot the Lord (113), Forsaker (115), Defensor (118), Instrutor de Combate (118), Eric the Guard (120), Quarter Master (134), Lorde Demônio (141), Fred (145)
- **Fortress of Imperial Guardian 2:** Ocelot the Lord (113), Forsaker (115), Defensor (118), Eric the Guard (120), Fantasma Negro (134), Aticle's Head (135), Lucas (142), Hammerize (143)
- **Fortress of Imperial Guardian 3:** Ocelot the Lord (113), Forsaker (115), Defensor (118), Banshee (119), Eric the Guard (120), Caçador de Cabeças (140), Berserker Duplo (144), Raymond (146)
- **Fortress of Imperial Guardian 4:** Forsaker (115), Defensor (118), Eric the Guard (120), Gayion The Gladiator (138), Jerry (140), Lucas (142), Raymond (146)
- **Karutan 1:** Escorpião de Correntes Venenoso (99), Escorpião de Osso (103), Orcus (105), Crypta (111), Crypos (114)
- **Karutan 2:** Orcus (105), Gollock (108), Condra (117), Narcondra (120)

### Joia da Criação: monstros do nível 72 para cima

- **Arena:** Mutante (72), Orc da Floresta (74), Alquamos (75), Lobo Sanguinário (76), Mega Crust (78), Lobo de Espinhos (80), Roda de Ferro (80), Ginete de Ferro (82), Queen Rainer (82), Tantallos (83), Cavaleiro do Raio (84), Golem Venenoso (84), Sátiro (85), Drakan (86), Caçador da Lâmina (88), Lutador Zumbi (90), Abelha Rainha (92), Kentauros (93), Rainha Bruxa (94), Cavaleiro Fantasma (96), Gigantis (98), Berserker (100), Grande Drakan (100), Golem de Fogo (102), Genocida (105), Orcus (105), Napin Fantasma (106), Assassino Sanguinário (107), Gigante de Lava Incandescente (111), Orc Sanguinário (114), Cauda Dupla (117), Terror (119), Guerreiro Berserker (123), Guerreiro Gigantis (128), Rainha Sapi (131), Coolutin (132), Mestre das Sombras (137), Cavaleiro de Ferro Negro (148)
- **Atlans:** Hidra (74)
- **Tarkan:** Mutante (72), Lobo Sanguinário (76), Roda de Ferro (80), Tantallos (83), Cavaleiro do Raio (84), Zaikan (90), Cavaleiro do Raio da Morte (93)
- **Devil Square 2:** Hidra (74)
- **Devil Square 3:** Orc de Elite (74), Balrog de Metal (77)
- **Devil Square 4:** Orc de Elite (74), Guerreiro do Machado (75), Lobo Sanguinário (76), Roda de Ferro (80), Queen Rainer (82), Rei Amaldiçoado (86)
- **Icarus:** Alquamos (75), Mega Crust (78), Queen Rainer (82), Drakan (86), Crust Alfa (92), Cavaleiro Fantasma (96), Grande Drakan (100), Fênix Negra (108)
- **Blood Castle 1:** Cavaleiro Esqueleto Vermelho 1 (74), Esqueleto Mágico 1 (79)
- **Blood Castle 2:** Soldado Caveira Negra 2 (75), Ogro Gigante 2 (79), Cavaleiro Esqueleto Vermelho 2 (82), Esqueleto Mágico 2 (88)
- **Blood Castle 3:** Arqueiro Esqueleto Chefe 3 (75), Soldado Caveira Negra 3 (80), Ogro Gigante 3 (85), Cavaleiro Esqueleto Vermelho 3 (87), Esqueleto Mágico 3 (90)
- **Blood Castle 4:** Guerreiro Esqueleto Chefe 4 (76), Arqueiro Esqueleto Chefe 4 (81), Soldado Caveira Negra 4 (86), Ogro Gigante 4 (90), Cavaleiro Esqueleto Vermelho 4 (94), Esqueleto Mágico 4 (99)
- **Blood Castle 5:** Guerreiro Esqueleto Chefe 5 (85), Arqueiro Esqueleto Chefe 5 (87), Soldado Caveira Negra 5 (90), Ogro Gigante 5 (93), Cavaleiro Esqueleto Vermelho 5 (98), Esqueleto Mágico 5 (102)
- **Blood Castle 6:** Guerreiro Esqueleto Chefe 6 (110), Arqueiro Esqueleto Chefe 6 (112), Soldado Caveira Negra 6 (118), Ogro Gigante 6 (120), Cavaleiro Esqueleto Vermelho 6 (127), Esqueleto Mágico 6 (135)
- **Blood Castle 7:** Guerreiro Esqueleto Chefe 7 (105), Arqueiro Esqueleto Chefe 7 (106), Soldado Caveira Negra 7 (110), Ogro Gigante 7 (112), Cavaleiro Esqueleto Vermelho 7 (119), Esqueleto Mágico 7 (125)
- **Kalima 3:** Ilusão de Kundun 3 (81)
- **Kalima 4:** Anjo da Morte 4 (74), Necron 4 (78), Centurião da Morte 4 (83), Schriker 4 (88), Ilusão de Kundun 4 (100)
- **Kalima 5:** Aegis 5 (79), Centurião Renegado 5 (82), Soldado Sanguinário 5 (85), Anjo da Morte 5 (88), Necron 5 (93), Centurião da Morte 5 (98), Schriker 5 (105), Ilusão de Kundun 5 (117)
- **Kalima 6:** Aegis 6 (95), Centurião Renegado 6 (98), Soldado Sanguinário 6 (101), Anjo da Morte 6 (105), Necron 6 (109), Centurião da Morte 6 (114), Schriker 6 (119), Ilusão de Kundun 6 (140)
- **Land_of_Trials:** Guerreiro do Machado (75), Guerreiro Lagarto (78), Golem Venenoso (84), Abelha Rainha (92), Golem de Fogo (102), Erohim (128)
- **Devil Square 5:** Anjo da Morte 4 (74), Guerreiro do Machado (75), Lobo Sanguinário (76), Mega Crust (78), Cavaleiro do Raio (84), Drakan (86), Golem de Fogo (102)
- **Devil Square 6:** Guerreiro Lagarto (78), Roda de Ferro (80), Queen Rainer (82), Golem Venenoso (84), Abelha Rainha (92), Crust Alfa (92), Ilusão de Kundun 4 (100)
- **Devil Square 7:** Gigantis (98), Berserker (100), Persona (118), Terror (119), Balram (Trainee) (134), Soram (Trainee) (134), Elfo Negro (135)
- **Aida:** Árvore da Morte (72), Orc da Floresta (74), Ginete da Morte (78), Golem Azul (84), Rainha Bruxa (94), Maine do Inferno (98), Orc Sanguinário (114), Ginete da Morte Sanguinário (115), Golem Sanguinário (117), Rainha Bruxa Sanguinária (120)
- **Crywolf Fortress:** Batedor de Arco (97), Batedor de Lança (97), Batedor de Martelo (97), Lobisomem (118), Batedor (Herói) (123), Lobisomem (Herói) (127), Balram (132), Tanker (133), Balram (134), Espírito da Morte (134), Soram (134), Balgass (135), Elfo Negro (135)
- **Kalima 7:** Aegis 7 (111), Centurião Renegado 7 (114), Soldado Sanguinário 7 (117), Anjo da Morte 7 (121), Necron 7 (125), Centurião da Morte 7 (130), Schriker 7 (135), Ilusão de Kundun 7 (140)
- **Kanturu_I:** Lobo de Espinhos (80), Ginete de Ferro (82), Sátiro (85), Caçador da Lâmina (88), Kentauros (93), Gigantis (98), Berserker (100), Genocida (105), Guerreiro Berserker (123), Guerreiro Kentauros (126), Guerreiro Gigantis (128), Guerreiro Genocida (129)
- **Kanturu_III:** Cauda Dupla (117), Persona (118), Terror (119)
- **Kanturu Event:** Caçador da Lâmina (88), Genocida (105), Cauda Dupla (117), Persona (118), Terror (119), Maya (Mão Direita) (130), Maya (Mão Esquerda) (130), Maya (140), Pesadelo (145)
- **Barracks of Balgass:** Balram (Recruta) (117), Espírito da Morte (Recruta) (119), Soram (Recruta) (119)
- **Balgass Refuge:** Espírito da Morte (Recruta) (119), Soram (Recruta) (119), Elfo Negro (Recruta) (128)
- **Blood Castle 8:** Guerreiro Esqueleto Chefe 8 (114), Arqueiro Esqueleto Chefe 8 (117), Soldado Caveira Negra 8 (125), Ogro Gigante 8 (129), Cavaleiro Esqueleto Vermelho 8 (132), Esqueleto Mágico 8 (140)
- **Swamp Of Calmness:** Sapi-Unus (95), Sapi-Duo (96), Napin do Trovão (97), Peão das Sombras (98), Cavaleiro das Sombras (100), Sapi-Tres (102), Visão das Sombras (104), Napin Fantasma (106), Napin Flamejante (107), Rainha Sapi (131), Napin de Gelo (135), Mestre das Sombras (137)
- **LaCleon:** Caminhante do Gelo (102), Mamute Gigante (112), Gigante de Gelo (122), Coolutin (132), Mamute Negro (140), Cavaleiro de Ferro (142), Gigante Negro (143), Coolutin Negro (145), Cavaleiro de Ferro Negro (148)
- **LaCleon Boss:** Coolutin (132), Selupan (145)
- **Vulcanus:** Lutador Zumbi (90), Gladiador Ressuscitado (93), Matador das Cinzas (100), Assassino Sanguinário (107), Assassino Sanguinário Cruel (109), Gigante de Lava Incandescente (111), Gigante de Lava Impiedoso (113), Lutador Zumbi (120), Gladiador Ressuscitado (121), Matador das Cinzas (122), Assassino Sanguinário Cruel (123), Gigante de Lava Impiedoso (124)
- **Fortress of Imperial Guardian 1:** Ocelot the Lord (113), Forsaker (115), Defensor (118), Instrutor de Combate (118), Eric the Guard (120), Quarter Master (134), Lorde Demônio (141), Fred (145)
- **Fortress of Imperial Guardian 2:** Ocelot the Lord (113), Forsaker (115), Defensor (118), Eric the Guard (120), Fantasma Negro (134), Aticle's Head (135), Lucas (142), Hammerize (143)
- **Fortress of Imperial Guardian 3:** Ocelot the Lord (113), Forsaker (115), Defensor (118), Banshee (119), Eric the Guard (120), Caçador de Cabeças (140), Berserker Duplo (144), Raymond (146)
- **Fortress of Imperial Guardian 4:** Forsaker (115), Defensor (118), Eric the Guard (120), Gayion The Gladiator (138), Jerry (140), Lucas (142), Raymond (146)
- **Karutan 1:** Escorpião de Correntes Venenoso (99), Escorpião de Osso (103), Orcus (105), Crypta (111), Crypos (114)
- **Karutan 2:** Orcus (105), Gollock (108), Condra (117), Narcondra (120)

### Joia do Guardião: monstros do nível 75 para cima

- **Land_of_Trials:** Guerreiro do Machado (75), Guerreiro Lagarto (78), Golem Venenoso (84), Abelha Rainha (92), Golem de Fogo (102), Erohim (128)
