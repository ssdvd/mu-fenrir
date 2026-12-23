-- Só para ensaio: põe o Baú Extra e a Expansão do Baú à venda na loja de fábrica do OpenMU, enquanto o catálogo da branch da loja não chega
-- aqui. Os preços de verdade ficam em launcher/textos/loja.json. Rodar antes de o jogo subir: ele só lê o catálogo na subida.
create temp table a_venda (seq int, nome text, preco int, numero int);
insert into a_venda values (9900, 'Baú Extra', 1990, 144), (9910, 'Expansão do Baú', 1490, 163);
insert into config."CashShopPackage" ("Id", "CashShopConfigurationId", "PackageSequence", "Name", "Price", "CoinType", "IsForSale", "IsGiftable", "IsBundle")
  select ('0ba00000-0000-4000-8000-00000000' || v.seq)::uuid, c."Id", v.seq, v.nome, v.preco, 0, true, true, false from a_venda v cross join config."CashShopConfiguration" c on conflict do nothing;
insert into config."CashShopProduct" ("Id", "ItemDefinitionId", "CashShopPackageId", "ProductSequence", "PriceSequence", "Price", "ItemLevel", "Quantity", "Duration")
  select ('0ba00000-0000-4000-8000-00000000' || v.seq + 1)::uuid, d."Id", ('0ba00000-0000-4000-8000-00000000' || v.seq)::uuid, v.seq, v.seq + 1, v.preco, 0, 1, '0'
  from a_venda v join config."ItemDefinition" d on d."Group" = 14 and d."Number" = v.numero on conflict do nothing;
