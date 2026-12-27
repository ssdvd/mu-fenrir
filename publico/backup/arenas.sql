-- Arenas de Lorencia: a primeira sala do duelo passa para a arena azul, na ilha ao lado da ponte sul. As outras três continuam na Arena de
-- Duelo. A dourada, do outro lado, é livre e não passa por aqui. Roda junto com o preparo.sql. As portas entram uma vez só: o que for mudado
-- depois no painel fica. O chão é aberto por publico/jogo/trava/ArenasDeX1.cs, e o desenho é de launcher/arenas.py. Vale na próxima subida do jogo.
create schema if not exists preparo;
create table if not exists preparo.aplicado (lote text primary key, quando timestamptz not null default now());

select not exists (select from preparo.aplicado where lote = 'arenas-x1') as faltam_arenas \gset
\if :faltam_arenas
do $$ begin
  if (select count(*) from config."DuelArea" where "Index" = 0) <> 1 or (select count(*) from config."GameMapDefinition" where "Number" = 0 and "Discriminator" = 0) <> 1 then
    raise exception 'arenas: falta a sala do duelo ou Lorencia no banco';
  end if;
end $$;
-- Um de cada lado da ilha, e quem assiste, na ponte.
insert into config."ExitGate" ("Id", "MapId", "X1", "Y1", "X2", "Y2", "Direction", "IsSpawnGate")
select ('f3e41701-0005-4000-8000-' || lpad(p.n::text, 12, '0'))::uuid, m."Id", p.x1, p.y1, p.x2, p.y2, 0, false
from (values (1, 159, 116, 159, 117), (2, 166, 116, 166, 117), (3, 159, 125, 166, 127)) p(n, x1, y1, x2, y2)
join config."GameMapDefinition" m on m."Number" = 0 and m."Discriminator" = 0;
update config."DuelArea" set
  "FirstPlayerGateId" = 'f3e41701-0005-4000-8000-000000000001',
  "SecondPlayerGateId" = 'f3e41701-0005-4000-8000-000000000002',
  "SpectatorsGateId" = 'f3e41701-0005-4000-8000-000000000003'
where "Index" = 0;
insert into preparo.aplicado (lote) values ('arenas-x1');
\endif

-- O Mestre das Arenas, na ponte sul (publico/jogo/trava/MestreDasArenas.cs). É o monstro 378, que o jogo não usava; no cliente, a aparência dele
-- vem do Monsters.json (npcs_novos() em launcher/gerar-pacote.py).
select not exists (select from preparo.aplicado where lote = 'mestre-das-arenas') as falta_mestre \gset
\if :falta_mestre
do $$ begin
  if not exists (select from config."MonsterDefinition" where "Number" = 378 and "NpcWindow" = 0) then
    raise exception 'arenas: falta o monstro 378 no banco';
  end if;
end $$;
update config."MonsterDefinition" set "Designation" = 'Mestre das Arenas' where "Number" = 378;
insert into config."MonsterSpawnArea" ("Id", "MonsterDefinitionId", "GameMapId", "X1", "Y1", "X2", "Y2", "Direction", "Quantity", "SpawnTrigger", "WaveNumber")
select 'f3e41701-0006-4000-8000-000000000001', n."Id", m."Id", 158, 128, 158, 128, 2, 1, 0, 0
from config."GameMapDefinition" m, config."MonsterDefinition" n where m."Number" = 0 and m."Discriminator" = 0 and n."Number" = 378;
insert into preparo.aplicado (lote) values ('mestre-das-arenas');
\endif

-- A resposta original do duelo cancela a luta quando os dois já estão em Lorencia. Desligada, entra a de ArenasDeX1.cs.
update config."PlugInConfiguration" set "IsActive" = false where "TypeId" = 'c2a7fd08-3f93-467e-ae8b-13f97b7f7888' and "IsActive";

-- Os bonecos de treino, na arena de treino, ao lado da ponte norte (publico/jogo/trava/BonecoDeTreino.cs). O monstro 700 é só nosso: do tipo
-- destrutível, como o portão do Blood Castle, que não anda nem ataca. No cliente, o nome e a aparência vêm de BONECO, em launcher/gerar-pacote.py.
select not exists (select from preparo.aplicado where lote = 'boneco-de-treino') as falta_boneco \gset
\if :falta_boneco
do $$ begin
  if exists (select from config."MonsterDefinition" where "Number" = 700) or (select count(*) from config."MonsterDefinition" where "Number" = 131 and "ObjectKind" = 7) <> 1 then
    raise exception 'arenas: o monstro 700 já existe ou o portão do Blood Castle mudou';
  end if;
end $$;
insert into config."MonsterDefinition" ("Id", "GameConfigurationId", "Number", "Designation", "MoveRange", "AttackRange", "ViewRange", "MoveDelay", "AttackDelay", "RespawnDelay",
  "Attribute", "NumberOfMaximumItemDrops", "NpcWindow", "ObjectKind", "IntroducedIn", "IsActive")
select 'f3e41701-0007-4000-8000-000000000700', "GameConfigurationId", 700, 'Boneco de Treino', 0, 0, 0, '0', '0', '3 seconds', 0, 0, 0, "ObjectKind", "IntroducedIn", true
from config."MonsterDefinition" where "Number" = 131;
insert into config."MonsterAttribute" ("Id", "AttributeDefinitionId", "MonsterDefinitionId", "Value")
select 'f3e41701-0008-4000-8000-000000000700', a."AttributeDefinitionId", 'f3e41701-0007-4000-8000-000000000700', 2000000000
from config."MonsterAttribute" a join config."MonsterDefinition" m on m."Id" = a."MonsterDefinitionId" where m."Number" = 131; -- o portão só tem a vida
insert into config."MonsterSpawnArea" ("Id", "MonsterDefinitionId", "GameMapId", "X1", "Y1", "X2", "Y2", "Direction", "Quantity", "SpawnTrigger", "WaveNumber")
select ('f3e41701-0009-4000-8000-' || lpad((x * 1000 + y)::text, 12, '0'))::uuid, 'f3e41701-0007-4000-8000-000000000700', m."Id", x, y, x, y, 3, 1, 0, 0
from config."GameMapDefinition" m, unnest(array[141, 145]) x, unnest(array[155, 159]) y where m."Number" = 0 and m."Discriminator" = 0;
insert into preparo.aplicado (lote) values ('boneco-de-treino');
\endif
