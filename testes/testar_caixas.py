"""Testa no jogo as fitas, os chocolates e a Caixa da Sorte: o que sai de cada caixa e quem ganha fita nos eventos. Uso: testar_caixas.py <container do banco> [--eventos]

As chances são medidas em testes/fases, e o chocolate dos bosses, em testar_bosses.py. As contas são criadas direto no banco.
Os eventos correm de verdade, com os tempos no mínimo, pelo plugin de teste (testes/espia). Só rodar em cópia de teste. Precisa da imagem do bot (testes/carga).
"""
import base64
import json
import os
import secrets
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BANCO = sys.argv[1]
IP, REDE = os.environ["IP_BOT"], os.environ.get("REDE_BOT", "").split()
BOT = os.environ.get("IMAGEM_BOT", "mu-online-carga")
SERIAL = json.loads(base64.b64decode(json.loads((Path(__file__).parent.parent / "publico/site/app/estatico/atualizacao/versao.json").read_text())["dados"]))["serial"]
SENHA, sufixo = secrets.token_hex(8), secrets.token_hex(2)
JOIAS = {"12-15", "14-13", "14-14", "14-16", "14-22", "14-42", "14-31"}
ANEIS = {f"13-{n}" for n in (8, 9, 12, 13, 21, 22, 23, 24, 25, 26, 27, 28)}
FITAS = "((12, 32), (12, 33), (12, 34))"
CAIXAS = {"Caixa da Sorte": (14, 11, 0), "chocolate rosa": (14, 32, 0), "chocolate vermelho": (14, 33, 0), "chocolate azul": (14, 34, 0), "doces lilás": (14, 32, 1),
          "doces laranja": (14, 33, 1), "doces azul-marinho": (14, 34, 1), "fita vermelha": (12, 32, 0), "fita verde": (12, 33, 0), "fita azul": (12, 34, 0)}
CADA = 10


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def jogar(nome, *passos):
    r = subprocess.run(["docker", "run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, BOT, IP, "45904", "itens", nome, SENHA, nome, *passos],
                       capture_output=True, text=True, encoding="utf-8", timeout=240)
    assert r.returncode == 0, (r.stdout + r.stderr)[-900:]
    return r.stdout


def mochila(nome):
    return f"""(select "InventoryId" from data."Character" where "Name" = '{nome}')"""


def fitas(nome):
    return int(sql(f"""select count(*) from data."Item" i join config."ItemDefinition" d on d."Id" = i."DefinitionId" where i."ItemStorageId" = {mochila(nome)} and (d."Group", d."Number") in {FITAS}"""))


nomes = ["cx" + sufixo + str(n) for n in range(3)]
for nome in nomes:
    sql(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
      values (gen_random_uuid(), '{nome}', public.crypt('{SENHA}', public.gen_salt('bf', 6)), '', '', now(), 2, 0, '', false)""")
with ThreadPoolExecutor(3) as fila:
    list(fila.map(lambda n: jogar(n, "esperar:500"), nomes))


def chao_livre(mapa):
    t = bytes.fromhex(sql(f"""select encode("TerrainData", 'hex') from config."GameMapDefinition" where "Number" = {mapa} and "Discriminator" = 0"""))[3:]
    return next((x, y) for x in range(235, 20, -1) for y in range(235, 20, -1) if not any(t[a + b * 256] for a in range(x - 4, x + 5) for b in range(y - 4, y + 5)))


for nome, mapa in zip(nomes, (45, 46, 30)):  # game master, forte e cada um em um mapa: ninguém vê o que é do outro no chão
    x, y = chao_livre(mapa)
    sql(f"""update data."Character" set "CharacterStatus" = 32, "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = {mapa} and "Discriminator" = 0),
      "PositionX" = {x}, "PositionY" = {y} where "Name" = '{nome}';
    update data."StatAttribute" s set "Value" = 32767 from config."AttributeDefinition" a, data."Character" c where a."Id" = s."DefinitionId" and c."Id" = s."CharacterId"
      and c."Name" = '{nome}' and split_part(a."Designation", '||', 1) in ('Base Vitality', 'Base Agility', 'Current Health');
    delete from data."Item" where "ItemSlot" >= 12 and "ItemStorageId" = {mochila(nome)}""")


def encher(nome, grupo, numero, nivel, quantas):
    sql(f"""delete from data."Item" where "ItemSlot" >= 12 and "ItemStorageId" = {mochila(nome)};
    insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
      select gen_random_uuid(), {mochila(nome)}, d."Id", 12 + i, 1, {nivel}, false, 0, 0 from config."ItemDefinition" d, generate_series(0, {quantas - 1}) i
      where d."Group" = {grupo} and d."Number" = {numero}""")


def abrir(nome, caixa):
    grupo, numero, nivel = CAIXAS[caixa]
    encher(nome, grupo, numero, nivel, CADA)
    saida = jogar(nome, *(f"largar:{12 + i}" for i in range(CADA)), "esperar:800")
    itens = [json.loads(l) for l in saida.splitlines() if l.startswith('{"item"')]
    vistos = {i["item"] for i in itens}
    sobrou = sql(f"""select count(*) from data."Item" where "ItemSlot" >= 12 and "ItemStorageId" = {mochila(nome)}""")
    assert sobrou == "0" and "zen" not in saida.splitlines(), (caixa, sobrou, saida[-600:])
    if (grupo, numero) in ((14, 11), (14, 32)):
        assert vistos <= JOIAS and CADA <= len(itens) <= 5 * CADA and all(i["nivel"] == 0 for i in itens), (caixa, itens)
    elif (grupo, numero) == (14, 33):
        assert vistos <= ANEIS and len(itens) == CADA and all(i["excelentes"] and i["nivel"] <= 4 for i in itens), (caixa, itens)
    else:
        assert len(itens) == CADA and all(i["excelentes"] and i["nivel"] == 0 and int(i["item"].split("-")[0]) <= 11 for i in itens), (caixa, itens)
    return f"{caixa}: {len(itens)}"


def turno(n):
    return [abrir(nomes[n], c) for c in list(CAIXAS)[n::3]]


if "--eventos" not in sys.argv:
    with ThreadPoolExecutor(3) as fila:
        print(f"ok {CADA} de cada caixa, itens no chão, sem Zen e sem item normal:", "; ".join(sum(fila.map(turno, range(3)), [])), flush=True)


def limpar():
    for nome in nomes:
        sql(f"""delete from data."Item" where "ItemSlot" >= 12 and "ItemStorageId" = {mochila(nome)}""")


def correr(*roteiros):
    limpar()
    with ThreadPoolExecutor(3) as fila:
        saidas = list(fila.map(lambda r: jogar(*r), [(n, *r) for n, r in zip(nomes, roteiros)]))
    return saidas, [fitas(n) for n in nomes]


# Blood Castle: o primeiro devolve a arma, o segundo é do grupo dele e o terceiro joga sozinho.
saidas, ganhas = correr(("esperar:4000", f"dizer:/espia grupo {nomes[1]}", "esperar:1000", "dizer:/espia evento BloodCastle 1", "esperar:20000", "dizer:/espia arcanjo", "esperar:85000"),
                   ("esperar:7000", "dizer:/espia evento BloodCastle 1", "esperar:100000"), ("esperar:7000", "dizer:/espia evento BloodCastle 1", "esperar:100000"))
assert ganhas == [1, 1, 0], ("Blood Castle", ganhas, saidas)
print("ok Blood Castle: uma fita para quem devolveu a arma e uma para o companheiro de grupo; nenhuma para quem não era do grupo", flush=True)

# Devil Square: o primeiro mata, o segundo fica parado. Ao mesmo tempo, o terceiro fica de pé no Chaos Castle.
saidas, ganhas = correr(("dizer:/espia evento DevilSquare 1", "esperar:72000", "dizer:/killall", "esperar:4000", "dizer:/killall", "esperar:32000"),
                   ("dizer:/espia evento DevilSquare 1", "esperar:108000"), ("dizer:/espia evento ChaosCastle 1", "esperar:108000"))
assert ganhas == [1, 0, 2], ("Devil Square e Chaos Castle", ganhas, saidas)
print("ok Devil Square: uma fita para quem fez pontos e nenhuma para quem ficou parado. Chaos Castle: duas para o vencedor", flush=True)
