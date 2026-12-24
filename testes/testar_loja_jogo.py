"""Testa a loja do jogo com jogadores robôs: todos os itens, envio de W Coin, conversão de Fenrir Coins e doação.

Uso: testar_loja_jogo.py <container do banco> <url do site>. Só rodar em cópia de teste, com SITE_PIX_CHAVE preenchida. Precisa da imagem do bot.
"""
import base64
import json
import os
import re
import secrets
import subprocess
import sys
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
MOEDA = {"C": 508, "P": 509, "G": 0}


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def bot(conta, *acoes):
    r = subprocess.run(["docker", "run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, BOT, IP, "45902", "loja", conta, SENHA, conta, *acoes],
                       capture_output=True, text=True, encoding="utf-8", timeout=110)
    assert r.returncode == 0, r.stderr[-600:]
    return r.stdout


def saldos(saida):
    return [tuple(int(float(x)) for x in s.split()) for s in re.findall(r"saldo: (.+)", saida)]


def pacote(chave, aba):
    a = next(i for i, x in enumerate(CONFIG["abas"]) if x["nome"] == aba)
    p = next(p for p in PACOTES if p["chave"] == chave and p["aba"] == a)
    return p["seq"], MOEDA[CONFIG["abas"][a]["moeda"]]


def comprar(chave, aba="W Coin (C)", opcao=0):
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
update data."Account" set "WCoinC" = 100000, "WCoinP" = 100000, "GoblinPoints" = 100000 where "LoginName" in ('{LIA}', '{RUI}');
delete from data."Item" where "ItemStorageId" in (select "InventoryId" from data."Character" where "Name" in ('{LIA}', '{RUI}'));
update data."Character" set "InventoryExtensions" = 3 where "Name" = '{LIA}';
update data."StatAttribute" s set "Value" = "Value" + 500 from data."Character" p, config."AttributeDefinition" d
  where s."CharacterId" = p."Id" and d."Id" = s."DefinitionId" and p."Name" = '{LIA}' and d."Designation" ilike 'Base Strength%';
update data."StatAttribute" s set "Value" = 50 from data."Character" p, config."AttributeDefinition" d
  where s."CharacterId" = p."Id" and d."Id" = s."DefinitionId" and p."Name" = '{LIA}' and d."Designation" ilike 'Level%';""")

# Os que não somam com um já ligado, ou que não servem para esta classe, ficam para depois.
fora = {"selo-ascensao", "selo-divindade", "mestre-ascensao", "aura-ag", "fruta-comando", "fruta-agilidade", "fruta-vitalidade", "fruta-energia"}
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
print(f"ok {len(todos)} itens comprados com W Coin (C) e usados")

efeitos = sql(f"""select string_agg(efeito::text, ',' order by efeito) from loja.efeitos e join data."Character" p on p."Id" = e.personagem where p."Name" = '{LIA}'""")
de_novo = bot(LIA, comprar("selo-riqueza"), usar("selo-riqueza"), comprar("selo-ascensao"), usar("selo-ascensao"), comprar("fruta-comando"), usar("fruta-comando"))
ligados = set(re.findall(r'"efeito","numero":(\d+),"ligado":true', de_novo.split("> ")[0]))
assert ligados == set(efeitos.split(",")), (ligados, efeitos)
assert sql(f"""select round(extract(epoch from ate - now()) / 86400) from loja.efeitos e join data."Character" p on p."Id" = e.personagem where p."Name" = '{LIA}' and efeito = 41""") == "2"
assert "outro efeito que não soma" in de_novo and "Sua classe não usa" in de_novo, de_novo
print(f"ok {len(ligados)} efeitos voltam ao entrar de novo, o mesmo selo soma o prazo e os rivais são recusados")

goblin = [c for lista in CONFIG["categorias"]["goblin"].values() for c in lista]
saida = bot(LIA, *[a for c in goblin[:8] for a in (comprar(c, "Goblin"), usar(c))], comprar("perg-ira", "W Coin (P)"), "saldo")
assert saida.count("compra: 0") == 9 and saida.count("uso: 0") == 8, saida
assert saldos(saida)[-1][1] == 100000 - 150, saldos(saida)
print("ok joias e caixas com Pontos Goblin, e compra com W Coin (P)")

# Caixas em quantidade, com 60 casas livres no inventário: o resto vai para o Baú 1, e se faltar lugar nos dois nada entra nem é gasto.
def caixas(nome, onde):
    dono = f"""(select "VaultId" from data."Account" where "LoginName" = '{nome}')""" if onde == "bau" else f"""(select "InventoryId" from data."Character" where "Name" = '{nome}')"""
    return int(sql(f"""select count(*) from data."Item" i join config."ItemDefinition" d on d."Id" = i."DefinitionId" where i."ItemStorageId" = {dono} and d."Group" = 14 and d."Number" = 11 and i."Level" = 12"""))


MUITAS = "cai" + sufixo
sql(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{MUITAS}', public.crypt('{SENHA}', public.gen_salt('bf', 8)), '', '', now(), 0, 0, '', false)""")
bot(MUITAS, "saldo")
sql(f"""update data."Account" set "GoblinPoints" = 1000000 where "LoginName" = '{MUITAS}';
delete from data."Item" where "ItemStorageId" in (select "InventoryId" from data."Character" where "Name" = '{MUITAS}');
insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
  select gen_random_uuid(), c."InventoryId", d."Id", 12 + n, 1, 0, false, 0, 0 from data."Character" c, config."ItemDefinition" d, generate_series(0, 3) n where c."Name" = '{MUITAS}' and d."Group" = 14 and d."Number" = 13""")
saida = bot(MUITAS, comprar("kundun-5", "Goblin", 36), usar("kundun-5", 36), "saldo")  # a opção de índice q - 1 é a de q caixas
assert "compra: 0" in saida and "uso: 0" in saida and (caixas(MUITAS, "inventario"), caixas(MUITAS, "bau")) == (37, 0), saida
assert saldos(saida)[-1][2] == 1000000 - 37 * 3200, saldos(saida)
saida = bot(MUITAS, comprar("kundun-5", "Goblin", 119), usar("kundun-5", 119), "saldo")
assert "uso: 0" in saida and "97 de 120 foram para o Baú 1" in saida and (caixas(MUITAS, "inventario"), caixas(MUITAS, "bau")) == (60, 97), saida
saida = bot(MUITAS, comprar("kundun-5", "Goblin", 23), usar("kundun-5", 23), usar("kundun-5", 23))
assert "uso: 0" not in saida and "Falta lugar" in saida and (caixas(MUITAS, "inventario"), caixas(MUITAS, "bau")) == (60, 97), saida
assert saldos(bot(MUITAS, "saldo"))[-1][2] == 1000000 - 181 * 3200
print("ok caixas em quantidade: 37 no inventário, 120 divididas com o Baú 1, e sem lugar nada se perde")

seq, moeda = pacote("enviar-500", "Enviar")
antes = saldos(bot(RUI, "saldo"))[0]
envio = bot(LIA, "saldo", f"presente:{seq}:{moeda}:{RUI}", "saldo", f"comprar:{seq}:0:{moeda}", f"presente:{seq}:{moeda}:ninguem", "saldo")
s = saldos(envio)
assert "presente: 0" in envio and "clique em Presente" in envio and s[1][0] == s[0][0] - 500 and s[2] == s[1], envio
recebeu = bot(RUI, "bau", usar("enviar-500"), "saldo", usar("enviar-500"), "saldo")
assert "ganhou:" in recebeu and saldos(recebeu) == [(antes[0] + 500, *antes[1:])] * 2, recebeu
print("ok enviar W Coin: sai de um, entra no outro, uma vez só")
pseq, pmoeda = pacote("perg-ira", "W Coin (P)")
assert "presente: 0" not in bot(LIA, f"presente:{pseq}:{pmoeda}:{RUI}"), "W Coin (P) virou presente"
print("ok W Coin (P) não vira presente")

rui = Navegador(RUI)
codigo, corpo = rui.pedir("doacao", {"reais": 40})
assert (codigo, corpo["coins"]) == (201, 400) and "540540.00" in corpo["codigo"], corpo
numero = corpo["numero"]
codigo, corpo = rui.pedir("doacao", {"reais": 60})  # mudou de ideia: mesmo número, outra faixa
assert (codigo, corpo["numero"], corpo["coins"]) == (201, numero, 660), corpo
assert "Nenhuma doação" in bot(GM, "/doacoes")
assert rui.pedir("doacao/paguei", {"numero": numero})[0] == 200 and rui.pedir("doacao/paguei", {"numero": numero})[0] == 409
assert Navegador(LIA).pedir("doacao/paguei", {"numero": numero})[0] == 409
assert rui.pedir("mercado/conta")[1]["carteira"]["coins"] == 0
assert "Nº" not in bot(RUI, "/doacoes", f"/doacao {numero} sim"), "jogador comum viu as doações"
equipe = bot(GM, "/doacoes", f"/doacao {numero} sim", f"/doacao {numero} sim", "/doacao 999999 sim")
assert f"Nº {numero}: R$ 60,00 de {RUI} por 660" in equipe and f"{RUI}: +660 Fenrir Coins" in equipe and "já foi confirmada" in equipe and "Não existe" in equipe, equipe
assert rui.pedir("doacao/minhas")[1][0]["situacao"] == "confirmada" and rui.pedir("mercado/conta")[1]["carteira"]["coins"] == 660
print("ok doação: o valor define a faixa, e só vira Fenrir Coins quando a equipe confirma, uma vez só")

antes = saldos(bot(RUI, "saldo"))[0]
troca = bot(RUI, *[a for m in "cpg" for a in (comprar(f"troca-{m}-100", "Converter"), usar(f"troca-{m}-100"))], comprar("troca-c-500", "Converter"), "saldo")
assert saldos(troca)[-1] == tuple(x + g for x, g in zip(antes, (1000, 1200, 500))) and "você tem 360" in troca, troca
assert rui.pedir("mercado/conta")[1]["carteira"]["coins"] == 360
print("ok 100 Fenrir Coins viram 1.000 W Coin (C), 1.200 W Coin (P) ou 500 Pontos Goblin, e sem saldo não troca")
print("TUDO OK")
