-- Deixa a conta de equipe com um personagem completo de cada classe pedida. Rodar com a conta FORA do jogo e depois de um pg_dump:
--   docker exec -i <banco> psql -U postgres -d openmu -v ON_ERROR_STOP=1 -v conta=admin -v classes=7,3,11,13,17 < personagens-admin.sql
-- Classes: 7 Cavaleiro, 3 Mago, 11 Elfa, 13 Gladiador, 17 Lorde das Trevas. O jogo aceita 5 personagens por conta.
-- Personagem da mesma linhagem que já existe na conta é evoluído e mantém nome e itens: o que vestia vai para o inventário.
begin;
select set_config('fenrir.conta', :'conta', true), set_config('fenrir.classes', :'classes', true);

-- Casa livre no inventário (8 colunas; 8 linhas e depois 4 blocos de 4) para um item de l x a.
create function pg_temp.casa(dep uuid, l int, a int) returns int language plpgsql as $$
declare c int; begin
  for bloco in 0..4 loop
    for lin in 0..(case when bloco = 0 then 8 else 4 end) - a loop
      for col in 0..8 - l loop
        c := (case when bloco = 0 then 12 else 44 + 32 * bloco end) + lin * 8 + col;
        if not exists (
          select from data."Item" i join config."ItemDefinition" d on d."Id" = i."DefinitionId"
          where i."ItemStorageId" = dep and i."ItemSlot" >= 12
            and (i."ItemSlot" - 12) % 8 < col + l and (i."ItemSlot" - 12) % 8 + d."Width" > col
            and (i."ItemSlot" - 12) / 8 < (c - 12) / 8 + a and (i."ItemSlot" - 12) / 8 + d."Height" > (c - 12) / 8) then
          return c;
        end if;
      end loop;
    end loop;
  end loop;
  raise exception 'inventário cheio';
end $$;

-- Cria o item com tudo: nível, sorte, opção máxima, excelentes, harmonia, 380 e asa. Casa nula: a primeira livre no inventário.
create function pg_temp.dar(dep uuid, casa int, grupo int, numero int, nivel int) returns void language plpgsql as $$
declare d config."ItemDefinition"; novo uuid := gen_random_uuid(); begin
  select * into strict d from config."ItemDefinition" where "Group" = grupo and "Number" = numero;
  insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
  values (novo, dep, d."Id", coalesce(casa, pg_temp.casa(dep, d."Width", d."Height")), d."Durability",
    least(nivel, d."MaximumItemLevel"), d."SkillId" is not null, d."MaximumSockets",
    case when d."PetExperienceFormula" is null then 0 else 100 * nivel ^ 3 * (nivel + 10) end);
  insert into data."ItemOptionLink" ("Id", "ItemOptionId", "ItemId", "Level", "Index")
  select gen_random_uuid(), o."Id", novo, case t when 'Jewel of Harmony Option' then 13 when 'Option' then nivel_max else 0 end, 0
  from (
    select o."Id", o."Number", split_part(t."Name", '||', 1) t, split_part(od."Name", '||', 1) def,
      (select max(l."Level") from config."ItemOptionOfLevel" l where l."IncreasableItemOptionId" = o."Id") nivel_max,
      row_number() over (partition by od."Id", t."Id" order by o."Number") ordem
    from config."ItemDefinitionItemOptionDefinition" x
    join config."ItemOptionDefinition" od on od."Id" = x."ItemOptionDefinitionId"
    join config."IncreasableItemOption" o on o."ItemOptionDefinitionId" = od."Id"
    join config."ItemOptionType" t on t."Id" = o."OptionTypeId"
    where x."ItemDefinitionId" = d."Id" and nivel > 0) o
  where t in ('Excellent Option', 'Wing Option', 'Guardian Option', 'Dark Horse Option')
    -- Fenrir: o nível pedido é a cor (1 preto, 2 azul, 3 vermelho, que não tem opção, 4 dourado).
    or t like '%Fenrir Option' and "Number" = nivel
    or t like 'Luck%' or t = 'Option' and ordem = 1
    -- Harmonia: ataque com habilidade nas armas e redução de dano nas defesas.
    or t = 'Jewel of Harmony Option' and "Number" = case when def like '%Wizardry%' then 4 else 7 end;
  -- Durabilidade cheia: a base mais o que o nível e as opções excelentes acrescentam (GetMaximumDurabilityOfOnePiece do OpenMU).
  update data."Item" i set "Durability" = least(255, d."Durability" + case i."Level" when 15 then 47 when 4 then 4 else 0 end
      + case when exists (select from data."ItemOptionLink" l join config."IncreasableItemOption" o on o."Id" = l."ItemOptionId"
          join config."ItemOptionType" t on t."Id" = o."OptionTypeId" where l."ItemId" = novo and t."Name" like 'Excellent Option%') then 15 else 0 end)
    where i."Id" = novo and grupo < 14;
end $$;

do $$
declare
  conta uuid; classe int; k config."CharacterClass"; p data."Character"; dep uuid; i record; vaga int; linhagem uuid[];
  -- casa, grupo, número, nível. Casas: 0 e 1 mãos, 2 a 6 conjunto, 7 asa, 8 montaria, 9 colar, 10 e 11 anéis.
  armas jsonb := '{"7": [[0,0,22,15],[1,0,22,15]], "3": [[0,5,12,15],[1,6,15,15]], "11": [[1,4,21,15],[0,4,15,3]],
    "13": [[0,0,23,15],[null,5,33,15]], "17": [[0,2,14,15],[1,13,5,50]]}';
  conjuntos jsonb := '{"7": 29, "3": 30, "11": 31, "13": 32, "17": 33}';
  asas jsonb := '{"7": 36, "3": 37, "11": 38, "13": 39, "17": 40}';
  nomes jsonb := '{"7": "Cav", "3": "Mago", "11": "Elfa", "13": "Glad", "17": "Lorde"}';
begin
  select "Id" into strict conta from data."Account" where "LoginName" = current_setting('fenrir.conta') and "State" in (2, 3);
  foreach classe in array string_to_array(current_setting('fenrir.classes'), ',')::int[] loop
    select * into strict k from config."CharacterClass" where "Number" = classe;
    with recursive l as (select k."Id" id union select c."Id" from config."CharacterClass" c join l on c."NextGenerationClassId" = l.id)
      select array_agg(id) into linhagem from l;
    select * into p from data."Character" where "AccountId" = conta and "CharacterClassId" = any(linhagem) order by "CharacterSlot" limit 1;
    if p."Id" is null then
      select s into vaga from generate_series(0, 4) s
        where not exists (select from data."Character" where "AccountId" = conta and "CharacterSlot" = s) order by s limit 1;
      if vaga is null then raise exception 'a conta já tem 5 personagens'; end if;
      dep := gen_random_uuid();
      p."Id" := gen_random_uuid();
      insert into data."ItemStorage" ("Id", "Money") values (dep, 0);
      insert into data."Character" ("Id", "CharacterClassId", "CurrentMapId", "InventoryId", "AccountId", "Name", "CharacterSlot", "CreateDate",
        "Experience", "MasterExperience", "LevelUpPoints", "MasterLevelUpPoints", "PositionX", "PositionY", "PlayerKillCount",
        "StateRemainingSeconds", "State", "CharacterStatus", "Pose", "UsedFruitPoints", "UsedNegFruitPoints", "InventoryExtensions",
        "KeyConfiguration", "IsStoreOpened")
      select p."Id", k."Id", (select "Id" from config."GameMapDefinition" where "Number" = 0 order by "Discriminator" limit 1), dep, conta,
        'Adm' || (nomes ->> classe::text), vaga, now(), 0, 0, 0, 0, 143, 126, 0, 0, 3, 32, 0, 0, 0, 4, decode(repeat('00', 30), 'hex'), false;
    else
      dep := p."InventoryId";
    end if;

    -- Nível 400 e master 200, com a experiência das fórmulas do servidor.
    update data."Character" set "CharacterClassId" = k."Id", "CharacterStatus" = 32, "InventoryExtensions" = 4,
      "Experience" = 3822148080, "MasterExperience" = 20217500000, "LevelUpPoints" = 0, "MasterLevelUpPoints" = 0 where "Id" = p."Id";
    update data."ItemStorage" set "Money" = 2000000000 where "Id" = dep;

    -- Atributos: os da classe, no máximo. O Cavaleiro ganha também o combo, que vem de uma missão.
    insert into data."StatAttribute" ("Id", "DefinitionId", "CharacterId", "Value")
      select gen_random_uuid(), s."AttributeId", p."Id", s."BaseValue" from config."StatAttributeDefinition" s
      where s."CharacterClassId" = k."Id" and not exists (select from data."StatAttribute" where "CharacterId" = p."Id" and "DefinitionId" = s."AttributeId");
    insert into data."StatAttribute" ("Id", "DefinitionId", "CharacterId", "Value")
      select gen_random_uuid(), "Id", p."Id", 1 from config."AttributeDefinition" a where classe = 7 and "Designation" = 'Is Skill Combo Available'
        and not exists (select from data."StatAttribute" where "CharacterId" = p."Id" and "DefinitionId" = a."Id");
    update data."StatAttribute" s set "Value" = case a."Designation" when 'Level' then 400 when 'Master Level' then 200
        when 'Is Skill Combo Available' then 1 else 32767 end
      from config."AttributeDefinition" a where a."Id" = s."DefinitionId" and s."CharacterId" = p."Id" and a."Designation" in
        ('Level', 'Master Level', 'Is Skill Combo Available', 'Base Strength', 'Base Agility', 'Base Vitality', 'Base Energy', 'Base Leadership');

    -- Missões de evolução dadas por feitas.
    delete from data."CharacterQuestState" where "CharacterId" = p."Id" and "Group" = 0;
    insert into data."CharacterQuestState" ("Id", "LastFinishedQuestId", "CharacterId", "Group", "ClientActionPerformed")
      select gen_random_uuid(), "Id", p."Id", 0, false from config."QuestDefinition"
      where "Group" = 0 and ("QualifiedCharacterId" is null or "QualifiedCharacterId" = any(linhagem)) order by "Number" desc limit 1;

    -- Habilidades da classe, menos as de evento e as que vêm da arma ou da montaria, e a árvore master inteira no nível máximo.
    delete from data."SkillEntry" where "CharacterId" = p."Id";
    insert into data."SkillEntry" ("Id", "SkillId", "CharacterId", "Level")
      select gen_random_uuid(), s."Id", p."Id", coalesce(m."MaximumLevel", 0)
      from config."Skill" s join config."SkillCharacterClass" x on x."SkillId" = s."Id" and x."CharacterClassId" = k."Id"
      left join config."MasterSkillDefinition" m on m."Id" = s."MasterDefinitionId"
      where m."Id" is not null or s."Number" < 300 and s."Number" not in (58, 67, 68, 69, 70, 71, 210, 211, 212, 213)
        and not exists (select from config."ItemDefinition" d where d."SkillId" = s."Id" and d."ItemSlotId" is not null);

    -- O que estava vestido vai para o inventário; depois veste o novo.
    for i in select it."Id", d."Width", d."Height" from data."Item" it join config."ItemDefinition" d on d."Id" = it."DefinitionId"
        where it."ItemStorageId" = dep and it."ItemSlot" < 12 order by d."Height" desc loop
      update data."Item" set "ItemSlot" = pg_temp.casa(dep, i."Width", i."Height") where "Id" = i."Id";
    end loop;
    perform pg_temp.dar(dep, (a ->> 0)::int, (a ->> 1)::int, (a ->> 2)::int, (a ->> 3)::int) from jsonb_array_elements(armas -> classe::text) a;
    perform pg_temp.dar(dep, g - 5, g, (conjuntos ->> classe::text)::int, 15) from generate_series(7, 11) g
      where not (classe = 13 and g = 7); -- o Gladiador não usa elmo
    perform pg_temp.dar(dep, 7, 12, (asas ->> classe::text)::int, 15);
    perform pg_temp.dar(dep, 8, 13, case when classe = 17 then 4 else 37 end,
      case classe when 7 then 1 when 3 then 2 when 13 then 3 when 11 then 4 else 50 end); -- quatro cores de Fenrir e o Cavalo Negro
    perform pg_temp.dar(dep, 9, 13, case when classe = 3 then 12 else 13 end, 15);
    perform pg_temp.dar(dep, 10, 13, 21, 15);
    perform pg_temp.dar(dep, 11, 13, 23, 15);
    -- Poções grandes de vida e mana, complexas, e joias da Bênção e da Alma.
    for i in select * from (values (3, 4), (6, 4), (40, 2), (13, 3), (14, 3)) v(numero, vezes) loop
      for n in 1..i.vezes loop perform pg_temp.dar(dep, null, 14, i.numero, 0); end loop;
    end loop;
  end loop;
end $$;

select c."Name", split_part(k."Name", '||', 1) classe, count(distinct i."Id") itens, count(distinct s."Id") habilidades
from data."Account" a join data."Character" c on c."AccountId" = a."Id" join config."CharacterClass" k on k."Id" = c."CharacterClassId"
join data."Item" i on i."ItemStorageId" = c."InventoryId" join data."SkillEntry" s on s."CharacterId" = c."Id"
where a."LoginName" = :'conta' group by 1, 2 order by 1;
commit;
