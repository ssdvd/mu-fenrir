-- Arenas de Lorencia: as duas primeiras salas do duelo passam para as ilhas do fosso, ao lado da ponte sul. As outras duas continuam na
-- Arena de Duelo. Roda junto com o preparo.sql. As portas entram uma vez só: o que for mudado depois no painel fica. O chão é aberto por
-- publico/jogo/trava/ArenasDeX1.cs, e o desenho é de launcher/arenas.py. Vale na próxima subida do jogo.
create schema if not exists preparo;
create table if not exists preparo.aplicado (lote text primary key, quando timestamptz not null default now());

select not exists (select from preparo.aplicado where lote = 'arenas-x1') as faltam_arenas \gset
\if :faltam_arenas
do $$ begin
  if (select count(*) from config."DuelArea" where "Index" in (0, 1)) <> 2 or (select count(*) from config."GameMapDefinition" where "Number" = 0 and "Discriminator" = 0) <> 1 then
    raise exception 'arenas: faltam as salas do duelo ou Lorencia no banco';
  end if;
end $$;
-- Um de cada lado da ilha, e quem assiste, na ponte.
insert into config."ExitGate" ("Id", "MapId", "X1", "Y1", "X2", "Y2", "Direction", "IsSpawnGate")
select ('f3e41701-0005-4000-8000-' || lpad(p.n::text, 12, '0'))::uuid, m."Id", p.x1, p.y1, p.x2, p.y2, 0, false
from (values (1, 159, 116, 159, 117), (2, 166, 116, 166, 117), (3, 159, 125, 166, 127),
             (11, 159, 137, 159, 138), (12, 166, 137, 166, 138), (13, 159, 125, 166, 127)) p(n, x1, y1, x2, y2)
join config."GameMapDefinition" m on m."Number" = 0 and m."Discriminator" = 0;
update config."DuelArea" set
  "FirstPlayerGateId" = ('f3e41701-0005-4000-8000-' || lpad(("Index" * 10 + 1)::text, 12, '0'))::uuid,
  "SecondPlayerGateId" = ('f3e41701-0005-4000-8000-' || lpad(("Index" * 10 + 2)::text, 12, '0'))::uuid,
  "SpectatorsGateId" = ('f3e41701-0005-4000-8000-' || lpad(("Index" * 10 + 3)::text, 12, '0'))::uuid
where "Index" in (0, 1);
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
