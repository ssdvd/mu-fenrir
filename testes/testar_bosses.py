"""Testa o prêmio dos bosses: as Caixas de Kundun, o drop especial, nenhum Zen e o tempo de renascimento. Uso: testar_bosses.py <container do banco>

Três game masters matam os bosses, um de cada vez, em mapas sem outros monstros. As contas são criadas direto no banco.
O item da missão do nível 380 não é provado aqui, só a chance dele no banco. Só rodar em cópia de teste, na fase 1. Precisa da imagem do bot (testes/carga).
"""
import base64
import json
import os
import re
import secrets
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BANCO = sys.argv[1]
RAIZ = Path(__file__).parent.parent
IP, REDE = os.environ["IP_BOT"], os.environ.get("REDE_BOT", "").split()
BOT = os.environ.get("IMAGEM_BOT", "mu-online-carga")
SERIAL = json.loads(base64.b64decode(json.loads((RAIZ / "publico/site/app/estatico/atualizacao/versao.json").read_text())["dados"]))["serial"]
SENHA, sufixo = secrets.token_hex(8), secrets.token_hex(2)
JOIAS = {"14-13", "14-14", "14-16", "14-22"}
# monstro: caixas, nível da caixa, joias, Pedras Preciosas, excelentes certos, e se pode vir mais um por sorteio. Na fase 1, ancient, Fenrir e socket são excelentes.
BOSSES = {38: (3, 2, 1, 0, 0, 0), 49: (3, 3, 0, 0, 0, 1), 59: (4, 4, 0, 0, 0, 1), 161: (3, 1, 1, 0, 0, 0), 181: (4, 2, 1, 0, 0, 0), 189: (5, 3, 1, 0, 0, 0),
          197: (6, 4, 0, 0, 1, 1), 267: (7, 5, 0, 0, 1, 1), 338: (8, 5, 0, 0, 1, 1), 275: (10, 5, 0, 0, 1, 1), 295: (20, 5, 3, 0, 1, 1), 459: (20, 5, 3, 0, 2, 1),
          362: (4, 5, 1, 0, 0, 0), 363: (4, 5, 1, 0, 0, 0), 361: (12, 5, 0, 3, 1, 0), 349: (12, 5, 2, 0, 2, 0),
          44: (2, 2, 1, 0, 0, 0), 135: (3, 3, 1, 0, 0, 0), 54: (1, 1, 0, 0, 0, 0), 81: (1, 2, 0, 0, 0, 0), 83: (1, 3, 0, 0, 0, 0), 82: (1, 5, 0, 0, 0, 0)}
# Bônus raro: rosa ou vermelha nos três de campo, azul nos mais difíceis. Os outros nunca deixam.
CHOCOLATES = {n: {"14-32", "14-33"} for n in (38, 49, 59)} | {n: {"14-34"} for n in (267, 338, 275, 295, 459)}
DA_MISSAO = {63: "Flame of Death Beam Knight", 309: "Horn of Hell Maine", 77: "Feather of Dark Phoenix"}


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def jogar(nome, *passos):
    r = subprocess.run(["docker", "run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, BOT, IP, "45904", "itens", nome, SENHA, nome, *passos],
                       capture_output=True, text=True, encoding="utf-8", timeout=100)
    assert r.returncode == 0, (r.stdout + r.stderr)[-900:]
    return r.stdout


def chao_livre(mapa):
    """Uma casa com o chão em volta livre e fora de cidade."""
    t = bytes.fromhex(sql(f"""select encode("TerrainData", 'hex') from config."GameMapDefinition" where "Number" = {mapa} and "Discriminator" = 0"""))[3:]
    return next((x, y) for x in range(20, 235) for y in range(20, 235) if not any(t[a + b * 256] for a in range(x - 4, x + 5) for b in range(y - 4, y + 5)))


assert sql("select fase from fases.estado") == "1", "o teste espera a fase 1"
tempos = dict(l.split("|") for l in sql("""select "Number", "RespawnDelay" from config."MonsterDefinition" where "Number" in (38, 49, 59, 63, 77, 295, 309)""").splitlines())
assert tempos == {"38": "00:30:00", "49": "00:30:00", "59": "01:00:00", "63": "00:02:30", "77": "00:00:15", "295": "12:00:00", "309": "00:02:30"}, tempos
print("ok renascimento: Balrog e Hydra em 30 min, Zaikan em 1 h, e os da missão como antes")

nomes = {n: "bos" + sufixo + str(n) for n in range(3)}
for nome in nomes.values():
    sql(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
      values (gen_random_uuid(), '{nome}', public.crypt('{SENHA}', public.gen_salt('bf', 6)), '', '', now(), 2, 0, '', false)""")
with ThreadPoolExecutor(3) as fila:
    list(fila.map(lambda n: jogar(n, "esperar:500"), nomes.values()))
for n, mapa in enumerate((45, 46, 30)):
    x, y = chao_livre(mapa)
    sql(f"""update data."Character" set "CharacterStatus" = 32, "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = {mapa} and "Discriminator" = 0),
      "PositionX" = {x}, "PositionY" = {y} where "Name" = '{nomes[n]}';
    update data."StatAttribute" s set "Value" = 32767 from config."AttributeDefinition" a, data."Character" c where a."Id" = s."DefinitionId" and c."Id" = s."CharacterId"
      and c."Name" = '{nomes[n]}' and split_part(a."Designation", '||', 1) in ('Base Vitality', 'Base Agility', 'Current Health')""")


def matar(nome, monstro):
    saida = jogar(nome, f"dizer:/createmonster {monstro}", "esperar:1500", "dizer:/killall", "esperar:2500")
    return [json.loads(l) for l in saida.splitlines() if l.startswith('{"item"')], len(re.findall("^zen$", saida, re.M)), saida


def conferir(nome, monstro):
    itens, zen, saida = matar(nome, monstro)
    caixas, nivel, joias, pedras, excelentes, sorteio = BOSSES[monstro]
    vistas = Counter(i["nivel"] - 7 for i in itens if i["item"] == "14-11")
    doces = [i["item"] for i in itens if i["item"] in ("14-32", "14-33", "14-34")]
    assert len(doces) <= 1 and set(doces) <= CHOCOLATES.get(monstro, set()), (monstro, doces)
    outros = [i for i in itens if i["item"] not in ("14-11", "14-32", "14-33", "14-34")]
    da_vez = JOIAS | {"12-15"} if monstro == 44 else {"14-13"} if monstro == 135 else JOIAS
    exc = [i for i in outros if i["excelentes"]]
    assert vistas == {nivel: caixas} and not zen, (monstro, vistas, zen, saida[-600:])
    assert sum(i["item"] in da_vez for i in outros) == joias and sum(i["item"] == "14-41" for i in outros) == pedras, (monstro, outros)
    assert excelentes <= len(exc) <= excelentes + sorteio and len(outros) == joias + pedras + len(exc), (monstro, outros)
    assert not any(i["ancient"] or i["socket"] for i in outros), (monstro, outros)
    return f"{monstro}: {caixas} da +{nivel}" + (f" e {len(outros)}" if outros else "")


def turno(n):
    return [conferir(nomes[n], m) for m in list(BOSSES)[n::3]]


with ThreadPoolExecutor(3) as fila:
    feitos = sorted(sum(fila.map(turno, nomes), []), key=lambda t: int(t.split(":")[0]))
assert len(feitos) == len(BOSSES)
print(f"ok {len(feitos)} bosses, sem Zen e com as caixas certas:", "; ".join(feitos))



def chocolates(par):
    """Vinte mortes por vez até sair cada cor. Com 5% para cada uma, 200 mortes sem ela são 1 em 28 mil."""
    n, monstro = par
    vieram = Counter()
    for vez in range(1, 11):
        saida = jogar(nomes[n], *[f"dizer:/createmonster {monstro}"] * 20, "esperar:1500", "dizer:/killall", "esperar:4000")
        vieram += Counter(i["item"] for i in map(json.loads, (l for l in saida.splitlines() if l.startswith('{"item"'))) if i["item"] in ("14-32", "14-33", "14-34"))
        if set(vieram) == CHOCOLATES[monstro]:
            return f"{monstro}: {dict(vieram)} em {20 * vez} mortes"
    raise AssertionError((monstro, vieram))


with ThreadPoolExecutor(3) as fila:
    print("ok caixas de chocolate:", "; ".join(fila.map(chocolates, enumerate((38, 59, 267)))))

# Os três da missão do nível 380: sem caixa e sem Zen, e com o item da missão. O robô é Cavaleiro Negro; a missão é da segunda classe dele, só para o teste.
grupo = f"""select g."Id" from config."DropItemGroup" g join config."MonsterDefinition" m on m."Id" = g."MonsterId" where m."Number" in (63, 77, 309)"""
antes = sql(f"""select "Id", "Chance" from config."DropItemGroup" where "Id" in ({grupo}) order by 1""")
assert sorted(l.split("|")[1] for l in antes.splitlines()) == ["0.03", "0.04", "0.05"], antes


def da_missao(par):
    n, monstro = par
    itens, zen = [], 0
    for _ in range(4):
        a, b, _ = matar(nomes[n], monstro)
        itens, zen = itens + a, zen + b
    assert not any(i["item"] == "14-11" for i in itens), (monstro, itens)
    # O Zen some assim que cai: quem entra no mapa logo depois não vê nenhum no chão.
    assert "zen" not in jogar(nomes[n], "esperar:500").splitlines(), monstro
    return f"{monstro}: {len(itens)} itens e {zen} vezes o Zen tirado"


with ThreadPoolExecutor(3) as fila:
    print("ok sem caixa nos três da missão do nível 380, com a mesma chance no banco:", "; ".join(fila.map(da_missao, enumerate(DA_MISSAO))))
