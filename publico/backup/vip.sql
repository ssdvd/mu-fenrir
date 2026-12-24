-- VIP, bônus inicial, chances da máquina do caos e os NPCs de reset e de PK. Roda junto com o preparo.sql, na mesma transação, depois do
-- pocoes.sql, que cria preparo.aplicado. O que mexe no que o painel edita entra uma vez só. Vale na próxima subida do jogo.
set client_min_messages = warning;

-- 1. Horas de MU Helper usadas no dia, por conta (publico/jogo/trava/HorasDoHelper.cs). O VIP em si é do OpenMU: data."AccountAttributeGrant".
create table if not exists vip.helper (
  conta uuid primary key references data."Account" ("Id") on delete cascade, dia date not null, segundos int not null check (segundos >= 0));
-- Abaixo de que porcentagem de vida ou de mana o VIP bebe poção sozinho (PocaoAutomatica.cs). Sem linha, vale 50; 0 é desligado.
create table if not exists vip.pocao (conta uuid primary key references data."Account" ("Id") on delete cascade, limite int not null check (limite between 0 and 90));

-- 2. O atributo com os pontos que o personagem tem além da tabela de resets (publico/jogo/trava/Reset.cs). O jogo cria a linha de cada
--    personagem na primeira entrada dele, junto com o bônus: ninguém recebe duas vezes, e nenhuma conta é mudada por aqui.
insert into config."AttributeDefinition" ("Id", "GameConfigurationId", "Designation", "Description")
select '7c0c1e52-54d3-4c0b-9e9e-4d5552505045', "Id", 'Pontos a mais no reset', 'Bônus inicial e pontos do VIP, devolvidos a cada reset.'
  from config."GameConfiguration" limit 1
on conflict ("Id") do nothing;

-- 3. Chances da máquina do caos para o jogador normal. Do +10 ao +15 é uma escada, 50, 45, 40, 30, 25 e 20: a sorte soma 10 e mais nada muda
--    (o excelente, o conjunto antigo, o encaixe e a opção de guardião tiravam pontos). As outras têm 10 a menos que as de fábrica. O que o
--    VIP soma está em MaquinaDoCaos.cs, e o que a janela do jogo mostra, no gerar-pacote.py (CHANCES e APRIMORAR): os três andam juntos.
--    "teto" é para as asas, em que a chance cresce com o valor dos itens. Só muda o que ainda está de fábrica.
select not exists (select from preparo.aplicado where lote = 'chances-1') as faltam_chances \gset
\if :faltam_chances
create temp table chance (numero int, npc int, teto boolean, de int, para int) on commit drop;
insert into chance values
  (3, 238, false, 60, 50), (4, 238, false, 60, 45), (22, 238, false, 55, 40), (23, 238, false, 55, 30), (49, 238, false, 50, 25), (50, 238, false, 50, 20), -- +10 a +15
  (5, 238, false, 70, 60), (6, 238, false, 90, 80),                              -- Dinorant e frutas
  (25, 238, false, 70, 60), (26, 238, false, 50, 40), (27, 238, false, 30, 20),  -- Fenrir, etapas 1 a 3
  (7, 238, true, 90, 80), (24, 238, true, 90, 80), (38, 238, true, 60, 50), (39, 238, true, 40, 30), -- asas nível 2, capa e asas nível 3
  (13, 226, false, 60, 50), (14, 226, false, 60, 50);                            -- cavalo e corvo
do $$ declare n int; begin
  update config."SimpleCraftingSettings" s
    set "SuccessPercent" = case when c.teto then s."SuccessPercent" else c.para end, "MaximumSuccessPercent" = case when c.teto then c.para else s."MaximumSuccessPercent" end
    from chance c join config."MonsterDefinition" m on m."Number" = c.npc join config."ItemCrafting" i on i."MonsterDefinitionId" = m."Id" and i."Number" = c.numero
    where s."Id" = i."SimpleCraftingSettingsId" and case when c.teto then s."MaximumSuccessPercent" else s."SuccessPercent" end = c.de;
  get diagnostics n = row_count;
  if n = 0 then raise exception 'vip: o jogo ainda não criou as combinações'; end if;
end $$;
update config."SimpleCraftingSettings" s set "SuccessPercentageAdditionForLuck" = 10, "SuccessPercentageAdditionForExcellentItem" = 0,
    "SuccessPercentageAdditionForAncientItem" = 0, "SuccessPercentageAdditionForSocketItem" = 0, "SuccessPercentageAdditionForGuardianItem" = 0
  from config."ItemCrafting" i join config."MonsterDefinition" m on m."Id" = i."MonsterDefinitionId" and m."Number" = 238
  where s."Id" = i."SimpleCraftingSettingsId" and i."Number" in (3, 4, 22, 23, 49, 50);
insert into preparo.aplicado (lote) values ('chances-1');
\endif

-- 4. Leo, do reset, também em Devias, Noria e Elvenland, e o Confessor, que limpa PK por Zen (publico/jogo/trava/Confessor.cs), nas quatro
--    cidades. O Confessor é o monstro 372, que o jogo não usava; no cliente, a aparência dele e o Leo fora de Lorencia vêm do
--    Monsters.json (npcs_novos() em launcher/gerar-pacote.py).
select not exists (select from preparo.aplicado where lote = 'npcs-de-reset-e-pk') as faltam_npcs \gset
\if :faltam_npcs
do $$ begin
  if (select count(*) from config."GameMapDefinition" where "Number" in (0, 2, 3, 51)) < 4 or (select count(*) from config."MonsterDefinition" where "Number" in (371, 372)) < 2 then
    raise exception 'vip: falta uma cidade, o Leo ou o monstro 372 no banco';
  end if;
end $$;
update config."MonsterDefinition" set "Designation" = 'Confessor' where "Number" = 372;
insert into config."MonsterSpawnArea" ("Id", "MonsterDefinitionId", "GameMapId", "X1", "Y1", "X2", "Y2", "Direction", "Quantity", "SpawnTrigger", "WaveNumber")
select ('f3e41701-0004-4000-8000-' || lpad((p.npc * 1000 + p.mapa)::text, 12, '0'))::uuid, n."Id", m."Id", p.x, p.y, p.x, p.y, 3, 1, 0, 0
from (values
  (372, 0, 133, 126),                      -- Lorencia, ao lado do Leo que já existe
  (371, 2, 214, 58), (372, 2, 218, 58),    -- Devias
  (371, 3, 176, 103), (372, 3, 170, 104),  -- Noria
  (371, 51, 48, 222), (372, 51, 52, 222)   -- Elvenland
) p(npc, mapa, x, y)
join config."GameMapDefinition" m on m."Number" = p.mapa and m."Discriminator" = 0
join config."MonsterDefinition" n on n."Number" = p.npc;
insert into preparo.aplicado (lote) values ('npcs-de-reset-e-pk');
\endif

-- 5. O Odin é só para VIP. O OpenMU confere no login, depois da senha, e deixa a equipe entrar (SoParaVip.cs cuida de quem perde o VIP lá).
select not exists (select from preparo.aplicado where lote = 'odin-vip') as falta_odin \gset
\if :falta_odin
do $$ begin
  if not exists (select from config."GameServerDefinition" where "ServerID" = 0 and "Description" = 'Odin') then raise exception 'vip: falta o Odin'; end if;
end $$;
insert into config."AttributeRequirement" ("Id", "AttributeId", "GameServerDefinitionId", "MinimumValue")
select 'f3e41701-0005-4000-8000-000000000000', '195474d6-59a2-4033-9c30-8628ecc0097e', "Id", 1 from config."GameServerDefinition" where "ServerID" = 0;
insert into preparo.aplicado (lote) values ('odin-vip');
\endif
