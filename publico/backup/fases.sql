-- Fases de itens: quais itens o jogo pode gerar, e o limite de opções excelentes. As listas ficam no fases.json.
-- Roda junto com o preparo.sql. Só cria a estrutura, lê as listas e reaplica a fase atual se algo mudou.
-- Tudo que uma fase altera na configuração do OpenMU fica anotado aqui e é desfeito antes de aplicar a próxima, então avançar e voltar
-- dá sempre no mesmo resultado. Nenhum item de jogador é tocado. Vale na próxima subida do jogo.
create schema if not exists fases;
create table if not exists fases.estado (unico boolean primary key default true check (unico), fase int not null, aplicado text,
  mudou_em timestamptz not null default now(), quem text);
create table if not exists fases.lista (unico boolean primary key default true check (unico), dados jsonb not null);
create table if not exists fases.item (grupo int, numero int, categoria text not null, fase int not null, primary key (grupo, numero));
create table if not exists fases.receita (npc int, numero int, fase int not null, primary key (npc, numero));
-- O que a fase trocou (com o valor de antes) e o que acrescentou às listas das caixas e dos grupos de drop.
create table if not exists fases.trocado (tabela text, coluna text, id uuid, antes text, posto text, primary key (tabela, coluna, id));
create table if not exists fases.acrescentado (tabela text, grupo uuid, item uuid, primary key (tabela, grupo, item));

create or replace function fases.ler(p jsonb) returns void language plpgsql as $$
declare ruim text;
begin
  select string_agg(c, ', ') into ruim from (
    select c from jsonb_object_keys(p->'categorias') c where (select count(*) from jsonb_array_elements(p->'fases') f where f->'categorias' ? c) <> 1
    union all select x.c from jsonb_array_elements(p->'fases') f, jsonb_array_elements_text(f->'categorias') x(c) where not p->'categorias' ? x.c) q;
  if ruim is not null then raise exception 'fases.json: categoria sem lista, sem fase ou em mais de uma fase: %', ruim; end if;
  insert into fases.lista (dados) values (p) on conflict (unico) do update set dados = excluded.dados;
  delete from fases.item;
  delete from fases.receita;
  -- Item repetido em duas categorias falha aqui, pela chave.
  insert into fases.item
    select split_part(split_part(i, ' ', 1), '-', 1)::int, split_part(split_part(i, ' ', 1), '-', 2)::int, c.key, (f->>'fase')::int
    from jsonb_array_elements(p->'fases') f, jsonb_each(p->'categorias') c, jsonb_array_elements_text(c.value->'itens') i where f->'categorias' ? c.key;
  insert into fases.receita
    select split_part(split_part(r, ' ', 1), '-', 1)::int, split_part(split_part(r, ' ', 1), '-', 2)::int, (f->>'fase')::int
    from jsonb_array_elements(p->'fases') f, jsonb_each(p->'categorias') c, jsonb_array_elements_text(c.value->'receitas') r where f->'categorias' ? c.key;
end $$;

create or replace function fases.trocar(p_tabela text, p_coluna text, p_id uuid, p_valor text) returns void language plpgsql as $$
declare tipo text; atual text;
begin
  select format_type(atttypid, atttypmod) into strict tipo from pg_attribute where attrelid = p_tabela::regclass and attname = p_coluna;
  execute format('select %I::text from %s where "Id" = $1', p_coluna, p_tabela) into atual using p_id;
  if atual is distinct from p_valor then
    insert into fases.trocado values (p_tabela, p_coluna, p_id, atual, p_valor);
    execute format('update %s set %I = $1::%s where "Id" = $2', p_tabela, p_coluna, tipo) using p_valor, p_id;
  end if;
end $$;

create or replace function fases.desfazer() returns void language plpgsql as $$
declare t record; tipo text;
begin
  for t in select * from fases.trocado loop
    select format_type(atttypid, atttypmod) into strict tipo from pg_attribute where attrelid = t.tabela::regclass and attname = t.coluna;
    -- Se alguém mudou o valor pelo painel depois, vale o do painel.
    execute format('update %s set %I = $1::%s where "Id" = $2 and %I::text is not distinct from $3', t.tabela, t.coluna, tipo, t.coluna)
      using t.antes, t.id, t.posto;
  end loop;
  delete from fases.trocado;
  delete from config."DropItemGroupItemDefinition" x using fases.acrescentado a
    where a.tabela = 'DropItemGroup' and x."DropItemGroupId" = a.grupo and x."ItemDefinitionId" = a.item;
  delete from config."ItemDropItemGroupItemDefinition" x using fases.acrescentado a
    where a.tabela = 'ItemDropItemGroup' and x."ItemDropItemGroupId" = a.grupo and x."ItemDefinitionId" = a.item;
  delete from fases.acrescentado;
  delete from config."MonsterDefinitionDropItemGroup" where "DropItemGroupId"::text like 'fa5e0000-%';
  delete from config."DropItemGroupItemDefinition" where "DropItemGroupId"::text like 'fa5e0000-%';
  delete from config."DropItemGroup" where "Id"::text like 'fa5e0000-%';
end $$;

-- Muda a fase (ou só reaplica a atual, sem o argumento) e diz o que fez.
create or replace function fases.aplicar(p_fase int default null, p_quem text default 'sistema') returns text language plpgsql as $$
#variable_conflict use_column
declare
  v_lista jsonb := (select dados from fases.lista);
  v_ultima int := (select max((f->>'fase')::int) from jsonb_array_elements(v_lista->'fases') f);
  v_fase int; v_marca text; v_teto int; v_delta int; v_nome text; v_novo uuid; v_max int; v_fora int; r record; g record;
begin
  perform pg_advisory_xact_lock(hashtext('fases'));
  v_fase := coalesce(p_fase, (select fase from fases.estado), 1);
  if not exists (select from jsonb_array_elements(v_lista->'fases') f where (f->>'fase')::int = v_fase) then
    raise exception 'A fase vai de 1 a %.', v_ultima;
  end if;
  v_nome := (select f->>'nome' from jsonb_array_elements(v_lista->'fases') f where (f->>'fase')::int = v_fase);
  v_marca := md5(v_fase || v_lista::text || pg_get_functiondef('fases.aplicar(int, text)'::regprocedure)
    || (select string_agg("Id"::text, ',' order by "Id") from config."ItemDefinition"));
  if (select aplicado from fases.estado) = v_marca then
    return format('Fase %s (%s): já estava aplicada.', v_fase, v_nome);
  end if;
  perform fases.desfazer();

  -- 1. Item fora da fase fica inativo: o OpenMU não o sorteia em drop, caixa ou prêmio de evento, nem o vende em loja.
  --    Quem já tem continua usando.
  perform fases.trocar('config."ItemDefinition"', 'IsActive', d."Id", 'false') from config."ItemDefinition" d
    left join fases.item i on i.grupo = d."Group" and i.numero = d."Number" where d."IsActive" and coalesce(i.fase, 999) > v_fase;

  -- 2. O substituto de cada item fora da fase: o que o fases.json disser ou o liberado mais parecido
  --    (mesmo tipo de peça, classe em comum e nível mais próximo).
  create temp table troca on commit drop as
    select d."Id" item, coalesce(
        (select s."Id" from jsonb_each_text(v_lista->'substitutos') m(de, para) join config."ItemDefinition" s
          on s."IsActive" and s."Group" || '-' || s."Number" = split_part(m.para, ' ', 1) where split_part(m.de, ' ', 1) = d."Group" || '-' || d."Number"),
        (select s."Id" from config."ItemDefinition" s where d."Group" <= 11 and s."Group" = d."Group" and s."IsActive" and s."DropsFromMonsters"
          and exists (select from config."ItemDefinitionCharacterClass" a join config."ItemDefinitionCharacterClass" b using ("CharacterClassId")
            where a."ItemDefinitionId" = d."Id" and b."ItemDefinitionId" = s."Id")
          order by abs(s."DropLevel" - d."DropLevel"), s."Number" limit 1)) por
    from config."ItemDefinition" d where not d."IsActive";
  delete from troca where por is null;

  -- 3. Caixas e grupos de monstros e eventos: entra o substituto ao lado do item bloqueado.
  with novo as (insert into config."ItemDropItemGroupItemDefinition" ("ItemDropItemGroupId", "ItemDefinitionId")
      select distinct x."ItemDropItemGroupId", t.por from config."ItemDropItemGroupItemDefinition" x join troca t on t.item = x."ItemDefinitionId"
      on conflict do nothing returning *)
    insert into fases.acrescentado select 'ItemDropItemGroup', "ItemDropItemGroupId", "ItemDefinitionId" from novo;
  with novo as (insert into config."DropItemGroupItemDefinition" ("DropItemGroupId", "ItemDefinitionId")
      select distinct x."DropItemGroupId", t.por from config."DropItemGroupItemDefinition" x join troca t on t.item = x."ItemDefinitionId"
      on conflict do nothing returning *)
    insert into fases.acrescentado select 'DropItemGroup', "DropItemGroupId", "ItemDefinitionId" from novo;

  -- 4. Chaos Machine: não olha se o item está ativo, então o resultado bloqueado sai da receita, e a receita sem resultado sai do NPC.
  for r in select c."Id", c."SimpleCraftingSettingsId" cfg, m."Number" npc, c."Number" numero
      from config."ItemCrafting" c join config."MonsterDefinition" m on m."Id" = c."MonsterDefinitionId" loop
    select count(*) into v_fora from config."ItemCraftingResultItem" x join config."ItemDefinition" d on d."Id" = x."ItemDefinitionId"
      where x."SimpleCraftingSettingsId" = r.cfg and not d."IsActive";
    perform fases.trocar('config."ItemCraftingResultItem"', 'SimpleCraftingSettingsId', x."Id", null) from config."ItemCraftingResultItem" x
      join config."ItemDefinition" d on d."Id" = x."ItemDefinitionId" where x."SimpleCraftingSettingsId" = r.cfg and not d."IsActive";
    if (v_fora > 0 and not exists (select from config."ItemCraftingResultItem" x where x."SimpleCraftingSettingsId" = r.cfg))
        or exists (select from fases.receita f where f.npc = r.npc and f.numero = r.numero and f.fase > v_fase) then
      perform fases.trocar('config."ItemCrafting"', 'MonsterDefinitionId', r."Id", null);
    end if;
  end loop;

  -- 5. Prêmios de missão (o item modelo da missão, não o de um jogador) e prêmio do cerco. A loja de cash não segue as fases.
  for r in select distinct i."Id", t.por, s."Durability" dur, s."SkillId" is null sem_skill from config."QuestReward" q
      join data."Item" i on i."Id" = q."ItemRewardId" join troca t on t.item = i."DefinitionId" join config."ItemDefinition" s on s."Id" = t.por
      where i."ItemStorageId" is null loop
    perform fases.trocar('data."Item"', 'DefinitionId', r."Id", r.por::text);
    perform fases.trocar('data."Item"', 'Durability', r."Id", r.dur::text);
    if r.sem_skill then perform fases.trocar('data."Item"', 'HasSkill', r."Id", 'false'); end if;
  end loop;
  perform fases.trocar('config."CastleSiegeConfiguration"', 'RewardItemDefinitionId', c."Id", null) from config."CastleSiegeConfiguration" c
    join config."ItemDefinition" d on d."Id" = c."RewardItemDefinitionId" where not d."IsActive";

  -- 6. O OpenMU só sorteia item até 12 níveis abaixo do monstro. Sem os itens altos, monstro alto não daria nada: acima do teto ele passa a dar,
  --    com a mesma chance, os melhores itens liberados de cada classe. O excelente é sorteado como se o monstro tivesse "delta" níveis a menos.
  create temp table melhores on commit drop as
    select distinct on (cc."Number", d."Group") d."Id" item, d."DropLevel" nivel from config."ItemDefinition" d
      join config."ItemDefinitionCharacterClass" x on x."ItemDefinitionId" = d."Id" join config."CharacterClass" cc on cc."Id" = x."CharacterClassId"
      where d."Group" <= 11 and d."IsActive" and d."DropsFromMonsters" and d."MaximumSockets" = 0 order by cc."Number", d."Group", d."DropLevel" desc, d."Number";  -- sem o número, o empate mudava a lista de uma vez para outra
  delete from melhores where nivel < (select max(nivel) from melhores) - 45;
  select min(l) - 1 into v_teto from generate_series(1, 255) l,
    lateral (select count(*) filter (where d."IsActive") tem, count(*) total from config."ItemDefinition" d
      where d."Group" <= 11 and d."DropsFromMonsters" and d."MaximumSockets" = 0 and d."DropLevel" <= l and d."DropLevel" > l - 12) n
    where n.tem < least(10, n.total);
  if v_teto is not null then
    select "ExcellentItemDropLevelDelta" into v_delta from config."GameConfiguration";
    for g in select x.* from config."DropItemGroup" x
        where x."ItemType" in (2, 3) and not exists (select from config."DropItemGroupItemDefinition" y where y."DropItemGroupId" = x."Id")
        and exists (select from config."GameMapDefinitionDropItemGroup" y where y."DropItemGroupId" = x."Id") order by x."Id" loop
      v_max := case g."ItemType" when 3 then v_teto else v_teto + v_delta end;
      continue when coalesce(g."MaximumMonsterLevel", 255) <= v_max;
      v_novo := ('fa5e0000' || substr(md5(g."Id"::text), 9))::uuid;
      insert into config."DropItemGroup" ("Id", "GameConfigurationId", "Description", "Chance", "MinimumMonsterLevel", "MaximumMonsterLevel", "ItemLevel", "ItemType")
        values (v_novo, g."GameConfigurationId", format('Fase %s: melhores itens liberados, para monstros acima do nível %s', v_fase, v_max),
          case g."ItemType" when 2 then (v_lista->'excelente-dos-monstros'->>'chance-nos-mais-altos')::float8 else g."Chance" end, v_max + 1, g."MaximumMonsterLevel", g."ItemLevel", g."ItemType");
      insert into config."DropItemGroupItemDefinition" ("DropItemGroupId", "ItemDefinitionId") select distinct v_novo, item from melhores;
      -- Ligado direto ao monstro, o grupo não passa pelo corte dos 12 níveis.
      insert into config."MonsterDefinitionDropItemGroup" ("MonsterDefinitionId", "DropItemGroupId")
        select distinct m."Id", v_novo from config."MonsterDefinition" m join config."MonsterAttribute" a on a."MonsterDefinitionId" = m."Id"
        where a."AttributeDefinitionId" = '560931ad-0901-4342-b7f4-fd2e2fcc0563' and a."Value" > v_max and a."Value" <= coalesce(g."MaximumMonsterLevel", 255)
          and m."ObjectKind" = 0 and m."NumberOfMaximumItemDrops" > 0;
      perform fases.trocar('config."DropItemGroup"', 'MaximumMonsterLevel', g."Id", v_max::text);
    end loop;
  end if;

  -- 7. Ancient não é um item, é uma versão da peça comum. Fora da fase, o prêmio ancient vira excelente.
  if v_fase < (select (f->>'fase')::int from jsonb_array_elements(v_lista->'fases') f where f->'categorias' ? 'ancients') then
    for g in select x."Id" from config."DropItemGroup" x where x."ItemType" = 1 loop
      perform fases.trocar('config."DropItemGroup"', 'ItemType', g."Id", '2');
      with novo as (insert into config."DropItemGroupItemDefinition" ("DropItemGroupId", "ItemDefinitionId") select distinct g."Id", item from melhores
          on conflict do nothing returning *)
        insert into fases.acrescentado select 'DropItemGroup', "DropItemGroupId", "ItemDefinitionId" from novo;
    end loop;
  end if;

  drop table troca, melhores;
  insert into fases.estado (fase, aplicado, quem) values (v_fase, v_marca, p_quem)
    on conflict (unico) do update set fase = excluded.fase, aplicado = excluded.aplicado, mudou_em = now(), quem = excluded.quem;
  return format('Fase %s (%s) aplicada. Vale quando o jogo reiniciar.', v_fase, v_nome);
end $$;

-- O texto do /fase no jogo, uma linha por fase.
create or replace function fases.mostrar() returns text language sql stable as $$
  select 'Fase atual: ' || e.fase || ' (desde ' || to_char(e.mudou_em at time zone 'America/Sao_Paulo', 'DD/MM HH24:MI') || ', por ' || coalesce(e.quem, '?') || ')'
    || (select string_agg(E'\n' || (f->>'fase') || '. ' || (f->>'nome'), '' order by (f->>'fase')::int) from fases.lista l, jsonb_array_elements(l.dados->'fases') f)
  from fases.estado e
$$;

-- Limite de opções excelentes. O OpenMU obedece ao "MaximumOptionsPerItem" em drop, caixa e Chaos Machine (o /item de GM não).
-- Anéis e pendentes dividem as opções com armaduras e armas, então ganham uma cópia delas para poder ter um limite só deles.
create or replace function fases.limitar_excelentes() returns void language plpgsql as $$
declare
  v jsonb := (select dados->'limite-de-opcoes-excelentes' from fases.lista);
  o record; copia uuid;
begin
  for o in select distinct d.* from config."ItemOptionDefinition" d join config."IncreasableItemOption" x on x."ItemOptionDefinitionId" = d."Id"
      join config."ItemOptionType" t on t."Id" = x."OptionTypeId" where t."Name" like 'Excellent%' and d."Id"::text not like 'fa5e0000-%' loop
    copia := ('fa5e0000' || substr(md5(o."Id"::text), 9))::uuid;
    if not exists (select from config."ItemOptionDefinition" where "Id" = copia) then
      insert into config."ItemOptionDefinition" ("Id", "GameConfigurationId", "Name", "AddsRandomly", "AddChance", "MaximumOptionsPerItem")
        values (copia, o."GameConfigurationId", split_part(o."Name", '||', 1) || ' (rings and pendants)', o."AddsRandomly", o."AddChance", o."MaximumOptionsPerItem");
      insert into config."PowerUpDefinitionValue"
        select (jsonb_populate_record(b, jsonb_build_object('Id', md5('joia' || b."Id")::uuid))).*
        from config."IncreasableItemOption" x join config."PowerUpDefinition" p on p."Id" = x."PowerUpDefinitionId"
        join config."PowerUpDefinitionValue" b on b."Id" = p."BoostId" where x."ItemOptionDefinitionId" = o."Id";
      insert into config."AttributeRelationship"
        select (jsonb_populate_record(a, jsonb_build_object('Id', md5('joia' || a."Id")::uuid, 'PowerUpDefinitionValueId', md5('joia' || p."BoostId")::uuid))).*
        from config."IncreasableItemOption" x join config."PowerUpDefinition" p on p."Id" = x."PowerUpDefinitionId"
        join config."AttributeRelationship" a on a."PowerUpDefinitionValueId" = p."BoostId" where x."ItemOptionDefinitionId" = o."Id";
      insert into config."PowerUpDefinition"
        select (jsonb_populate_record(p, jsonb_build_object('Id', md5('joia' || p."Id")::uuid, 'BoostId', md5('joia' || p."BoostId")::uuid))).*
        from config."IncreasableItemOption" x join config."PowerUpDefinition" p on p."Id" = x."PowerUpDefinitionId" where x."ItemOptionDefinitionId" = o."Id";
      insert into config."IncreasableItemOption"
        select (jsonb_populate_record(x, jsonb_build_object('Id', md5('joia' || x."Id")::uuid,
          'PowerUpDefinitionId', md5('joia' || x."PowerUpDefinitionId")::uuid, 'ItemOptionDefinitionId', copia))).*
        from config."IncreasableItemOption" x where x."ItemOptionDefinitionId" = o."Id";
    end if;
    update config."ItemDefinitionItemOptionDefinition" x set "ItemOptionDefinitionId" = copia from config."ItemDefinition" d
      where d."Id" = x."ItemDefinitionId" and d."Group" = 13 and x."ItemOptionDefinitionId" = o."Id";
    update config."ItemOptionDefinition" set "MaximumOptionsPerItem" = (v->>'itens')::int
      where "Id" = o."Id" and "MaximumOptionsPerItem" <> (v->>'itens')::int;
    update config."ItemOptionDefinition" set "MaximumOptionsPerItem" = (v->>'aneis-e-pendentes')::int
      where "Id" = copia and "MaximumOptionsPerItem" <> (v->>'aneis-e-pendentes')::int;
  end loop;
end $$;

-- Cria ou acerta um grupo com um item só, ligado a estes mapas e a nenhum outro. O tipo 6 (joia) dispensa o item de estar até 12 níveis abaixo do monstro.
create or replace function fases.grupo_nos_mapas(p_id uuid, p_nome text, p_item uuid, p_chance float8, p_nivel int, p_mapas uuid[]) returns void language plpgsql as $$
begin
  insert into config."DropItemGroup" ("Id", "GameConfigurationId", "Description", "Chance", "MinimumMonsterLevel", "ItemType")
    select p_id, "Id", p_nome, p_chance, p_nivel, 6 from config."GameConfiguration"
    on conflict ("Id") do update set "Chance" = excluded."Chance", "Description" = excluded."Description", "MinimumMonsterLevel" = excluded."MinimumMonsterLevel",
      "ItemType" = excluded."ItemType", "ItemLevel" = null;
  insert into config."DropItemGroupItemDefinition" ("DropItemGroupId", "ItemDefinitionId") values (p_id, p_item) on conflict do nothing;
  delete from config."GameMapDefinitionDropItemGroup" where "DropItemGroupId" = p_id and "GameMapDefinitionId" <> all (p_mapas);
  insert into config."GameMapDefinitionDropItemGroup" ("GameMapDefinitionId", "DropItemGroupId") select m, p_id from unnest(p_mapas) m on conflict do nothing;
end $$;

-- Tira os grupos com este começo de Id que não estão mais no fases.json.
create or replace function fases.limpar_grupos(p_prefixo text, p_ficam uuid[]) returns void language plpgsql as $$
begin
  delete from config."GameMapDefinitionDropItemGroup" where "DropItemGroupId"::text like p_prefixo || '-%' and "DropItemGroupId" <> all (p_ficam);
  delete from config."DropItemGroupItemDefinition" where "DropItemGroupId"::text like p_prefixo || '-%' and "DropItemGroupId" <> all (p_ficam);
  delete from config."DropItemGroup" where "Id"::text like p_prefixo || '-%' and "Id" <> all (p_ficam);
end $$;

-- Itens que caem de qualquer monstro, mas só em alguns mapas. O grupo fica no mapa e não no monstro, então o mesmo monstro em outro mapa não dá o item.
create or replace function fases.drops_por_mapa() returns void language plpgsql as $$
declare v jsonb; v_item config."ItemDefinition"; v_grupo uuid; v_grupos uuid[] := '{}'; v_numeros int[]; v_mapas uuid[];
begin
  for v in select jsonb_array_elements(dados->'drops-por-mapa') from fases.lista loop
    select * into strict v_item from config."ItemDefinition" where "Group" || '-' || "Number" = split_part(v->>'item', ' ', 1);
    select array_agg(split_part(m, ' ', 1)::int) into v_numeros from jsonb_array_elements_text(v->'mapas') m;
    if exists (select from unnest(v_numeros) n where not exists (select from config."GameMapDefinition" where "Number" = n)) then
      raise exception 'fases.json: mapa que não existe em %', v;
    end if;
    select array_agg("Id") into v_mapas from config."GameMapDefinition" where "Number" = any (v_numeros);
    v_grupo := ('fa5e0001' || substr(md5(v->>'item'), 9))::uuid;
    v_grupos := v_grupos || v_grupo;
    perform fases.grupo_nos_mapas(v_grupo, substr(v->>'item', strpos(v->>'item', ' ') + 1) || ' (só em alguns mapas, ver fases.json)', v_item."Id", (v->>'chance')::float8, null, v_mapas);
    -- O OpenMU não dá item de nível maior que o do monstro, e a Gemstone é de nível 150. Zero é "sem nível": o preço dela é fixo e não muda.
    if v_item."DropLevel" >= 150 and not v_item."DropsFromMonsters" then
      update config."ItemDefinition" set "DropLevel" = 0 where "Id" = v_item."Id";
    end if;
  end loop;
  perform fases.limpar_grupos('fa5e0001', v_grupos);
end $$;

-- Joias que caem de monstro, em todos os mapas em que o OpenMU já dava joias. Cada uma tem o seu grupo, com a chance total dividida por igual:
-- assim um monstro que só pode dar uma delas não recebe a chance das outras. O grupo de fábrica misturava as joias com Ale, Anjo, Imp, Uniria e Town Portal
-- a 0,1%; ele fica só com esses cinco e com 0,06%, que mantém a chance que cada um já tinha.
create or replace function fases.joias_dos_monstros() returns void language plpgsql as $$
declare
  v jsonb := (select dados->'joias-dos-monstros' from fases.lista);
  v_fabrica constant uuid := '00000200-0004-0000-0000-000000000000';
  v_item config."ItemDefinition"; v_nome text; v_grupo uuid; v_grupos uuid[] := '{}'; v_mapas uuid[];
begin
  select array_agg("GameMapDefinitionId") into v_mapas from config."GameMapDefinitionDropItemGroup" where "DropItemGroupId" = v_fabrica;
  if v_mapas is null then raise exception 'o grupo de joias do OpenMU não foi encontrado'; end if;
  for v_nome in select jsonb_array_elements_text(v->'itens') loop
    -- Sem nível máximo: a do Caos parava de cair acima do 66.
    update config."ItemDefinition" set "MaximumDropLevel" = null where "Group" || '-' || "Number" = split_part(v_nome, ' ', 1) and "MaximumDropLevel" is not null;
    select * into strict v_item from config."ItemDefinition" where "Group" || '-' || "Number" = split_part(v_nome, ' ', 1);
    v_grupo := ('fa5e0002' || substr(md5(v_nome), 9))::uuid;
    v_grupos := v_grupos || v_grupo;
    perform fases.grupo_nos_mapas(v_grupo, substr(v_nome, strpos(v_nome, ' ') + 1) || ' (ver joias-dos-monstros no fases.json)', v_item."Id",
      (v->>'chance-por-morte')::float8 / jsonb_array_length(v->'itens'), v_item."DropLevel", v_mapas);
    delete from config."DropItemGroupItemDefinition" where "DropItemGroupId" = v_fabrica and "ItemDefinitionId" = v_item."Id";
  end loop;
  update config."DropItemGroup" set "Chance" = 0.0006 where "Id" = v_fabrica and "Chance" = 0.001;
  perform fases.limpar_grupos('fa5e0002', v_grupos);
end $$;

-- Excelentes que caem de qualquer monstro. O grupo é o de fábrica (0,01%); a cópia que a fase faz para os monstros altos tem a sua (ver fases.json).
create or replace function fases.excelente_dos_monstros() returns void language plpgsql as $$
declare v jsonb := (select dados->'excelente-dos-monstros' from fases.lista); v_grupos uuid[];
begin
  select array_agg(g."Id") into v_grupos from config."DropItemGroup" g where g."ItemType" = 2 and g."Id"::text not like 'fa5e%'
    and not exists (select from config."DropItemGroupItemDefinition" x where x."DropItemGroupId" = g."Id")
    and exists (select from config."GameMapDefinitionDropItemGroup" x where x."DropItemGroupId" = g."Id");
  if cardinality(v_grupos) is distinct from 1 then raise exception 'esperava um grupo de excelentes do OpenMU, achei %', coalesce(cardinality(v_grupos), 0); end if;
  update config."DropItemGroup" set "Chance" = (v->>'chance-por-morte')::float8 where "Id" = v_grupos[1];
  update config."DropItemGroup" set "Chance" = (v->>'chance-nos-mais-altos')::float8 where "Id" = ('fa5e0000' || substr(md5(v_grupos[1]::text), 9))::uuid;
end $$;

\set lista `cat /usr/local/share/fases.json`
select fases.ler(:'lista'::jsonb) \g /dev/null
select fases.limitar_excelentes() \g /dev/null
select fases.drops_por_mapa() \g /dev/null
select fases.joias_dos_monstros() \g /dev/null
select fases.excelente_dos_monstros() \g /dev/null
select fases.aplicar() as fase \gset
\echo :fase
