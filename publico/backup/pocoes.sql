-- Poções: à venda em toda cidade com NPC e pilha de até 255. Roda junto com o preparo.sql, na mesma transação.
-- Entra uma vez só, marcado em preparo.aplicado: o que for mudado ou apagado depois no painel fica.
-- Vale na próxima subida do jogo.
--
-- Quem já vendia: Amy em Lorencia, Noria e Lost Tower; Lala em Noria; Izabel em Devias; Silvia em Elveland; Pamela e Angela no
-- Vale de Loren; Christine no Mercado de Loren; Leina em Karutan; Layla em Kalima 1 a 7.
-- Quem passa a vender: Hanzo em Crywolf (e em Lorencia, porque a loja é a mesma) e uma Amy nova na Arena, em Atlans, em Aida,
-- em Kanturu (Relíquias) e em Vulcanus, onde não havia nenhum vendedor.
create schema if not exists preparo;
create table if not exists preparo.aplicado (lote text primary key, quando timestamptz not null default now());

select not exists (select from preparo.aplicado where lote = 'pocoes-1') as falta_pocoes \gset
\if :falta_pocoes

do $$ begin
  if (select count(*) from config."GameMapDefinition" where "Number" in (6, 7, 33, 38, 63)) < 5
      or (select count(*) from config."MonsterDefinition" where "Number" in (251, 253) and "MerchantStoreId" is not null) < 2 then
    raise exception 'pocoes: falta um mapa, o Hanzo ou a Amy no banco';
  end if;
end $$;

-- Pilha: no OpenMU a durabilidade de um item que não se veste é a quantidade, e a da definição é o máximo. 255 é o teto do pacote.
-- Vida, mana, maçã, antídoto, poções de cerco (7), de escudo (35 a 37) e complexas (38 a 40). O preço já é por unidade.
update config."ItemDefinition" set "Durability" = 255
  where "Group" = 14 and ("Number" between 0 and 8 or "Number" between 35 and 40) and "Durability" < 255;

-- Hanzo: as poções da Amy (as três primeiras linhas da loja dela) nas três últimas linhas da loja dele, que estavam vazias.
insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
select ('f3e41701-0001-4000-8000-' || lpad(i."ItemSlot"::text, 12, '0'))::uuid, hanzo."MerchantStoreId", i."DefinitionId", i."ItemSlot" + 96,
  i."Durability", i."Level", false, 0, 0
from config."MonsterDefinition" amy
join data."Item" i on i."ItemStorageId" = amy."MerchantStoreId" and i."ItemSlot" < 24
join config."ItemDefinition" d on d."Id" = i."DefinitionId" and d."Group" = 14 and d."Number" <= 8
join config."MonsterDefinition" hanzo on hanzo."Number" = 251
where amy."Number" = 253
  and not exists (select from data."Item" o where o."ItemStorageId" = hanzo."MerchantStoreId" and o."ItemSlot" = i."ItemSlot" + 96);

-- Amy, parada perto da chegada de cada mapa.
insert into config."MonsterSpawnArea" ("Id", "MonsterDefinitionId", "GameMapId", "X1", "Y1", "X2", "Y2", "Direction", "Quantity", "SpawnTrigger", "WaveNumber")
select ('f3e41701-0002-4000-8000-' || lpad(p.mapa::text, 12, '0'))::uuid, amy."Id", m."Id", p.x, p.y, p.x, p.y, 3, 1, 0, 0
from (values
  (6, 98, 114),  -- Arena
  (7, 27, 17),   -- Atlans
  (33, 88, 9),   -- Aida
  (38, 75, 101), -- Kanturu, Relíquias
  (63, 119, 131) -- Vulcanus
) p(mapa, x, y)
join config."GameMapDefinition" m on m."Number" = p.mapa
join config."MonsterDefinition" amy on amy."Number" = 253;

insert into preparo.aplicado (lote) values ('pocoes-1');
\endif

-- Pacotes: todo NPC vende as poções em pacote de 255, e não mais avulsas ou de 3 em 3. A exceção é a Poção Grande de Vida, que
-- tem também o pacote de 3: a combinação da Poção Pequena de Escudo pede exatamente 3, e o jogo não separa pilhas.
-- Só mexe nas quantidades de fábrica (1 e 3), para não desfazer mudanças do painel. Também entra uma vez só.
select not exists (select from preparo.aplicado where lote = 'pocoes-2') as falta_pacotes \gset
\if :falta_pacotes

create temp table pocao_a_venda on commit drop as
  select i."Id" id, i."Durability" qtd, d."Number" = 3 and i."Level" = 0 as da_combinacao
  from data."Item" i join config."ItemDefinition" d on d."Id" = i."DefinitionId" and d."Group" = 14 and d."Number" <= 8
  where i."ItemStorageId" in (select "MerchantStoreId" from config."MonsterDefinition" where "MerchantStoreId" is not null);

delete from data."Item" where "Id" in (select id from pocao_a_venda where qtd = 3 and not da_combinacao);
update data."Item" set "Durability" = 255 where "Id" in (select id from pocao_a_venda where qtd = 1);

insert into preparo.aplicado (lote) values ('pocoes-2');
\endif
