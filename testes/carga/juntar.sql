-- Cenário "praça": todos os bots na mesma área do centro de Lorencia.
update data."Character" c set "CurrentMapId" = m."Id",
  "PositionX" = 136 + substr(c."Name", 2)::int % 12, "PositionY" = 120 + substr(c."Name", 2)::int / 12 % 12
from config."GameMapDefinition" m where m."Number" = 0 and c."Name" ~ '^b[0-9]{4}$';
