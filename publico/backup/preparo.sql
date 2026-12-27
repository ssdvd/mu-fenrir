-- Idempotente. Roda a cada subida e uma vez por dia, como superusuário.
set client_min_messages = warning;
\getenv senha_site SITE_DB_PW
\getenv chave_api SITE_CHAVE_API

-- 1. Contas de fábrica: senha igual ao usuário e algumas são de game master.
--    O site recusa esses nomes, então nenhum jogador perde a conta aqui.
delete from data."Account" where "LoginName" in (
  'test0','test1','test2','test3','test4','test5','test6','test7','test8','test9','test300','test400',
  'testgm','testgm2','testunlock','quest1','quest2','quest3','ancient','socket');

-- 2. No máximo 3 contas em jogo por IP (vale a partir da próxima subida do jogo).
update config."PlugInConfiguration" set "IsActive" = true
  where "TypeId" = '2c779f5e-379e-4ce0-bfcc-ca6455d757b3' and not "IsActive";

-- 2b. Servidores Odin e Thor, a 400x. Só mexe no estado de fábrica, para não desfazer mudanças do painel.
--     O cliente mostra um botão por grupo (ID / 20), por isso o Thor é o 20. Vale na próxima subida do jogo.
select count(*) = 3 as de_fabrica from config."GameServerDefinition" where "Description" in ('Server 0', 'Server 1', 'Server 2') \gset
\if :de_fabrica
  delete from config."GameServerDefinition" where "Description" = 'Server 2';
  update config."GameServerDefinition" set "Description" = 'Odin' where "Description" = 'Server 0';
  update config."GameServerDefinition" set "Description" = 'Thor', "ServerID" = 20 where "Description" = 'Server 1';
  update config."GameConfiguration" set "ExperienceRate" = 400, "MasterExperienceRate" = 400;
\endif

-- 2c. Trava de versão do cliente. O login original fica desligado: se o plugin não carregar, ninguém entra
--     (em vez de entrar qualquer versão). Vale na próxima subida do jogo.
insert into config."PlugInConfiguration" ("Id", "GameConfigurationId", "TypeId", "IsActive", "ExternalAssemblyName")
select '7c0c1e52-54d3-4c0b-9e9e-4d5552414c48', "Id", '7c0c1e52-54d3-4c0b-9e9e-4d5552414c48', true, 'Fenrir.Trava.dll'
  from config."GameConfiguration" limit 1
on conflict ("Id") do update set "IsActive" = true, "ExternalAssemblyName" = excluded."ExternalAssemblyName";
update config."PlugInConfiguration" set "IsActive" = false where "TypeId" = '4a816fe5-809b-4d42-af9f-1929fabd3295' and "IsActive";

-- 2d. Resets: nível 400, volta ao 10, até 500 resets, 1.000.000 de Zen vezes o número do reset. Os pontos crescem por faixa
--     e o total de todos os resets volta de uma vez, para distribuir de novo. A soma foi feita para dar para levar todos os
--     atributos ao máximo clássico, 32.767 (4 atributos por volta do reset 430, Lorde das Trevas no 498).
--     Só mexe no que está de fábrica: o que for mudado ou desligado no painel fica. Vale na próxima subida do jogo.
update config."AttributeDefinition" set "MaximumValue" = 32767
  where "MaximumValue" is null and "Id" in ('123282fe-fead-448e-ad2c-baece939b4b1', '1ae9c014-e3cd-4703-bd05-1b65f5f94ceb',
    '6ca5c3a6-b109-45a5-87a7-fdcb107b4982', '01b0ef28-f7a0-46b5-97ba-2b624a54cd75', '6af2c9df-3ae4-4721-8462-9a8ec7f56fe4');
-- /resetstats, que devolve os pontos dos atributos por 1.000.000 de Zen, liga junto com o reset, uma vez só.
update config."PlugInConfiguration" set "IsActive" = true
  where "TypeId" = '0f1e2d3c-4b5a-6978-8c7d-6e5f4a3b2c1d' and exists (select from config."PlugInConfiguration"
    where "TypeId" = '6a9d585d-79d7-4674-b6ea-7e87392fa501' and "CustomConfiguration" like '%"ResetLimit": null%');
update config."PlugInConfiguration" set "IsActive" = true, "CustomConfiguration" = '{
  "$id": "", "ResetLimit": 500, "RequiredLevel": 400, "LevelAfterReset": 10,
  "RequiredMoney": 1000000, "MultiplyRequiredMoneyByResetCount": true, "RequiredResetItem": null,
  "ItemCostTiers": {"$id": "", "$values": []},
  "ResetStats": true, "PointsPerReset": 200, "MultiplyPointsByResetCount": false, "ReplacePointsPerReset": true,
  "PointsTiers": {"$id": "", "$values": [
    {"$id": "", "MinimumResetCount": 1, "PointsGranted": 200},
    {"$id": "", "MinimumResetCount": 101, "PointsGranted": 250},
    {"$id": "", "MinimumResetCount": 201, "PointsGranted": 300},
    {"$id": "", "MinimumResetCount": 301, "PointsGranted": 400},
    {"$id": "", "MinimumResetCount": 401, "PointsGranted": 470}]},
  "MoveHome": true, "LogOut": true}'
  where "TypeId" = '6a9d585d-79d7-4674-b6ea-7e87392fa501' and "CustomConfiguration" like '%"ResetLimit": null%';

-- O Leo pergunta antes do reset (publico/jogo/trava/ResetComPergunta.cs). O NPC original, que resetava no primeiro clique, fica
-- sempre desligado. Vale na próxima subida do jogo.
update config."PlugInConfiguration" set "IsActive" = false where "TypeId" = '08953be6-dabf-49cc-a500-fdb9dc2c4d80' and "IsActive";

-- 2d2. Bônus de novato (publico/jogo/trava/BonusDeNovato.cs): o atributo que guarda, em segundos, o tempo de bônus que falta a
--      cada personagem novo, e a linha que põe o multiplicador e as horas no painel. Só entra se faltar: o que for mudado no
--      painel fica. Vale na próxima subida do jogo.
insert into config."AttributeDefinition" ("Id", "GameConfigurationId", "Designation", "Description")
select '7c0c1e52-54d3-4c0b-9e9e-4d5552424e30', "Id", 'Bônus de novato (fim)', 'Quando acaba a XP extra do personagem, em minutos desde 2026.'
  from config."GameConfiguration" limit 1
on conflict ("Id") do nothing;
insert into config."PlugInConfiguration" ("Id", "GameConfigurationId", "TypeId", "IsActive", "ExternalAssemblyName", "CustomConfiguration")
select '7c0c1e52-54d3-4c0b-9e9e-4d5552424e31', "Id", '7c0c1e52-54d3-4c0b-9e9e-4d5552424e31', true, 'Fenrir.Trava.dll', '{"Multiplicador": 2, "Horas": 24}'
  from config."GameConfiguration" where not exists (select from config."PlugInConfiguration" where "TypeId" = '7c0c1e52-54d3-4c0b-9e9e-4d5552424e31') limit 1;

-- 2d3. Caixas de item excelente (publico/jogo/trava/Caixas.cs): a abertura original fica sempre desligada, e a linha põe as chances
--      no painel. Só entra se faltar. Vale na próxima subida do jogo.
update config."PlugInConfiguration" set "IsActive" = false where "TypeId" = '3d15d55d-eefe-4b5f-89b1-6934ab3f0bee' and "IsActive";
insert into config."PlugInConfiguration" ("Id", "GameConfigurationId", "TypeId", "IsActive", "ExternalAssemblyName", "CustomConfiguration")
select '7c0c1e52-54d3-4c0b-9e9e-4d5552435831', "Id", '7c0c1e52-54d3-4c0b-9e9e-4d5552435831', true, 'Fenrir.Trava.dll', '{"Full": 2, "DuasOpcoes": 5}'
  from config."GameConfiguration" where not exists (select from config."PlugInConfiguration" where "TypeId" = '7c0c1e52-54d3-4c0b-9e9e-4d5552435831') limit 1;

-- 2d4. Nível dos anéis e pendentes excelentes (publico/jogo/trava/AneisEPendentes.cs): a linha põe as chances no painel. Só entra se faltar.
insert into config."PlugInConfiguration" ("Id", "GameConfigurationId", "TypeId", "IsActive", "ExternalAssemblyName", "CustomConfiguration")
select '7c0c1e52-54d3-4c0b-9e9e-4d55414e4549', "Id", '7c0c1e52-54d3-4c0b-9e9e-4d55414e4549', true, 'Fenrir.Trava.dll', '{"Mais1": 25, "Mais2": 18, "Mais3": 12, "Mais4": 5}'
  from config."GameConfiguration" where not exists (select from config."PlugInConfiguration" where "TypeId" = '7c0c1e52-54d3-4c0b-9e9e-4d55414e4549') limit 1;

-- 2e. Português. O OpenMU guarda as traduções no próprio texto ("Texto||pt=Tradução||...") e lê a primeira parte como
--     chave, por isso só acrescenta no fim e só onde ainda não há português: o que for mudado no painel fica.
--     Os atributos ficam de fora: o /charinfo mostra esse texto cru. Nomes de mapas e itens
--     seguem como estão no banco. Vale na próxima subida do jogo.
create temp table traducao (ingles text, portugues text, frase boolean) on commit drop;
insert into traducao values
  ('Dark Wizard', 'Mago Negro', false), ('Soul Master', 'Mestre das Almas', false), ('Grand Master', 'Grão-Mestre', false),
  ('Dark Knight', 'Cavaleiro Negro', false), ('Blade Knight', 'Cavaleiro da Lâmina', false), ('Blade Master', 'Mestre da Lâmina', false),
  ('Fairy Elf', 'Elfa', false), ('Muse Elf', 'Elfa Musa', false), ('High Elf', 'Alta Elfa', false),
  ('Magic Gladiator', 'Gladiador Mágico', false), ('Duel Master', 'Mestre do Duelo', false),
  ('Dark Lord', 'Lorde das Trevas', false), ('Lord Emperor', 'Lorde Imperador', false),
  ('Summoner', 'Invocadora', false), ('Bloody Summoner', 'Invocadora Sangrenta', false), ('Dimension Master', 'Mestra das Dimensões', false),
  ('Rage Fighter', 'Lutador da Fúria', false), ('Fist Master', 'Mestre do Punho', false),
  ('Beware of the bosses! You have 5 minutes left.', 'Cuidado com os chefes! Restam 5 minutos.', true),
  ('Still alive? I have more for you.', 'Ainda vivos? Tenho mais para vocês.', true),
  ('Lets continue with some stronger enemies ...', 'Vamos continuar com inimigos mais fortes...', true),
  ('Enough monster kills, now destroy the Castle Gate!', 'Monstros suficientes derrotados. Agora destruam o Portão do Castelo!', true),
  ('{0} has demolished the Castle Gate!', '{0} destruiu o Portão do Castelo!', true),
  ('Kundun minions have been subdued! Destroy the Crystal Statue!', 'Os servos de Kundun foram derrotados! Destruam a Estátua de Cristal!', true),
  ('[{mapName}] Golden invasion!', '[{mapName}] Invasão dourada!', true),
  ('[{mapName}] Golden invasion has ended.', '[{mapName}] A invasão dourada terminou.', true),
  ('[{mapName}] Red Dragon invasion!', '[{mapName}] Invasão do Dragão Vermelho!', true),
  ('[{mapName}] Red Dragon invasion has ended.', '[{mapName}] A invasão do Dragão Vermelho terminou.', true),
  ('[{mapName}] White Wizard corps invasion!', '[{mapName}] Invasão da tropa do Mago Branco!', true),
  ('[{mapName}] White Wizard corps invasion has ended.', '[{mapName}] A invasão da tropa do Mago Branco terminou.', true),
  ('Blood Castle entrance is open and closes in {0} minute(s).', 'A entrada do Blood Castle está aberta e fecha em {0} min.', true),
  ('Blood Castle entrance closed.', 'A entrada do Blood Castle fechou.', true),
  ('Chaos Castle entrance is open and closes in {0} minute(s).', 'A entrada do Chaos Castle está aberta e fecha em {0} min.', true),
  ('Chaos Castle entrance closed.', 'A entrada do Chaos Castle fechou.', true),
  ('Devil Square entrance is open and closes in {0} minute(s).', 'A entrada da Devil Square está aberta e fecha em {0} min.', true),
  ('Devil Square entrance closed.', 'A entrada da Devil Square fechou.', true),
  ('Kanturu Refinery Tower entrance is open and closes in {0} minute(s).', 'A entrada da Kanturu Refinery Tower está aberta e fecha em {0} min.', true),
  ('Kanturu Refinery Tower entrance closed.', 'A entrada da Kanturu Refinery Tower fechou.', true),
  ('Happy Hour event has been started!', 'A Hora Feliz começou!', true),
  ('Happy Hour event has ended!', 'A Hora Feliz terminou!', true),
  -- Sem o {0}, que é o nome da missão em inglês.
  ('[{0}] Defeat {1} - {2}/{3}', 'Missão: {1}, {2} de {3}', true),
  ('Our team will never ask you for your password.', 'A equipe nunca pede a sua senha.', true),
  ('Confirmation: run again within 10 seconds to confirm inventory clearing', 'Para apagar todos os itens do inventário, repita o comando em até 10 segundos', true),
  ('Not enough money to run command', 'Você não tem Zen suficiente para usar o comando', true),
  ('Inventory cleared', 'Inventário limpo', true),
  ('Insufficient VIP level to use this command', 'Seu nível VIP não permite usar este comando', true);
-- Monstros, com os mesmos nomes do cliente (avisos de missão e de chefes derrotados).
insert into traducao values
  ('Alpha Crust', 'Crust Alfa', false), ('Angela the Supplier', 'Angela, a Fornecedora', false), ('Archangel', 'Arcanjo', false),
  ('Arena Guard', 'Guarda da Arena', false), ('Ash Slaughterer', 'Matador das Cinzas', false), ('Assassin', 'Assassino', false),
  ('Axe Warrior', 'Guerreiro do Machado', false), ('Balram (Trainee Soldier)', 'Balram (Recruta)', false),
  ('Beam Knight', 'Cavaleiro do Raio', false), ('Beetle Monster', 'Monstro Besouro', false), ('Berserk', 'Berserker', false),
  ('Berserker Warrior', 'Guerreiro Berserker', false), ('Blade Hunter', 'Caçador da Lâmina', false), ('Blaze Napin', 'Napin Flamejante', false),
  ('Blood Assassin', 'Assassino Sanguinário', false), ('Blood Soldier 1', 'Soldado Sanguinário 1', false),
  ('Blood Soldier 2', 'Soldado Sanguinário 2', false), ('Blood Soldier 3', 'Soldado Sanguinário 3', false),
  ('Blood Soldier 4', 'Soldado Sanguinário 4', false), ('Blood Soldier 5', 'Soldado Sanguinário 5', false),
  ('Blood Soldier 6', 'Soldado Sanguinário 6', false), ('Blood Soldier 7', 'Soldado Sanguinário 7', false),
  ('Bloody Death Rider', 'Ginete da Morte Sanguinário', false), ('Bloody Golem', 'Golem Sanguinário', false),
  ('Bloody Orc', 'Orc Sanguinário', false), ('Bloody Witch Queen', 'Rainha Bruxa Sanguinária', false), ('Bloody Wolf', 'Lobo Sanguinário', false),
  ('Blue Golem', 'Golem Azul', false), ('Bone Scorpion', 'Escorpião de Osso', false), ('Bow Scout', 'Batedor de Arco', false),
  ('Budge Dragon', 'Dragão Budge', false), ('Bull Fighter', 'Touro Guerreiro', false),
  ('Burning Lava Giant', 'Gigante de Lava Incandescente', false), ('Canon Tower', 'Torre de Canhão', false),
  ('Canon Trap', 'Armadilha de Canhão', false), ('Captain Grizzly', 'Capitão Grizzly', false),
  ('Captured Stone Statue (1)', 'Estátua de Pedra Capturada (1)', false), ('Captured Stone Statue (10)', 'Estátua de Pedra Capturada (10)', false),
  ('Captured Stone Statue (2)', 'Estátua de Pedra Capturada (2)', false), ('Captured Stone Statue (3)', 'Estátua de Pedra Capturada (3)', false),
  ('Captured Stone Statue (4)', 'Estátua de Pedra Capturada (4)', false), ('Captured Stone Statue (5)', 'Estátua de Pedra Capturada (5)', false),
  ('Captured Stone Statue (6)', 'Estátua de Pedra Capturada (6)', false), ('Captured Stone Statue (7)', 'Estátua de Pedra Capturada (7)', false),
  ('Captured Stone Statue (8)', 'Estátua de Pedra Capturada (8)', false), ('Captured Stone Statue (9)', 'Estátua de Pedra Capturada (9)', false),
  ('Caren the Barmaid', 'Caren, a Garçonete', false), ('Castle Gate', 'Portão do Castelo', false),
  ('Castle Gate Switch', 'Alavanca do Portão do Castelo', false), ('Chain Scorpion', 'Escorpião de Correntes', false),
  ('Chaos Card Master', 'Mestre das Cartas do Caos', false), ('Chaos Goblin', 'Goblin do Caos', false),
  ('Cherry Blossom Spirit', 'Espírito da Flor de Cereja', false), ('Cherry Blossom Tree', 'Cerejeira', false),
  ('Chief Skeleton Archer 1', 'Arqueiro Esqueleto Chefe 1', false), ('Chief Skeleton Archer 2', 'Arqueiro Esqueleto Chefe 2', false),
  ('Chief Skeleton Archer 3', 'Arqueiro Esqueleto Chefe 3', false), ('Chief Skeleton Archer 4', 'Arqueiro Esqueleto Chefe 4', false),
  ('Chief Skeleton Archer 5', 'Arqueiro Esqueleto Chefe 5', false), ('Chief Skeleton Archer 6', 'Arqueiro Esqueleto Chefe 6', false),
  ('Chief Skeleton Archer 7', 'Arqueiro Esqueleto Chefe 7', false), ('Chief Skeleton Archer 8', 'Arqueiro Esqueleto Chefe 8', false),
  ('Chief Skeleton Warrior 1', 'Guerreiro Esqueleto Chefe 1', false), ('Chief Skeleton Warrior 2', 'Guerreiro Esqueleto Chefe 2', false),
  ('Chief Skeleton Warrior 3', 'Guerreiro Esqueleto Chefe 3', false), ('Chief Skeleton Warrior 4', 'Guerreiro Esqueleto Chefe 4', false),
  ('Chief Skeleton Warrior 5', 'Guerreiro Esqueleto Chefe 5', false), ('Chief Skeleton Warrior 6', 'Guerreiro Esqueleto Chefe 6', false),
  ('Chief Skeleton Warrior 7', 'Guerreiro Esqueleto Chefe 7', false), ('Chief Skeleton Warrior 8', 'Guerreiro Esqueleto Chefe 8', false),
  ('Christine the General Goods Merchant', 'Christine, a Mercadora', false), ('Combat Instructor', 'Instrutor de Combate', false),
  ('Compensation Box', 'Caixa de Recompensa', false), ('Crown', 'Coroa', false), ('Crown Switch1', 'Interruptor da Coroa 1', false),
  ('Crown Switch2', 'Interruptor da Coroa 2', false), ('Cruel Blood Assassin', 'Assassino Sanguinário Cruel', false),
  ('Cursed King', 'Rei Amaldiçoado', false), ('Cursed Lich', 'Liche Amaldiçoado', false), ('Cursed Santa', 'Papai Noel Amaldiçoado', false),
  ('Cursed Statue', 'Estátua Amaldiçoada', false), ('Cursed Wizard', 'Mago Amaldiçoado', false), ('Cyclops', 'Ciclope', false),
  ('Dark Coolutin', 'Coolutin Negro', false), ('Dark Elf', 'Elfo Negro', false), ('Dark Elf (Trainee Soldier)', 'Elfo Negro (Recruta)', false),
  ('Dark Ghost', 'Fantasma Negro', false), ('Dark Giant', 'Gigante Negro', false), ('Dark Iron Knight', 'Cavaleiro de Ferro Negro', false),
  ('Dark Knight', 'Cavaleiro Negro', false), ('Dark Mammoth', 'Mamute Negro', false), ('Dark Phoenix', 'Fênix Negra', false),
  ('Dark Phoenix Shield', 'Escudo da Fênix Negra', false), ('Dark Skull Soldier 1', 'Soldado Caveira Negra 1', false),
  ('Dark Skull Soldier 2', 'Soldado Caveira Negra 2', false), ('Dark Skull Soldier 3', 'Soldado Caveira Negra 3', false),
  ('Dark Skull Soldier 4', 'Soldado Caveira Negra 4', false), ('Dark Skull Soldier 5', 'Soldado Caveira Negra 5', false),
  ('Dark Skull Soldier 6', 'Soldado Caveira Negra 6', false), ('Dark Skull Soldier 7', 'Soldado Caveira Negra 7', false),
  ('Dark Skull Soldier 8', 'Soldado Caveira Negra 8', false), ('Dark_Elf', 'Elfo Negro', false), ('Death Angel 1', 'Anjo da Morte 1', false),
  ('Death Angel 2', 'Anjo da Morte 2', false), ('Death Angel 3', 'Anjo da Morte 3', false), ('Death Angel 4', 'Anjo da Morte 4', false),
  ('Death Angel 5', 'Anjo da Morte 5', false), ('Death Angel 6', 'Anjo da Morte 6', false), ('Death Angel 7', 'Anjo da Morte 7', false),
  ('Death Beam Knight', 'Cavaleiro do Raio da Morte', false), ('Death Centurion 1', 'Centurião da Morte 1', false),
  ('Death Centurion 2', 'Centurião da Morte 2', false), ('Death Centurion 3', 'Centurião da Morte 3', false),
  ('Death Centurion 4', 'Centurião da Morte 4', false), ('Death Centurion 5', 'Centurião da Morte 5', false),
  ('Death Centurion 6', 'Centurião da Morte 6', false), ('Death Centurion 7', 'Centurião da Morte 7', false), ('Death Cow', 'Vaca da Morte', false),
  ('Death Gorgon', 'Górgone da Morte', false), ('Death Knight', 'Cavaleiro da Morte', false), ('Death Rider', 'Ginete da Morte', false),
  ('Death Spirit', 'Espírito da Morte', false), ('Death Spirit (Trainee Soldier)', 'Espírito da Morte (Recruta)', false),
  ('Death Tree', 'Árvore da Morte', false), ('Defender', 'Defensor', false), ('Destructive Ogre Archer', 'Ogro Arqueiro Destruidor', false),
  ('Destructive Ogre Soldier', 'Ogro Soldado Destruidor', false), ('Devil', 'Demônio', false), ('Devil Lord', 'Lorde Demônio', false),
  ('Doppelganger Dark Lord', 'Lorde das Trevas Doppelganger', false), ('Doppelganger Elf', 'Elfa Doppelganger', false),
  ('Doppelganger Knight', 'Cavaleiro Doppelganger', false), ('Doppelganger Magic Gladiator', 'Gladiador Mágico Doppelganger', false),
  ('Doppelganger Summoner', 'Invocadora Doppelganger', false), ('Doppelganger Wizard', 'Mago Doppelganger', false), ('Dreadfear', 'Terror', false),
  ('Dual Berserker', 'Berserker Duplo', false), ('Elf Lala', 'Elfa Lala', false), ('Elf Soldier', 'Elfa Soldado', false),
  ('Elite Bull Fighter', 'Touro Guerreiro de Elite', false), ('Elite Goblin', 'Goblin de Elite', false), ('Elite Orc', 'Orc de Elite', false),
  ('Elite Skeleton', 'Esqueleto de Elite', false), ('Elite Skill Soldier', 'Soldado de Elite', false), ('Elite Yeti', 'Ieti de Elite', false),
  ('Eo the Craftsman', 'Eo, o Artesão', false), ('Evil Gate', 'Portão do Mal', false), ('Fire Golem', 'Golem de Fogo', false),
  ('Fire Trap', 'Armadilha de Fogo', false), ('Forest Monster', 'Monstro da Floresta', false), ('Forest Orc', 'Orc da Floresta', false),
  ('GameMaster', 'GM', false), ('Gatekeeper', 'Porteiro', false), ('Gateway Machine', 'Máquina do Portal', false), ('Genocider', 'Genocida', false),
  ('Genocider Warrior', 'Guerreiro Genocida', false), ('Ghost', 'Fantasma', false), ('Ghost Napin', 'Napin Fantasma', false),
  ('Giant', 'Gigante', false), ('Giant Mammoth', 'Mamute Gigante', false), ('Giant Ogre 1', 'Ogro Gigante 1', false),
  ('Giant Ogre 2', 'Ogro Gigante 2', false), ('Giant Ogre 3', 'Ogro Gigante 3', false), ('Giant Ogre 4', 'Ogro Gigante 4', false),
  ('Giant Ogre 5', 'Ogro Gigante 5', false), ('Giant Ogre 6', 'Ogro Gigante 6', false), ('Giant Ogre 7', 'Ogro Gigante 7', false),
  ('Giant Ogre 8', 'Ogro Gigante 8', false), ('Gigantis Warrior', 'Guerreiro Gigantis', false), ('Golden Archer', 'Arqueiro Dourado', false),
  ('Golden Budge Dragon', 'Dragão Budge Dourado', false), ('Golden Compensation Box', 'Caixa de Recompensa Dourada', false),
  ('Golden Dragon', 'Dragão Dourado', false), ('Golden Goblin', 'Goblin Dourado', false), ('Golden Lizard King', 'Rei Lagarto Dourado', false),
  ('Golden Soldier', 'Soldado Dourado', false), ('Golden Tantallos', 'Tantallos Dourado', false), ('Golden Titan', 'Titã Dourado', false),
  ('Golden Vepar', 'Vepar Dourado', false), ('Golden Wheel', 'Roda Dourada', false), ('Gorgon', 'Górgone', false),
  ('Great Bahamut', 'Grande Bahamut', false), ('Great Drakan', 'Grande Drakan', false), ('Guard', 'Guarda', false), ('Guardian', 'Guardião', false),
  ('Guardian Statue', 'Estátua do Guardião', false), ('Guardsman', 'Guarda', false), ('Guild Master', 'Mestre da Guilda', false),
  ('Hammer Scout', 'Batedor de Martelo', false), ('Head Mounter', 'Caçador de Cabeças', false), ('Hell Hound', 'Cão do Inferno', false),
  ('Hell Maine', 'Maine do Inferno', false), ('Hell Spider', 'Aranha do Inferno', false), ('Hideous Rabbit', 'Coelho Horrendo', false),
  ('Hound', 'Cão de Caça', false), ('Hunter', 'Caçador', false), ('Hydra', 'Hidra', false), ('Ice Giant', 'Gigante de Gelo', false),
  ('Ice Monster', 'Monstro de Gelo', false), ('Ice Napin', 'Napin de Gelo', false), ('Ice Queen', 'Rainha de Gelo', false),
  ('Ice Walker', 'Caminhante do Gelo', false), ('Illusion Elder', 'Ancião da Ilusão', false), ('Illusion Sorcerer', 'Feiticeiro da Ilusão', false),
  ('Illusion of Kundun 1', 'Ilusão de Kundun 1', false), ('Illusion of Kundun 2', 'Ilusão de Kundun 2', false),
  ('Illusion of Kundun 3', 'Ilusão de Kundun 3', false), ('Illusion of Kundun 4', 'Ilusão de Kundun 4', false),
  ('Illusion of Kundun 5', 'Ilusão de Kundun 5', false), ('Illusion of Kundun 6', 'Ilusão de Kundun 6', false),
  ('Illusion of Kundun 7', 'Ilusão de Kundun 7', false), ('Iron Knight', 'Cavaleiro de Ferro', false), ('Iron Rider', 'Ginete de Ferro', false),
  ('Iron Stick Trap', 'Armadilha de Ferro', false), ('Iron Wheel', 'Roda de Ferro', false), ('Jeweler Raul', 'Raul, o Joalheiro', false),
  ('Kentauros Warrior', 'Guerreiro Kentauros', false), ('Lance Scout', 'Batedor de Lança', false), ('Lance Trap', 'Armadilha de Lança', false),
  ('Laser Trap', 'Armadilha de Laser', false), ('Leina the General Goods Merchant', 'Leina, a Mercadora', false), ('Lich', 'Liche', false),
  ('Life Stone', 'Pedra da Vida', false), ('Lion Gate', 'Portão do Leão', false), ('Lizard King', 'Rei Lagarto', false),
  ('Lizard Warrior', 'Guerreiro Lagarto', false), ('Lumen the Barmaid', 'Lumen, a Garçonete', false), ('MU Allies', 'Aliados do MU', false),
  ('MU Allies General', 'General dos Aliados do MU', false), ('Mad Butcher', 'Açougueiro Louco', false),
  ('Magic Skeleton 1', 'Esqueleto Mágico 1', false), ('Magic Skeleton 2', 'Esqueleto Mágico 2', false),
  ('Magic Skeleton 3', 'Esqueleto Mágico 3', false), ('Magic Skeleton 4', 'Esqueleto Mágico 4', false),
  ('Magic Skeleton 5', 'Esqueleto Mágico 5', false), ('Magic Skeleton 6', 'Esqueleto Mágico 6', false),
  ('Magic Skeleton 7', 'Esqueleto Mágico 7', false), ('Magic Skeleton 8', 'Esqueleto Mágico 8', false),
  ('Market Union Member Julia', 'Julia, da União do Mercado', false), ('Maya (Hand Left)', 'Maya (Mão Esquerda)', false),
  ('Maya (Hand Right)', 'Maya (Mão Direita)', false), ('Metal Balrog', 'Balrog de Metal', false),
  ('Meteorite Trap', 'Armadilha de Meteorito', false), ('Mutant', 'Mutante', false), ('Nightmare', 'Pesadelo', false),
  ('Oracle Layla', 'Oráculo Layla', false), ('Orc Archer', 'Orc Arqueiro', false), ('Pamela the Supplier', 'Pamela, a Fornecedora', false),
  ('Pet Trainer', 'Treinador de Mascotes', false), ('Phantom Knight', 'Cavaleiro Fantasma', false), ('Poison Bull', 'Touro Venenoso', false),
  ('Poison Golem', 'Golem Venenoso', false), ('Poison Shadow', 'Sombra Venenosa', false), ('Polluted Butterfly', 'Borboleta Poluída', false),
  ('Potion Girl Amy', 'Amy, a Garota das Poções', false), ('Queen Bee', 'Abelha Rainha', false), ('Red Dragon', 'Dragão Vermelho', false),
  ('Red Skeleton Knight 1', 'Cavaleiro Esqueleto Vermelho 1', false), ('Red Skeleton Knight 2', 'Cavaleiro Esqueleto Vermelho 2', false),
  ('Red Skeleton Knight 3', 'Cavaleiro Esqueleto Vermelho 3', false), ('Red Skeleton Knight 4', 'Cavaleiro Esqueleto Vermelho 4', false),
  ('Red Skeleton Knight 5', 'Cavaleiro Esqueleto Vermelho 5', false), ('Red Skeleton Knight 6', 'Cavaleiro Esqueleto Vermelho 6', false),
  ('Red Skeleton Knight 7', 'Cavaleiro Esqueleto Vermelho 7', false), ('Red Skeleton Knight 8', 'Cavaleiro Esqueleto Vermelho 8', false),
  ('Resurrected Gladiator', 'Gladiador Ressuscitado', false), ('Rogue Centurion 1', 'Centurião Renegado 1', false),
  ('Rogue Centurion 2', 'Centurião Renegado 2', false), ('Rogue Centurion 3', 'Centurião Renegado 3', false),
  ('Rogue Centurion 4', 'Centurião Renegado 4', false), ('Rogue Centurion 5', 'Centurião Renegado 5', false),
  ('Rogue Centurion 6', 'Centurião Renegado 6', false), ('Rogue Centurion 7', 'Centurião Renegado 7', false),
  ('Rush Gate', 'Portão do Avanço', false), ('Ruthless Lava Giant', 'Gigante de Lava Impiedoso', false), ('Sapi Queen', 'Rainha Sapi', false),
  ('Satyros', 'Sátiro', false), ('Scout(Hero)', 'Batedor (Herói)', false), ('Sea Worm', 'Verme Marinho', false),
  ('Seed Master', 'Mestre das Sementes', false), ('Seed Researcher', 'Pesquisador de Sementes', false), ('Senior', 'Sênior', false),
  ('Shadow', 'Sombra', false), ('Shadow Knight', 'Cavaleiro das Sombras', false), ('Shadow Look', 'Visão das Sombras', false),
  ('Shadow Master', 'Mestre das Sombras', false), ('Shadow Pawn', 'Peão das Sombras', false), ('Shield', 'Escudo', false),
  ('Silver Valkyrie', 'Valquíria Prateada', false), ('Skeleton Archer', 'Arqueiro Esqueleto', false),
  ('Skeleton Warrior', 'Guerreiro Esqueleto', false), ('Snowman', 'Boneco de Neve', false), ('Soldier', 'Soldado', false),
  ('Soram (Trainee Soldier)', 'Soram (Recruta)', false), ('Spider', 'Aranha', false), ('Spider Eggs 1', 'Ovos de Aranha 1', false),
  ('Spider Eggs 2', 'Ovos de Aranha 2', false), ('Spider Eggs 3', 'Ovos de Aranha 3', false), ('Splinter Wolf', 'Lobo de Espinhos', false),
  ('Star Gate', 'Portão da Estrela', false), ('Statue', 'Estátua', false), ('Statue of Saint', 'Estátua do Santo', false),
  ('Stone Golem', 'Golem de Pedra', false), ('Stone Statue', 'Estátua de Pedra', false), ('Strange Rabbit', 'Coelho Estranho', false),
  ('Terrible Butcher', 'Açougueiro Terrível', false), ('Thunder Lich', 'Liche do Trovão', false), ('Thunder Napin', 'Napin do Trovão', false),
  ('Totem Golem', 'Golem Totem', false), ('Transformed Snowman', 'Boneco de Neve Transformado', false), ('Trap', 'Armadilha', false),
  ('Twin Tale', 'Cauda Dupla', false), ('Valkyrie', 'Valquíria', false), ('Venomous Chain Scorpion', 'Escorpião de Correntes Venenoso', false),
  ('Wandering Merchant Martin', 'Martin, o Mercador Itinerante', false), ('Wandering Merchant Zyro', 'Zyro, o Mercador Itinerante', false),
  ('Weapons Merchant Bolo', 'Bolo, o Mercador de Armas', false), ('Werewolf', 'Lobisomem', false), ('Werewolf Quarrel', 'Lobisomem Besteiro', false),
  ('Werewolf(Hero)', 'Lobisomem (Herói)', false), ('White Wizard', 'Mago Branco', false), ('Witch Queen', 'Rainha Bruxa', false),
  ('Wolf Altar1', 'Altar do Lobo 1', false), ('Wolf Altar2', 'Altar do Lobo 2', false), ('Wolf Altar3', 'Altar do Lobo 3', false),
  ('Wolf Altar4', 'Altar do Lobo 4', false), ('Wolf Altar5', 'Altar do Lobo 5', false), ('Wolf Status', 'Estátua do Lobo', false),
  ('Worm', 'Verme', false), ('Yeti', 'Ieti', false), ('Zombie Fighter', 'Lutador Zumbi', false);
update config."CharacterClass" a set "Name" = "Name" || '||pt=' || portugues
  from traducao where split_part("Name", '||', 1) = ingles and "Name" not like '%||pt=%';
update config."MonsterDefinition" a set "Designation" = "Designation" || '||pt=' || portugues
  from (select distinct on (ingles) * from traducao) t where split_part("Designation", '||', 1) = ingles and "Designation" not like '%||pt=%';
update config."MiniGameSpawnWave" a set "Message" = "Message" || '||pt=' || portugues
  from traducao where split_part("Message", '||', 1) = ingles and "Message" not like '%||pt=%';
update config."MiniGameChangeEvent" a set "Message" = "Message" || '||pt=' || portugues
  from traducao where split_part("Message", '||', 1) = ingles and "Message" not like '%||pt=%';
-- Os avisos dos eventos ficam em um JSON: troca só o texto inteiro, entre aspas, ainda sem tradução.
do $$ declare t record; begin
  for t in select to_json(ingles)::text de, to_json(ingles || '||pt=' || portugues)::text para from traducao where frase loop
    update config."PlugInConfiguration" set "CustomConfiguration" = replace("CustomConfiguration", t.de, t.para)
      where position(t.de in "CustomConfiguration") > 0;
  end loop;
end $$;

-- 2f. O VIP. Quem guarda é o OpenMU, na conta (atributo "Is VIP" com validade). Fica aqui porque o mercado.sql e o baus.sql perguntam.
create schema if not exists vip;
revoke all on schema vip from public;
create or replace function vip.ativo(c uuid) returns boolean language sql stable set search_path = pg_catalog as $$
  select exists (select from data."AccountAttributeGrant" g where g."AccountId" = c and g."AttributeId" = '195474d6-59a2-4033-9c30-8628ecc0097e'
    and g."Value" >= 1 and (g."ValidUntil" is null or g."ValidUntil" > now())) $$;
revoke all on function vip.ativo(uuid) from public;
-- Quem teve o prazo mudado pelo site. O jogo olha aqui para atualizar quem está online (publico/jogo/trava/Vip.cs).
create table if not exists vip.mudou (conta uuid primary key references data."Account" ("Id") on delete cascade, quando timestamptz not null);
-- Soma dias ao VIP da conta, ou tira, com número negativo. Conta do fim do prazo atual, ou de agora se já venceu, e leva junto a XP a mais,
-- como o Estender do Vip.cs (0,25 é o XpAMais de lá).
create or replace function vip.somar(c uuid, dias int) returns void language plpgsql set search_path = pg_catalog as $$
declare fim timestamptz; g record; begin
  perform pg_advisory_xact_lock(hashtextextended('vip' || c::text, 0));
  select max("ValidUntil") into fim from data."AccountAttributeGrant" where "AccountId" = c and "AttributeId" = '195474d6-59a2-4033-9c30-8628ecc0097e';
  if fim is null and dias < 0 then return; end if;
  fim := case when dias > 0 then greatest(fim, now()) else fim end + make_interval(days => dias);
  for g in select * from (values ('195474d6-59a2-4033-9c30-8628ecc0097e'::uuid, 1::real), ('d48a9d05-533a-4556-9fc3-f71c8bec4b8e', 0.25)) x(atributo, valor) loop
    update data."AccountAttributeGrant" set "Value" = g.valor, "ValidUntil" = fim where "Id" =
      (select "Id" from data."AccountAttributeGrant" where "AccountId" = c and "AttributeId" = g.atributo and "ValidUntil" is not null order by "ValidUntil" desc limit 1);
    if not found then
      insert into data."AccountAttributeGrant" ("Id", "AttributeId", "AccountId", "Value", "ValidUntil") values (gen_random_uuid(), g.atributo, c, g.valor, fim);
    end if;
  end loop;
  insert into vip.mudou values (c, clock_timestamp()) on conflict (conta) do update set quando = excluded.quando;
end $$;
revoke all on function vip.somar(uuid, int) from public;

-- 3. Chave da API usada pelo site para criar conta e trocar senha. Só o hash fica no banco.
insert into admin."ApiKey" ("Id", "Name", "KeyHash", "KeyPrefix", "Roles", "IsDisabled", "CreatedAt")
values ('5b0f2c1e-6a51-4f0e-9d53-0c5a5e0a5171', 'mu-online-site', encode(sha256(convert_to(:'chave_api', 'UTF8')), 'base64'),
        left(:'chave_api', 12), 'Operator', false, now())
on conflict ("Id") do update set "KeyHash" = excluded."KeyHash", "KeyPrefix" = excluded."KeyPrefix",
  "Roles" = excluded."Roles", "IsDisabled" = false;

-- 4. Usuário de banco do site: só enxerga o esquema "site", nunca as tabelas nem os hashes de senha.
create extension if not exists pgcrypto schema public;
select 'create role site login' where not exists (select from pg_roles where rolname = 'site') \gexec
alter role site with password :'senha_site' connection limit 20;
alter role site set statement_timeout = '5s';
create schema if not exists site;
grant usage on schema site to site;
-- Uma linha por preparo que mudou alguma coisa: a soma dos arquivos (rotina.sh) e se o jogo precisa ler o banco de novo (Reinicio.cs).
create table if not exists site.preparo (quando timestamptz primary key default clock_timestamp(), soma text not null, reiniciar boolean not null);

create or replace view site.personagens_todos as
select a."LoginName" usuario, c."Name" nome, split_part(cc."Name", '||', 1) classe,
  coalesce(max(s."Value") filter (where s."DefinitionId" = '560931ad-0901-4342-b7f4-fd2e2fcc0563'), 1)::int nivel,
  coalesce(max(s."Value") filter (where s."DefinitionId" = '70cd8c10-391a-4c51-9aa4-a854600e3a9f'), 0)::int master,
  coalesce(max(s."Value") filter (where s."DefinitionId" = '89a891a7-f9f9-4ab5-af36-12056e53a5f7'), 0)::int resets,
  c."PlayerKillCount" pk, split_part(m."Name", '||', 1) mapa, c."Experience" experiencia,
  c."CharacterStatus" situacao, g."Name" guilda
from data."Character" c
join data."Account" a on a."Id" = c."AccountId"
join config."CharacterClass" cc on cc."Id" = c."CharacterClassId"
left join config."GameMapDefinition" m on m."Id" = c."CurrentMapId"
left join data."StatAttribute" s on s."CharacterId" = c."Id"
left join guild."GuildMember" gm on gm."Id" = c."Id"
left join guild."Guild" g on g."Id" = gm."GuildId"
group by a."LoginName", c."Id", cc."Name", m."Name", g."Name";
revoke all on site.personagens_todos from public;

-- Rankings sem game masters e sem o nome da conta.
create or replace view site.ranking as
select nome, classe, nivel, master, resets, pk, guilda, experiencia from site.personagens_todos where situacao = 0;
create or replace view site.guildas as
select g."Name" nome, g."Score" pontos, count(gm."Id")::int membros
from guild."Guild" g left join guild."GuildMember" gm on gm."GuildId" = g."Id" group by g."Id";
create or replace view site.taxas as
select (select "ExperienceRate" from config."GameConfiguration" limit 1) * max("ExperienceRate") experiencia,
  (select "MaximumLevel" from config."GameConfiguration" limit 1)::int nivel_maximo, count(*)::int servidores,
  (select count(*) from data."Account")::int contas,
  string_agg("Description", ' e ' order by "ServerID") nomes
from config."GameServerDefinition";

-- Devolve uma marca que muda quando a senha muda (derruba sessões antigas), ou nulo se a senha não confere.
create or replace function site.marca(u text) returns text language sql stable security definer set search_path = pg_catalog as
$$ select left(encode(sha256(convert_to("PasswordHash", 'UTF8')), 'hex'), 16) from data."Account" where "LoginName" = u and "State" in (0, 1) $$;
create or replace function site.conferir(u text, s text) returns text language sql stable security definer set search_path = pg_catalog as
$$ select site.marca(u) from data."Account" where "LoginName" = u and "PasswordHash" = public.crypt(s, "PasswordHash") $$;
create or replace function site.personagens(u text) returns table (nome text, classe text, nivel int, master int, resets int, pk int, mapa text)
language sql stable security definer set search_path = pg_catalog as
$$ select nome, classe, nivel, master, resets, pk, mapa from site.personagens_todos where usuario = u order by nivel desc, nome $$;
-- O e-mail da conta: o jogador vê e troca em Minha conta, e o site confere a senha antes.
create or replace function site.email(u text) returns text language sql stable security definer set search_path = pg_catalog as
$$ select "EMail" from data."Account" where "LoginName" = u and "State" in (0, 1) $$;
create or replace function site.trocar_email(u text, e text) returns boolean language sql security definer set search_path = pg_catalog as
$$ with t as (update data."Account" set "EMail" = e where "LoginName" = u and "State" in (0, 1) returning 1) select exists (select from t) $$;
-- A marca do link de recuperação muda também com o e-mail: corrigiu um endereço errado, o link que foi para lá morre.
create or replace function site.marca_do_link(u text) returns text language sql stable security definer set search_path = pg_catalog as
$$ select left(encode(sha256(convert_to("PasswordHash" || ' ' || "EMail", 'UTF8')), 'hex'), 16) from data."Account" where "LoginName" = u and "State" in (0, 1) $$;
-- As contas de um e-mail, para a recuperação de senha. As da equipe e as bloqueadas ficam de fora, como em site.marca.
create or replace function site.recuperar(e text) returns table (usuario text, marca text)
language sql stable security definer set search_path = pg_catalog as
$$ select "LoginName", site.marca_do_link("LoginName") from data."Account" where e <> '' and lower(trim("EMail")) = lower(e) and "State" in (0, 1)
   order by "RegistrationDate" desc limit 10 $$;
revoke all on function site.marca(text), site.conferir(text, text), site.personagens(text), site.recuperar(text), site.email(text), site.trocar_email(text, text), site.marca_do_link(text) from public;
grant execute on function site.marca(text), site.conferir(text, text), site.personagens(text), site.recuperar(text), site.email(text), site.trocar_email(text, text), site.marca_do_link(text) to site;
grant select on site.ranking, site.guildas, site.taxas to site;

-- 5. Mensagens do servidor em português. O OpenMU cria toda conta em inglês e não deixa escolher outro idioma na criação.
create or replace function site.conta_em_portugues() returns trigger language plpgsql set search_path = pg_catalog as
$$ begin new."LanguageIsoCode" := 'pt'; return new; end $$;
revoke all on function site.conta_em_portugues() from public;
create or replace trigger conta_em_portugues before insert on data."Account"
  for each row when (new."LanguageIsoCode" = 'en') execute function site.conta_em_portugues();
update data."Account" set "LanguageIsoCode" = 'pt' where "LanguageIsoCode" = 'en';

-- 6. A conta "admin" é da equipe: nasce como GM, e os personagens dela também. O cadastro do site não aceita esse nome, então
--    ela só pode ser criada no painel, por quem tem a senha dele. Assim nenhuma senha passa por aqui.
create or replace function site.conta_da_equipe() returns trigger language plpgsql set search_path = pg_catalog as
$$ begin new."State" := 2; return new; end $$;
create or replace function site.personagem_da_equipe() returns trigger language plpgsql set search_path = pg_catalog as
$$ begin
  if exists (select from data."Account" where "Id" = new."AccountId" and "LoginName" = 'admin' and "State" in (2, 3)) then
    new."CharacterStatus" := 32;
  end if;
  return new;
end $$;
revoke all on function site.conta_da_equipe(), site.personagem_da_equipe() from public;
create or replace trigger conta_da_equipe before insert on data."Account"
  for each row when (new."LoginName" = 'admin') execute function site.conta_da_equipe();
create or replace trigger personagem_da_equipe before insert on data."Character"
  for each row execute function site.personagem_da_equipe();

-- 7. Comandos de admin que o OpenMU traz desligados: /set, /get e os de nível, master, resets, pontos e Zen. Só game master usa.
--    Liga uma vez só: o que for desligado depois no painel fica desligado. Vale na próxima subida do jogo.
create table if not exists site.ajustes_feitos (nome text primary key);
with ligados as (update config."PlugInConfiguration" set "IsActive" = true
  where not exists (select from site.ajustes_feitos where nome = 'comandos-de-admin') and "TypeId" in (
  'd074e8ab-9d6e-49a4-956f-1f4818188af1', 'f8caca47-d486-45ae-814f-c6218ad87652', '4be779c9-e6b6-47f2-bc23-2e71d82a6c1d',
  '9d5c8ffe-ec32-48ac-8b6f-bb361ad184e5', 'e401ca16-7827-495b-9dd0-eabdff39901e', '4ced4bf8-9d91-47f9-82de-51e2646f77c8',
  '47a8644c-b6c5-439e-bab0-c1a7ae72691c', '26acf6a9-346a-49df-8583-ea610f6e3aea', '50ef670a-df7a-4fee-8e42-7c7a18a68941',
  'e4d65354-ccd2-4960-bdca-d4582a57bbcb', '69ac0b9e-1063-448e-abd6-c5837a1e8a4b', '8accf267-f5f3-4003-b4c3-536accb5181d',
  '00aa4f0e-911d-49fe-8d88-114c7496d383', '207f5872-33ab-4764-b67f-95ab7c6313e3') returning 1)
insert into site.ajustes_feitos select 'comandos-de-admin' where exists (select from ligados);

-- 8. Três talentos de mestre que o OpenMU 0.10.1 traz com a conta errada. Só mexe no que está de fábrica: o que for mudado no
--    painel fica. O número mostrado no jogo (DisplayValueFormula) não muda. Vale na próxima subida do jogo.
--    Reforço: Inferno vinha com alcance 0 (só a casa do personagem); o Inferno normal alcança 4.
update config."Skill" set "Range" = 4 where "Number" in (381, 486) and "Range" = 0;
--    SD, HP e Mana por Monstro Morto: a dica original diz "máximo dividido por x", mas o servidor multiplicava por x.
update config."MasterSkillDefinition" m set "ValueFormula" = '1 / (' || m."ValueFormula" || ')'
  from config."Skill" s where s."MasterDefinitionId" = m."Id" and s."Number" in (358, 359, 362, 605, 606, 608)
    and m."ValueFormula" = m."DisplayValueFormula";
--    Menos Desgaste (3): o valor é porcentagem, mas multiplicava a duração do mascote por 12 a 90. As partes 1 e 2 já dividem por 100.
update config."MasterSkillDefinition" m set "ValueFormula" = '1 + (' || m."ValueFormula" || ') / 100'
  from config."Skill" s where s."MasterDefinitionId" = m."Id" and s."Number" in (312, 590)
    and m."ValueFormula" = m."DisplayValueFormula";

-- 9. Maçã: de fábrica cura 50 menos o nível do personagem, então não serve para nada do nível 50 em diante. Passa a curar também 8% da
--    vida máxima, sempre abaixo da Pequena Poção de Cura (10%). Só mexe no que está de fábrica: o que for mudado no painel fica.
--    Vale na próxima subida do jogo. Mudou aqui? Mude a dica em launcher/textos/consumiveis.json.
update config."PlugInConfiguration" set "CustomConfiguration" = regexp_replace("CustomConfiguration", '"TotalRecoverPercentage": 0(\.0)?,', '"TotalRecoverPercentage": 8,')
  where "TypeId" = '58518298-42bc-48d1-ab07-17a9d83a2103' and "CustomConfiguration" ~ '"TotalRecoverPercentage": 0(\.0)?,';
