-- Cenário "caça": espalha os bots por pontos de monstros em Dungeon, Lost Tower, Atlans, Tarkan e Aida.
with pontos as (
  select row_number() over (order by md5(s."Id"::text)) r, m."Id" mapa, s."X1" x, s."Y1" y
  from config."MonsterSpawnArea" s
  join config."GameMapDefinition" m on m."Id" = s."GameMapId"
  join config."MonsterDefinition" d on d."Id" = s."MonsterDefinitionId"
  where d."ObjectKind" = 0 and s."X1" = s."X2" and s."Y1" = s."Y2" and m."Number" in (1, 4, 7, 8, 33))
update data."Character" c set "CurrentMapId" = p.mapa, "PositionX" = p.x, "PositionY" = p.y
from pontos p where c."Name" ~ '^b[0-9]{4}$' and p.r = substr(c."Name", 2)::int;
