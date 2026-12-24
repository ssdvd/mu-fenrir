-- Contas da prova no jogo (senha prova1234). Só em cópia de teste. Rodar depois que o robô criou os personagens, com todos fora do jogo.
-- BauA: 2 baús. BauB: 5 baús, I e II expandidos, senha 1234. BauC: 10 baús, todos expandidos.
begin;
update data."Account" set "GoblinPoints" = 100000 where "LoginName" in ('BauA', 'BauB', 'BauC', 'Equipe');
select loja.creditar("Id", 100000, 'prova') from data."Account" where "LoginName" in ('BauA', 'BauB', 'BauC');
update data."Account" set "VaultPassword" = '1234' where "LoginName" = 'BauB';
insert into baus.contas select "Id", case "LoginName" when 'BauB' then 5 else 10 end from data."Account" where "LoginName" in ('BauB', 'BauC')
  on conflict (conta) do update set liberados = excluded.liberados;
insert into baus.expandidos select a."Id", n from data."Account" a, generate_series(1, 10) n where a."LoginName" = 'BauC' or a."LoginName" = 'BauB' and n <= 2 on conflict do nothing;
update data."Account" set "State" = 2 where "LoginName" = 'Equipe';
update data."Character" set "CharacterStatus" = 32 where "Name" = 'Equipe';
-- Ao lado do guardião de Lorencia; Efeito, Amigo e Equipe um pouco afastados.
update data."Character" set "PositionX" = case when "Name" like 'Bau%' then 146 else 140 end, "PositionY" = case when "Name" like 'Bau%' then 113 else 125 end,
  "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = 0 order by "Discriminator" limit 1)
  where "Name" in ('BauA', 'BauB', 'BauC', 'Efeito', 'Amigo', 'Equipe');
update data."ItemStorage" set "Money" = 500000000 where "Id" in (select "InventoryId" from data."Character" where "Name" in ('BauA', 'BauB', 'BauC', 'Efeito', 'Amigo', 'Equipe'));
do $$ declare a record; v uuid; begin for a in select * from data."Account" where "LoginName" in ('BauA', 'BauB', 'BauC') and "VaultId" is null loop
  v := gen_random_uuid(); insert into data."ItemStorage" ("Id", "Money") values (v, 5000000);
  update data."Account" set "VaultId" = v where "Id" = a."Id";
  insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
    select gen_random_uuid(), v, d."Id", x.casa, d."Durability", x.nivel, false, 0, 0 from (values (0, 5, 9, 0), (8, 1, 7, 1), (14, 13, 0, 3), (14, 13, 0, 4), (12, 30, 2, 5), (14, 14, 0, 6),
      (12, 31, 0, 7), (14, 11, 0, 11), (14, 11, 12, 12), (14, 22, 0, 13), (12, 15, 0, 14), (12, 32, 0, 15)) x(g, n, nivel, casa)
    join config."ItemDefinition" d on d."Group" = x.g and d."Number" = x.n;
  -- Na mochila: poções de vida em duas pilhas, para juntar e passar de 255, e uma joia para levar na mão.
  insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
    select gen_random_uuid(), c."InventoryId", d."Id", x.casa, x.q, 0, false, 0, 0 from (values (3, 200, 60), (3, 100, 61), (13, 1, 62)) x(n, q, casa)
    join config."ItemDefinition" d on d."Group" = 14 and d."Number" = x.n, data."Character" c where c."AccountId" = a."Id";
end loop; end $$;
commit;
