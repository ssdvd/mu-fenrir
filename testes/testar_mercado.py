"""Testa as regras do mercado direto no banco de um ensaio. Uso: testar_mercado.py <container do postgres>

Cria contas descartáveis (mt...) e as apaga no fim. Só rodar em cópia de teste, nunca no servidor de verdade.
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

BANCO = sys.argv[1]


def sql(texto, papel="postgres"):
    """Última linha da resposta, ou 'ERRO: ...' com a mensagem da regra."""
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=f"set role {papel};\n{texto}", capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode:
        return "ERRO: " + r.stderr.split("ERROR:", 1)[-1].strip().splitlines()[0]
    return r.stdout.strip()


def confere(nome, achado, esperado):
    certo = esperado in achado if esperado.startswith("ERRO") else achado == esperado
    if not certo:
        raise SystemExit(f"FALHA {nome}: esperava {esperado!r}, veio {achado!r}")
    print("ok", nome)


LIMPAR = """delete from data."ItemStorage" where "Id" in (select deposito from mercado.contas m join data."Account" a on a."Id" = m.conta where a."LoginName" like 'mt%'
  union select "VaultId" from data."Account" where "LoginName" like 'mt%');
delete from mercado.anuncios where vendedor_nome like 'Mt%'; delete from mercado.extrato e using data."Account" a where a."Id" = e.conta and a."LoginName" like 'mt%';
delete from mercado.contas m using data."Account" a where a."Id" = m.conta and a."LoginName" like 'mt%'; delete from data."Account" where "LoginName" like 'mt%';"""


def preparar():
    r = sql(LIMPAR + """
do $$ declare c uuid; v uuid; inv uuid; begin
  for n in 1..4 loop
    c := gen_random_uuid(); v := gen_random_uuid(); inv := gen_random_uuid();
    insert into data."ItemStorage" ("Id", "Money") values (v, 0), (inv, 0);
    insert into data."Account" ("Id", "VaultId", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
      values (c, v, 'mt' || n, 'x', '', '', now(), case n when 4 then 2 else 0 end, 0, '', false);
    insert into data."Character" ("Id", "CharacterClassId", "CurrentMapId", "InventoryId", "AccountId", "Name", "CharacterSlot", "CreateDate", "Experience",
        "MasterExperience", "LevelUpPoints", "MasterLevelUpPoints", "PositionX", "PositionY", "PlayerKillCount", "StateRemainingSeconds", "State", "CharacterStatus",
        "Pose", "UsedFruitPoints", "UsedNegFruitPoints", "InventoryExtensions", "KeyConfiguration", "IsStoreOpened")
      select gen_random_uuid(), (select "Id" from config."CharacterClass" limit 1), (select "Id" from config."GameMapDefinition" where "Number" = 0 limit 1), inv, c,
        'Mt' || n, 0, now(), 0, 0, 0, 0, 1, 1, 0, 0, 3, 0, 0, 0, 0, 0, ''::bytea, false;
  end loop;
end $$;
-- mt1: armadura +13 com sorte, adicional e duas excelentes. mt2 e mt3: 1 pacote de 30, 1 de 10 e 2 soltas de cada joia.
insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
  select gen_random_uuid(), a."VaultId", d."Id", 0, 50, 13, false, 0, 0 from data."Account" a, config."ItemDefinition" d where a."LoginName" = 'mt1' and d."Group" = 8 and d."Number" = 1;
insert into data."ItemOptionLink" ("Id", "ItemOptionId", "ItemId", "Level", "Index")
  select gen_random_uuid(), o."Id", i."Id", case when t."Name" like 'Option|%' then 4 else 0 end, 0 from data."Item" i join data."Account" a on a."VaultId" = i."ItemStorageId"
  join config."ItemDefinitionItemOptionDefinition" x on x."ItemDefinitionId" = i."DefinitionId" join config."IncreasableItemOption" o on o."ItemOptionDefinitionId" = x."ItemOptionDefinitionId"
  join config."ItemOptionType" t on t."Id" = o."OptionTypeId" where a."LoginName" = 'mt1' and (t."Name" like 'Luck%' or t."Name" like 'Option|%' or t."Name" like 'Excellent%' and o."Number" in (4, 6));
insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
  select gen_random_uuid(), a."VaultId", d."Id", v.casa, 1, v.nivel, false, 0, 0 from data."Account" a, (values (12, 30, 2, 0), (12, 30, 0, 1), (14, 13, 0, 2), (14, 13, 0, 3),
    (12, 31, 2, 4), (12, 31, 0, 5), (14, 14, 0, 6), (14, 14, 0, 7)) v(g, n, nivel, casa), config."ItemDefinition" d
  where a."LoginName" in ('mt2', 'mt3') and d."Group" = v.g and d."Number" = v.n;
select 'pronto'""")
    confere("preparo", r, "pronto")


def itens(conta, lugar):
    return sql(f"select id from site.mercado_itens('{conta}') where lugar = '{lugar}'", "site").split()


def mover(op, conta, dados):
    return sql(f"select mercado.mover('{op}', '{conta}', '{dados}')")


def saldo(conta):
    return sql(f"select bencao || ' ' || alma || ' ' || coins from site.mercado_carteira('{conta}')", "site")


def guardar(conta):
    lista = ",".join(f'"{i}"' for i in itens(conta, "bau"))
    return mover("guardar", conta, f'{{"itens": [{lista}]}}')


preparar()
confere("descrição do item", sql("select dados ->> 'categoria' || (dados ->> 'nivel') || (dados ->> 'sorte') || (dados ->> 'adicional') || (dados -> 'excelentes')::text "
        "from site.mercado_itens('mt1')", "site"), 'armadura13true+16["Mais vida máxima", "Reduz o dano recebido"]')
item = itens("mt1", "bau")[0]
confere("preço zerado recusado", mover("vender", "mt1", f'{{"item": "{item}", "bencao": 0, "alma": 0, "coins": 0}}'), "ERRO: Confira o preço")
confere("recusa devolve o item ao baú", itens("mt1", "bau")[0], item)
sql("""update data."Account" set "VaultPassword" = '1234' where "LoginName" = 'mt1'""")
confere("senha do baú exigida", mover("vender", "mt1", f'{{"item": "{item}", "bencao": 30, "alma": 30, "coins": 0, "pin": "1"}}'), "ERRO: O baú tem senha")
anuncio = sql(f"""select mercado.mover('vender', 'mt1', '{{"item": "{item}", "bencao": 30, "alma": 30, "coins": 0, "pin": "1234"}}') ->> 'anuncio'""")
confere("anunciar por 30 e 30", str(anuncio.isdigit()), "True")
confere("item à venda não volta ao jogo", mover("sacar_item", "mt1", f'{{"item": "{item}"}}'), "ERRO: Tire o item da venda")
confere("item não se vende duas vezes", sql(f"select site.mercado_anunciar('mt1', '{item}', 1, 0, 0)", "site"), "ERRO: Este item já está à venda")
confere("depósito de pacotes e soltas", guardar("mt2") and saldo("mt2"), "42 42 0")
confere("segundo depósito", guardar("mt3") and saldo("mt3"), "42 42 0")
confere("item alheio", mover("guardar", "mt2", f'{{"itens": ["{item}"]}}'), "ERRO: O baú mudou")
comprar = "select site.mercado_comprar('{}', {}, {}, {}, 0); select 'comprou'"
confere("não compra o próprio", sql(comprar.format("mt1", anuncio, 30, 30), "site"), "ERRO: Este anúncio é seu")
confere("preço diferente do visto", sql(comprar.format("mt2", anuncio, 1, 30), "site"), "ERRO: O preço mudou")
confere("equipe não compra", sql(comprar.format("mt4", anuncio, 30, 30), "site"), "ERRO: Contas da equipe")
confere("equipe não vende", mover("sacar_joias", "mt4", '{"bencao": 1, "alma": 0}'), "ERRO: Contas da equipe")

# Dois compradores com saldo, ao mesmo tempo, várias tentativas cada: só uma compra passa.
with ThreadPoolExecutor(8) as p:
    r = list(p.map(lambda c: sql(comprar.format(c, anuncio, 30, 30), "site"), ["mt2", "mt3"] * 4))
confere("compra disputada tem um só vencedor", str(r.count("comprou")), "1")
confere("os outros são avisados", str(sum("já foi vendido" in x for x in r)), "7")
dono, outro = ("mt2", "mt3") if itens("mt2", "guardado") else ("mt3", "mt2")
confere("comprador pagou", saldo(dono), "12 12 0")
confere("quem perdeu não pagou", saldo(outro), "42 42 0")
confere("vendedor recebeu", saldo("mt1"), "30 30 0")
confere("item é o mesmo, com o comprador", itens(dono, "guardado")[0], item)
confere("levar para o jogo", mover("sacar_item", dono, f'{{"item": "{item}"}}'), '{"itens": 1}')
confere("opções do item preservadas", sql(f"""select count(*) from data."ItemOptionLink" where "ItemId" = '{item}'"""), "4")
confere("saque acima do saldo", mover("sacar_joias", outro, '{"bencao": 43, "alma": 0}'), "ERRO: Você não tem")
mover("sacar_joias", outro, '{"bencao": 42, "alma": 11}')
confere("saque em pacotes", sql(f"""select string_agg(bencao || '/' || alma, ' ' order by bencao desc, alma desc) from site.mercado_itens('{outro}')""", "site"), "30/0 10/0 1/0 1/0 0/10 0/1")
confere("casas sem sobreposição", sql(f"""select count(distinct i."ItemSlot") from data."Item" i join data."Account" a on a."VaultId" = i."ItemStorageId" where a."LoginName" = '{outro}'"""), "6")

# Baú cheio: nada muda.
sql(f"""insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
  select gen_random_uuid(), a."VaultId", d."Id", s, 1, 0, false, 0, 0 from data."Account" a, config."ItemDefinition" d, generate_series(0, 119) s where a."LoginName" = 'mt1' and d."Group" = 14 and d."Number" = 13""")
confere("baú cheio", mover("sacar_joias", "mt1", '{"bencao": 5, "alma": 0}'), "ERRO: Não há espaço")
confere("baú cheio não desconta", saldo("mt1"), "30 30 0")

confere("entregar Fenrir Coins", sql("select mercado.entregar('Mt4', 'mt2', 50, 'vencedor do evento')"), "Mt2")
confere("tirar mais do que tem", sql("select mercado.entregar('Mt4', 'mt2', -51, 'engano')"), "ERRO: Mt2 só tem 50")
confere("registro das entregas", sql("select mercado.registro('MT2')")[12:], "Mt2 +50, vencedor do evento (Mt4)")
confere("extrato bate com o saldo", sql("""select count(*) from mercado.contas c cross join lateral
  (select coalesce(sum(bencao), 0) b, coalesce(sum(alma), 0) a, coalesce(sum(coins), 0) f from mercado.extrato e where e.conta = c.conta) s
  where (c.bencao, c.alma, c.coins) is distinct from (s.b, s.a, s.f)"""), "0")
for proibido in ("select * from mercado.contas", "select mercado.mover('sacar_joias', 'mt2', '{}')", "select mercado.entregar('a', 'mt2', 1, 'b')", "select mercado.registro('')", 'select * from data."Item"'):
    confere("site sem acesso: " + proibido[:32], sql(proibido, "site"), "ERRO: permission denied")


# ---------- crédito pelo hub (publico/backup/equipe.sql) ----------
def creditar(pedido, pers, qtd, motivo="prova"):
    return sql(f"select personagem || ' ' || coins || ' ' || saldo || ' ' || repetido from equipe.creditar('{pedido}', '{pers}', {qtd}, '{motivo}')", "equipe")


preparar()
um = uuid4()
confere("busca pelo nome", sql("select personagem || ' ' || conta || ' ' || coins from equipe.buscar('MT2')", "equipe"), "Mt2 mt2 0")
confere("busca avisa conta da equipe", sql("select recusa from equipe.buscar('mt4')", "equipe"), "Conta da equipe")
confere("busca curta não lista ninguém", sql("select count(*) from equipe.buscar('m')", "equipe"), "0")
confere("credita", creditar(um, "mt2", 50), "Mt2 50 50 false")
confere("repetir o pedido não credita", creditar(um, "mt2", 50), "Mt2 50 50 true")
confere("pedido reaproveitado com outro valor", creditar(um, "mt2", 60), "ERRO: Este pedido já foi usado")
dois = uuid4()
with ThreadPoolExecutor(8) as p:
    r = list(p.map(lambda _: creditar(dois, "mt3", 30), range(8)))
confere("oito cliques ao mesmo tempo, um crédito", " ".join(sorted(set(r))), "Mt3 30 30 false Mt3 30 30 true")
confere("só um deles valeu", str(sum(x.endswith("false") for x in r)), "1")
tres = uuid4()
confere("tirar mais do que tem", creditar(tres, "mt2", -51), "ERRO: Mt2 só tem 50")
confere("recusa libera o pedido", creditar(tres, "mt2", -20), "Mt2 -20 30 false")
confere("sem motivo", creditar(uuid4(), "mt2", 5, " "), "ERRO: Diga o motivo")
confere("zero", creditar(uuid4(), "mt2", 0), "ERRO: A quantidade")
confere("conta da equipe não recebe", creditar(uuid4(), "mt4", 5), "ERRO: Contas da equipe")
confere("registro", sql("select personagem || ' ' || coins || ' ' || autor from equipe.registro() limit 1", "equipe"), "Mt2 -20 Hub")
confere("extrato bate com o saldo", sql("""select count(*) from mercado.contas c where c.coins <> (select coalesce(sum(coins), 0) from mercado.extrato e where e.conta = c.conta)"""), "0")
for proibido in ("select * from equipe.creditos", "select * from mercado.contas", "select mercado.entregar('a', 'mt2', 1, 'b')", 'select * from data."Account"',
                 "select * from site.personagens_todos"):
    confere("equipe sem acesso: " + proibido[:40], sql(proibido, "equipe"), "ERRO: permission denied")
for proibido in (f"select equipe.creditar('{uuid4()}', 'mt2', 1, 'b')", "select * from equipe.buscar('mt')"):
    confere("site não credita: " + proibido[:30], sql(proibido, "site"), "ERRO: permission denied")
sql("delete from equipe.creditos where personagem like 'Mt%';" + LIMPAR)
print("TUDO OK")
