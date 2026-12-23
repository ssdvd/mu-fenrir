-- Só para ensaio: põe o Baú Extra à venda na loja de fábrica do OpenMU, enquanto o catálogo da branch da loja não chega aqui.
-- Rodar antes de o jogo subir: ele só lê o catálogo na subida.
insert into config."CashShopPackage" ("Id", "CashShopConfigurationId", "PackageSequence", "Name", "Price", "CoinType", "IsForSale", "IsGiftable", "IsBundle")
  select '0ba00000-0000-4000-8000-000000009900', "Id", 9900, 'Baú Extra', 1990, 0, true, true, false from config."CashShopConfiguration" on conflict do nothing;
insert into config."CashShopProduct" ("Id", "ItemDefinitionId", "CashShopPackageId", "ProductSequence", "PriceSequence", "Price", "ItemLevel", "Quantity", "Duration")
  select '0ba00000-0000-4000-8000-000000009901', "Id", '0ba00000-0000-4000-8000-000000009900', 9900, 9901, 1990, 0, 1, '0'
  from config."ItemDefinition" where "Group" = 14 and "Number" = 144 on conflict do nothing;
