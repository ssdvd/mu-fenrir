"""Testa a loja do jogo com jogadores robôs: todos os itens, envio e conversão de Fenrir Coins, W Coin antigos e doação.

Uso: testar_loja_jogo.py <container do banco> <url do site>. Só rodar em cópia de teste, com SITE_PIX_CHAVE preenchida. Precisa da imagem do bot.
"""
import base64
import json
import os
import re
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.cookiejar import CookieJar
from pathlib import Path

RAIZ = Path(__file__).parent.parent
sys.path.insert(0, str(RAIZ / "launcher"))
import loja  # noqa: E402

BANCO, SITE = sys.argv[1], sys.argv[2].rstrip("/")
IP, REDE, BOT = os.environ["IP_BOT"], os.environ.get("REDE_BOT", "").split(), os.environ.get("IMAGEM_BOT", "mu-online-carga")
SERIAL = json.loads(base64.b64decode(json.loads((RAIZ / "publico/site/app/estatico/atualizacao/versao.json").read_text())["dados"]))["serial"]
sufixo, SENHA = secrets.token_hex(2), secrets.token_hex(8)
LIA, RUI, GM = "lia" + sufixo, "rui" + sufixo, "gmt" + sufixo
CONFIG, PACOTES, PRODUTOS = loja.montar()
MOEDA = {"C": 508, "G": 0}


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def bot(conta, *acoes):
    r = subprocess.run(["docker", "run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, BOT, IP, "45904", "loja", conta, SENHA, conta, *acoes],
                       capture_output=True, text=True, encoding="utf-8", timeout=110)
    assert r.returncode == 0, r.stderr[-600:]
    return r.stdout


def saldos(saida):
    return [tuple(int(float(x)) for x in s.split()) for s in re.findall(r"saldo: (.+)", saida)]


def pacote(chave, aba):
    a = next(i for i, x in enumerate(CONFIG["abas"]) if x["nome"] == aba)
    p = next(p for p in PACOTES if p["chave"] == chave and p["aba"] == a)
    return p["seq"], MOEDA[CONFIG["abas"][a]["moeda"]]


def comprar(chave, aba="Fenrir Coins", opcao=0):
    seq, moeda = pacote(chave, aba)
    opcoes = PRODUTOS[chave]["opcoes"]
    return f"comprar:{seq}:{opcoes[opcao]['seq'] if len(opcoes) > 1 else 0}:{moeda}"


def usar(chave, opcao=0):
    return f"usar:{PRODUTOS[chave]['opcoes'][opcao]['seq']}"


class Navegador:
    def __init__(self, conta):
        self.abrir = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar())).open
        assert self.pedir("entrar", {"usuario": conta, "senha": SENHA})[0] == 200

    def pedir(self, caminho, dados=None):
        req = urllib.request.Request(f"{SITE}/api/{caminho}", None if dados is None else json.dumps(dados).encode(), {"Content-Type": "application/json", "Origin": SITE})
        try:
            with self.abrir(req, timeout=30) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)


sql("\n".join(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{c}', public.crypt('{SENHA}', public.gen_salt('bf', 8)), '', '', now(), {estado}, 0, '', false);""" for c, estado in ((LIA, 0), (RUI, 0), (GM, 2))))
with ThreadPoolExecutor(3) as p:  # a primeira entrada cria o personagem, com o nome da conta
    inicio = list(p.map(lambda c: bot(c, "saldo"), (LIA, RUI, GM)))
versao = "{}.{}.{}".format(*CONFIG["versao"])
assert f"catalogo: {versao}" in inicio[0] and "abriu: 1" in inicio[0] and saldos(inicio[0]) == [(0, 0, 0)], inicio[0]
print("ok a loja abre com o catálogo", versao)

# Inventário grande e vazio, para caber tudo. Força alta, para a fruta ter o que devolver.
sql(f"""update data."Character" set "CharacterStatus" = 32 where "Name" = '{GM}';
update data."Account" set "WCoinC" = 1001, "WCoinP" = 1200, "GoblinPoints" = 100000 where "LoginName" in ('{LIA}', '{RUI}');
delete from data."Item" where "ItemStorageId" in (select "InventoryId" from data."Character" where "Name" in ('{LIA}', '{RUI}'));
update data."Character" set "InventoryExtensions" = 3 where "Name" = '{LIA}';
update data."StatAttribute" s set "Value" = "Value" + 500 from data."Character" p, config."AttributeDefinition" d
  where s."CharacterId" = p."Id" and d."Id" = s."DefinitionId" and p."Name" = '{LIA}' and d."Designation" ilike 'Base Strength%';
update data."StatAttribute" s set "Value" = 50 from data."Character" p, config."AttributeDefinition" d
  where s."CharacterId" = p."Id" and d."Id" = s."DefinitionId" and p."Name" = '{LIA}' and d."Designation" ilike 'Level%';""")

# Quem tinha W Coin: vira Fenrir Coin ao entrar, uma vez só. 1.001 (C) e 1.200 (P) são 10,01 + 10, que sobe para 21.
convertidos = bot(LIA, "/vip", "/vip", "/vip", "/vip", "saldo")
assert saldos(convertidos)[-1] == (21, 0, 100000) and "viraram 21 Fenrir Coins" in convertidos, convertidos
sql(f"""update data."Account" set "WCoinC" = 1001 where "LoginName" = '{LIA}'""")  # como se o jogo tivesse caído antes de gravar o zero
assert saldos(bot(LIA, "/vip", "/vip", "saldo"))[-1] == (21, 0, 100000)
assert sql(f"""select "WCoinC" + "WCoinP" from data."Account" where "LoginName" = '{LIA}'""") == "0"
sql(f"""select loja.creditar("Id", 100000, 'teste') from data."Account" where "LoginName" in ('{LIA}', '{RUI}')""")
print("ok W Coin antigos viram Fenrir Coins uma vez só")

# Os que não somam com um já ligado, ou que não servem para esta classe, ficam para depois.
# A Expansão do Baú só vende para quem tem os 10 baús: quem testa é o testar_baus.py.
fora = {"bau", "selo-ascensao", "selo-divindade", "mestre-ascensao", "aura-ag"}
todos = [c for lista in CONFIG["categorias"]["normal"].values() for c in lista if c not in fora]
erros = []
for i in range(0, len(todos), 9):
    grupo = todos[i:i + 9]
    saida = bot(LIA, *[a for c in grupo for a in (comprar(c), usar(c))])
    blocos = re.split(r"^> ", saida, flags=re.M)[1:]
    for c, compra, uso in zip(grupo, blocos[::2], blocos[1::2]):
        if "compra: 0" not in compra or "uso: 0" not in uso:
            erros.append((c, compra, uso))
assert not erros, erros
print(f"ok {len(todos)} itens comprados com Fenrir Coins e usados")

assert sql(f"""select sum(s."Value" - a."BaseValue") from data."StatAttribute" s join data."Character" c on c."Id" = s."CharacterId" join config."StatAttributeDefinition" a
  on a."CharacterClassId" = c."CharacterClassId" and a."AttributeId" = s."DefinitionId" where a."IncreasableByPlayer" and c."Name" = '{LIA}'""") == "0", "sobrou ponto nos atributos"
assert int(sql(f"""select "LevelUpPoints" from data."Character" where "Name" = '{LIA}'""")) >= 2500 + 500, "o Reset de Pontos não devolveu tudo"
print("ok Reset de Pontos: todos os atributos no começo e os pontos de volta")
# As frutas de um atributo saíram da venda, mas a comprada antes ainda se usa; a de Comando é recusada, porque a classe não é a dela.
assert not [p for p in PACOTES if p["chave"].startswith("fruta-")]
sql(f"""insert into data."CashShopStorageItem" ("Id", "AccountId", "ProductSequence", "PriceSequence", "IsGift", "AddedAt")
  select gen_random_uuid(), "Id", {PRODUTOS["fruta-comando"]["seq"]}, {PRODUTOS["fruta-comando"]["opcoes"][0]["seq"]}, false, now() from data."Account" where "LoginName" = '{LIA}'""")
efeitos = sql(f"""select string_agg(efeito::text, ',' order by efeito) from loja.efeitos e join data."Character" p on p."Id" = e.personagem where p."Name" = '{LIA}'""")
de_novo = bot(LIA, comprar("selo-riqueza"), usar("selo-riqueza"), comprar("selo-ascensao"), usar("selo-ascensao"), usar("fruta-comando"))
ligados = set(re.findall(r'"efeito","numero":(\d+),"ligado":true', de_novo.split("> ")[0]))
assert ligados == set(efeitos.split(",")), (ligados, efeitos)
assert sql(f"""select round(extract(epoch from ate - now()) / 86400) from loja.efeitos e join data."Character" p on p."Id" = e.personagem where p."Name" = '{LIA}' and efeito = 41""") == "2"
assert "outro efeito que não soma" in de_novo and "Sua classe não usa" in de_novo, de_novo
print(f"ok {len(ligados)} efeitos voltam ao entrar de novo, o mesmo selo soma o prazo e os rivais são recusados")

# Prazos: só 1 dia à venda, o de 30 comprado antes ainda se usa, e o anel vale 24 horas do relógio, sem gastar.
assert all(o["dias"] in (0, 1) for p in PACOTES for o in PRODUTOS[p["chave"]]["opcoes"])
do_rui = f"""(select "Id" from data."Character" where "Name" = '{RUI}')"""
velho = PRODUTOS["selo-riqueza"]["guardadas"][1]
assert (velho["seq"], velho["dias"]) == (3092, 30), velho  # o número de quando estava à venda
sql(f"""insert into data."CashShopStorageItem" ("Id", "AccountId", "ProductSequence", "PriceSequence", "IsGift", "AddedAt")
  select gen_random_uuid(), "Id", {PRODUTOS["selo-riqueza"]["seq"]}, {velho["seq"]}, false, now() from data."Account" where "LoginName" = '{RUI}'""")
saida = bot(RUI, f"usar:{velho['seq']}", f"comprar:9000:{velho['seq']}:508", comprar("anel-panda"), usar("anel-panda"), *["/vip"] * 6)
assert "uso: 0" in saida and saida.count("compra: 0") == 1, saida
assert sql(f"select round(extract(epoch from ate - now()) / 86400) from loja.efeitos where personagem = {do_rui} and efeito = 41") == "30"
do_anel = f"""from data."Item" i, config."ItemDefinition" d, data."Character" c where d."Id" = i."DefinitionId" and i."ItemStorageId" = c."InventoryId" and c."Name" = '{RUI}' and d."Group" = 13 and d."Number" = 76"""
falta, gasto = sql(f"""select i."PetExperience" - extract(epoch from now())::int, i."Durability"::int {do_anel}""").split("|")
assert 86000 < int(falta) <= 86400 and int(gasto) >= 255, (falta, gasto)
sql(f"""update data."Item" set "ItemSlot" = 10, "PetExperience" = extract(epoch from now())::int + 25, "Durability" = 200 where "Id" = (select i."Id" {do_anel})""")  # vestido, gasto e quase no fim
saida = bot(RUI, *["/vip"] * 3)
assert int(float(sql(f"""select i."Durability" {do_anel}"""))) == 255, "o anel vestido gastou"
time.sleep(25)  # vence com o jogador fora
saida = bot(RUI, *["/vip"] * 3)
assert "as 24 horas acabaram" in saida and sql(f"select count(*) {do_anel}") == "0", saida
print("ok prazos: só 1 dia à venda, o antigo de 30 vale, e o anel dura 24 horas do relógio sem gastar")

sql(f"delete from loja.efeitos where personagem = {do_rui}")
saida = bot(RUI, comprar("kit-pvp"), usar("kit-pvp"), "/vip", usar("kit-pvp"))
assert saida.count("uso: 0") == 1, saida
assert sql(f"select string_agg(efeito || '@' || round(extract(epoch from ate - now()) / 3600), ' ' order by efeito) from loja.efeitos where personagem = {do_rui}") == "44@24 45@24 48@24 89@24 90@24", saida
print("ok Kit PvP: um uso liga os cinco pergaminhos por 24 horas")

em_pontos = {k: (x["opcoes"], PRODUTOS[k.replace("g-", "", 1) if k.startswith("g-") else k.replace("kit-goblin-", "kit-")]["opcoes"]) for k, x in PRODUTOS.items() if k.startswith(("g-", "kit-goblin-"))}
assert len(em_pontos) == 29 and all([o["preco"] for o in g] == [150 * o["preco"] for o in c] for g, c in em_pontos.values()), em_pontos
saida = bot(RUI, "saldo", comprar("g-kit-pvp", "Goblin"), usar("g-kit-pvp"), comprar("g-demonio", "Goblin"), usar("g-demonio"), "saldo")
assert saida.count("uso: 0") == 2 and saldos(saida)[0][2] - saldos(saida)[-1][2] == 3000 + 750, saida
print("ok buffs e mascotes por Pontos Goblin, a 150 por Fenrir Coin")

goblin = [c for lista in CONFIG["categorias"]["goblin"].values() for c in lista]
saida = bot(LIA, *[a for c in goblin[:8] for a in (comprar(c, "Goblin"), usar(c))])
assert saida.count("compra: 0") == 8 and saida.count("uso: 0") == 8, saida
print("ok joias e caixas com Pontos Goblin")

# Kits de caixas, com 60 casas livres no inventário: o resto vai para o Baú 1, e se faltar lugar nos dois nada entra nem é gasto.
def caixas(nome, onde):
    dono = f"""(select "VaultId" from data."Account" where "LoginName" = '{nome}')""" if onde == "bau" else f"""(select "InventoryId" from data."Character" where "Name" = '{nome}')"""
    return int(sql(f"""select count(*) from data."Item" i join config."ItemDefinition" d on d."Id" = i."DefinitionId" where i."ItemStorageId" = {dono} and d."Group" = 14 and d."Number" = 11 and i."Level" = 12"""))


MUITAS = "cai" + sufixo
sql(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{MUITAS}', public.crypt('{SENHA}', public.gen_salt('bf', 8)), '', '', now(), 0, 0, '', false)""")
bot(MUITAS, "saldo")
sql(f"""select loja.creditar("Id", 1000, 'teste') from data."Account" where "LoginName" = '{MUITAS}'; update data."Account" set "GoblinPoints" = 10000 where "LoginName" = '{MUITAS}';
delete from data."Item" where "ItemStorageId" in (select "InventoryId" from data."Character" where "Name" = '{MUITAS}');
insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
  select gen_random_uuid(), c."InventoryId", d."Id", 12 + n, 1, 0, false, 0, 0 from data."Character" c, config."ItemDefinition" d, generate_series(0, 3) n where c."Name" = '{MUITAS}' and d."Group" = 14 and d."Number" = 13""")
saida = bot(MUITAS, comprar("kit-kundun-5", opcao=1), usar("kit-kundun-5", 1), "saldo")
assert "compra: 0" in saida and "uso: 0" in saida and (caixas(MUITAS, "inventario"), caixas(MUITAS, "bau")) == (60, 0), saida
assert saldos(saida)[-1] == (1000 - 75, 0, 10000), saldos(saida)
saida = bot(MUITAS, comprar("kit-goblin-kundun-5", "Goblin"), usar("kit-goblin-kundun-5"), "saldo")
assert "20 de 20 foram para o Baú 1" in saida and (caixas(MUITAS, "inventario"), caixas(MUITAS, "bau")) == (60, 20) and saldos(saida)[-1] == (925, 0, 5500), saida
# Comprado avulso antes dos kits e ainda não usado: 97 caixas, que cabem no baú, e mais 60, que já não cabem.
avulsas = PRODUTOS["kundun-5"]
assert "kundun-5" not in {p["chave"] for p in PACOTES}
sql(f"""insert into data."CashShopStorageItem" ("Id", "AccountId", "ProductSequence", "PriceSequence", "IsGift", "AddedAt")
  select gen_random_uuid(), "Id", {avulsas["seq"]}, {avulsas["opcoes"][96]["seq"]}, false, now() from data."Account" where "LoginName" = '{MUITAS}'""")
saida = bot(MUITAS, usar("kundun-5", 96))
assert "uso: 0" in saida and "97 de 97 foram para o Baú 1" in saida and (caixas(MUITAS, "inventario"), caixas(MUITAS, "bau")) == (60, 117), saida
saida = bot(MUITAS, comprar("kit-kundun-5", opcao=0), usar("kit-kundun-5"), usar("kit-kundun-5"), "saldo")
assert "uso: 0" not in saida and "Falta lugar" in saida and (caixas(MUITAS, "inventario"), caixas(MUITAS, "bau")) == (60, 117) and saldos(saida)[-1][0] == 895, saida
print("ok kits de caixas: 60 no inventário, o resto no Baú 1, sem lugar nada se perde, e as avulsas de antes ainda se usam")

seq, moeda = pacote("enviar-500", "Enviar")
antes = saldos(bot(RUI, "saldo"))[0]
envio = bot(LIA, "saldo", f"presente:{seq}:{moeda}:{RUI}", "saldo", f"comprar:{seq}:0:{moeda}", f"presente:{seq}:{moeda}:ninguem", "saldo")
s = saldos(envio)
assert "presente: 0" in envio and "clique em Presente" in envio and s[1][0] == s[0][0] - 5 and s[2] == s[1], envio
recebeu = bot(RUI, "bau", usar("enviar-500"), "saldo", usar("enviar-500"), "saldo")
assert "ganhou:" in recebeu and set(saldos(recebeu)) == {(antes[0] + 5, *antes[1:])}, recebeu  # usar já mostra o saldo novo
print("ok enviar Fenrir Coins: sai de um, entra no outro, uma vez só")
# Pacotes de moeda comprados antes da moeda única e ainda não usados: saíram das abas, mas rendem o mesmo valor em Fenrir Coins.
for chave in ("troca-c-100", "troca-p-100"):
    x = PRODUTOS[chave]
    sql(f"""insert into data."CashShopStorageItem" ("Id", "AccountId", "ProductSequence", "PriceSequence", "IsGift", "AddedAt")
      select gen_random_uuid(), "Id", {x["seq"]}, {x["opcoes"][0]["seq"]}, false, now() from data."Account" where "LoginName" = '{RUI}'""")
velhos = bot(RUI, "saldo", usar("troca-c-100"), usar("troca-p-100"), "saldo", "comprar:9000:3540:508")
s0, s1 = saldos(velhos)[0], saldos(velhos)[-1]
assert s1[0] == s0[0] + 20 and "compra: 0" not in velhos, velhos
print("ok pacotes antigos de W Coin rendem Fenrir Coins, e não estão mais à venda")

# VIP: só por Pix no site. O comprado na loja antes disso e ainda não usado continua valendo os 30 dias.
assert "vip" not in {p["chave"] for p in PACOTES}
no_site, x = Navegador(RUI), PRODUTOS["vip"]
antes = saldos(bot(RUI, "saldo", f"comprar:9000:{x['opcoes'][0]['seq']}:508", "saldo"))
assert antes[0] == antes[1], antes
sem = bot(RUI, "/vip", "/post oi", "/world oi", "/pkclear", "/resetstats", "/reset")
assert "não é VIP" in sem and sem.count("é só para VIP") == 5 and "resta 8 h de 8 h" in sem, sem
sql(f"""insert into data."CashShopStorageItem" ("Id", "AccountId", "ProductSequence", "PriceSequence", "IsGift", "AddedAt")
  select gen_random_uuid(), "Id", {x["seq"]}, {x["opcoes"][0]["seq"]}, false, now() from data."Account" where "LoginName" = '{RUI}'""")
com = bot(RUI, usar("vip"), usar("vip"), "/vip", "/pkclear", "/reset")
assert "Sua conta é VIP até" in com and "resta 16 h de 16 h" in com and "Você não é PK" in com and "Volte no nível 380" in com, com
prazos = f"""select string_agg(split_part(d."Designation", '||', 1) || '=' || g."Value" || '@' || round(extract(epoch from g."ValidUntil" - now()) / 86400), ' ' order by 1)
  from data."AccountAttributeGrant" g join config."AttributeDefinition" d on d."Id" = g."AttributeId" join data."Account" a on a."Id" = g."AccountId" where a."LoginName" = '{RUI}'"""
assert sorted(sql(prazos).split(" ")) == sorted("Bonus Experience Rate=0.25@30 Is VIP=1@30".split(" ")), sql(prazos)
assert no_site.pedir("vip", {"reais": 1})[0] == 409  # o preço é o do site, não o que chega
codigo, corpo = no_site.pedir("vip", {"reais": 50})
assert (codigo, corpo["dias"]) == (201, 30) and "540550.00" in corpo["codigo"] and "coins" not in corpo, corpo
n = corpo["numero"]
assert no_site.pedir("doacao/paguei", {"numero": n})[0] == 200
equipe = bot(GM, "/doacoes", f"/doacao {n} sim", f"/doacao {n} sim")
assert f"Nº {n}: R$ 50,00 de {RUI} por VIP de 30 dias" in equipe and f"{RUI}: +30 dias de VIP" in equipe and "já foi confirmada" in equipe, equipe
minha = no_site.pedir("doacao/minhas")[1][0]
assert (minha["situacao"], minha["dias"], minha["coins"]) == ("confirmada", 30, 0) and no_site.pedir("vip/meu")[1]["ate"], minha
assert saldos(bot(RUI, "saldo"))[0] == antes[0], "o VIP mexeu nas Fenrir Coins"
assert sorted(sql(prazos).split(" ")) == sorted("Bonus Experience Rate=0.25@60 Is VIP=1@60".split(" ")), sql(prazos)
print("ok VIP: não se compra com Fenrir Coins, o antigo ainda se usa, uma vez só, e o do site soma sem mexer no saldo")

rui = Navegador(RUI)
codigo, corpo = rui.pedir("doacao", {"reais": 40})
assert (codigo, corpo["coins"]) == (201, 40) and "540540.00" in corpo["codigo"], corpo
numero = corpo["numero"]
codigo, corpo = rui.pedir("doacao", {"reais": 60})  # mudou de ideia: mesmo número, outra faixa
assert (codigo, corpo["numero"], corpo["coins"]) == (201, numero, 66), corpo
assert "Nenhuma doação" in bot(GM, "/doacoes")
assert rui.pedir("doacao/paguei", {"numero": numero})[0] == 200 and rui.pedir("doacao/paguei", {"numero": numero})[0] == 409
assert Navegador(LIA).pedir("doacao/paguei", {"numero": numero})[0] == 409
tinha = rui.pedir("mercado/conta")[1]["carteira"]["coins"]
assert "Nº" not in bot(RUI, "/doacoes", f"/doacao {numero} sim"), "jogador comum viu as doações"
equipe = bot(GM, "/doacoes", f"/doacao {numero} sim", f"/doacao {numero} sim", "/doacao 999999 sim")
assert f"Nº {numero}: R$ 60,00 de {RUI} por 66" in equipe and f"{RUI}: +66 Fenrir Coins" in equipe and "já foi confirmada" in equipe and "Não existe" in equipe, equipe
assert rui.pedir("doacao/minhas")[1][0]["situacao"] == "confirmada" and rui.pedir("mercado/conta")[1]["carteira"]["coins"] == tinha + 66
print("ok doação: o valor define a faixa, e só vira Fenrir Coins quando a equipe confirma, uma vez só")

antes = saldos(bot(RUI, "saldo"))[0]
assert antes[0] == tinha + 66, (antes, tinha)
troca = bot(RUI, comprar("troca-g-100", "Converter"), usar("troca-g-100"), "saldo")
assert saldos(troca)[-1] == (antes[0] - 10, 0, antes[2] + 500), troca
sql(f"""update mercado.contas set coins = 4 where conta = (select "Id" from data."Account" where "LoginName" = '{RUI}')""")
assert "compra: 0" not in (pobre := bot(RUI, comprar("troca-g-50", "Converter"), "saldo")) and "você tem 4" in pobre and saldos(pobre)[-1][0] == 4, pobre
print("ok 10 Fenrir Coins viram 500 Pontos Goblin, e sem saldo não troca")
assert sql("""select count(*) from data."Account" where "WCoinC" <> 0 and "LoginName" like '%""" + sufixo + "'") == "0"
print("TUDO OK")
