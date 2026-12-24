"""Testa a arena aberta de Lorencia e a fila do Mestre das Arenas. Uso: testar_arena_aberta.py <container do banco>

As contas são criadas direto no banco. Só rodar em cópia de teste. Precisa da imagem do bot (testes/carga).
Ao mesmo tempo: dois lutam na arena aberta, um ataca de fora quem está dentro, um entra andando, e dois se encontram pela fila do NPC.
"""
import base64
import json
import os
import secrets
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).parent.parent
sys.path.insert(0, str(RAIZ / "launcher"))
import arenas  # noqa: E402

BANCO = sys.argv[1]
IP, REDE = os.environ["IP_BOT"], os.environ.get("REDE_BOT", "").split()
BOT = [os.environ.get("IMAGEM_BOT", "mu-online-carga")]
SERIAL = json.loads(base64.b64decode(json.loads((RAIZ / "publico/site/app/estatico/atualizacao/versao.json").read_text())["dados"]))["serial"]
sufixo, SENHA, ZEN = secrets.token_hex(2), secrets.token_hex(8), 1_000_000
FORTE, FRACO, FORA, DENTRO, ANDA, FILA, CHEGA = todos = [n + sufixo for n in ("abf", "abw", "fra", "den", "and", "fil", "che")]


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def jogar(nome, *passos):
    r = subprocess.run(["docker", "run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, *BOT, IP, "45902", "roteiro", nome, SENHA, nome, *passos],
                       capture_output=True, text=True, encoding="utf-8", timeout=170)
    assert r.returncode == 0, (r.stdout + r.stderr)[-900:]
    return r.stdout


def lugares(nome):
    return [tuple(map(int, l.split()[1:])) for l in saidas[nome].splitlines() if l.startswith("lugar: ")]


def na_aberta(lugar):
    return arenas.X <= lugar[0] < arenas.X + arenas.LADO and arenas.ABERTA <= lugar[1] < arenas.ABERTA + arenas.FUNDO


def no_x1(lugar):
    return any(arenas.X <= lugar[0] < arenas.X + arenas.LADO and y <= lugar[1] < y + arenas.LADO for y in arenas.ARENAS.values())


sql("".join(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{n}', public.crypt('{SENHA}', public.gen_salt('bf', 8)), '', '', now(), 0, 0, '', false);""" for n in todos))
with ThreadPoolExecutor(7) as p:  # a primeira entrada cria o personagem, com o nome da conta
    list(p.map(lambda n: jogar(n, "esperar:2"), todos))
time.sleep(3)  # a saída grava o personagem

LUGAR = {FORTE: (160, 156), FRACO: (161, 156), FORA: (169, 150), DENTRO: (166, 150), ANDA: (169, 149), FILA: (157, 126), CHEGA: (158, 126)}
for n, (x, y) in LUGAR.items():
    sql(f"""update data."StatAttribute" s set "Value" = case when split_part(d."Designation", '||', 1) = 'Level' then 300 else {30000 if n in (FORTE, FORA) else 100} end
        from config."AttributeDefinition" d, data."Character" c where d."Id" = s."DefinitionId" and c."Id" = s."CharacterId" and c."Name" = '{n}'
          and split_part(d."Designation", '||', 1) in ('Level', 'Base Strength', 'Base Agility', 'Current Health');
      update data."Character" set "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = 0 and "Discriminator" = 0), "PositionX" = {x}, "PositionY" = {y}
        where "Name" = '{n}';
      update data."ItemStorage" i set "Money" = {ZEN} from data."Character" c where c."InventoryId" = i."Id" and c."Name" = '{n}';""")

roteiros = {
    FORTE: [f"bater:{FRACO}:20", "onde"],
    FRACO: ["esperar:24", "onde"],
    FORA: [f"bater:{DENTRO}:15", "onde"],
    DENTRO: ["esperar:20", "onde"],
    ANDA: ["andar:7", "esperar:3", "onde"],  # 7 é para o X menor: atravessa a grade
    FILA: ["falar:378", "falar:378", "aguardar:7", "onde", "teleporte:2", "aguardar:3", "esperar:5", "onde"],
    CHEGA: ["esperar:7", "falar:378", "falar:378", "aguardar:7", "onde", "aguardar:3", "esperar:5", "onde"],
}
with ThreadPoolExecutor(7) as p:
    saidas = dict(zip(roteiros, p.map(lambda n: jogar(n, *roteiros[n]), roteiros)))
time.sleep(3)
if os.environ.get("MOSTRAR"):
    for n, s in saidas.items():
        print(f"--- {n}\n{s}")

assert saidas[FRACO].count("morreu") == 1 and not na_aberta(lugares(FRACO)[-1]), "quem morre na arena aberta devia voltar para a cidade, uma vez só"
assert na_aberta(lugares(FORTE)[-1]) and "morreu" not in saidas[FORTE]
assert "morreu" not in saidas[DENTRO] and na_aberta(lugares(DENTRO)[-1]), "alguém de fora acertou quem estava na arena"
assert na_aberta(lugares(ANDA)[-1]) and "Arena aberta: PvP livre" in saidas[ANDA], f"não deu para entrar andando, ou faltou o aviso: {lugares(ANDA)}"
print("arena aberta: entra andando com aviso, luta dentro, e de fora ninguém acerta")

assert "Você está na fila" in saidas[FILA] and "Tem gente esperando" in saidas[CHEGA], "a fila do Mestre das Arenas não andou"
(a, fim_a), (b, fim_b) = lugares(FILA), lugares(CHEGA)
assert no_x1(a) and no_x1(b) and a != b and not no_x1(fim_a) and not no_x1(fim_b), f"a fila não levou os dois para o x1: {a}, {b}, {fim_a}, {fim_b}"
print("Mestre das Arenas: explicou, pôs na fila e juntou os dois")

for n in todos:
    zen, mortes, estado = map(int, sql(f"""select i."Money", c."PlayerKillCount", c."State" from data."Character" c join data."ItemStorage" i on i."Id" = c."InventoryId" where c."Name" = '{n}'""").split("|"))
    # Estado até 3 é jogador comum; o PK começa no 4.
    assert mortes == 0 and estado <= 3, f"{n} ficou com PK: {mortes} mortes, estado {estado}"
    gasto = ZEN - zen - (2000 if n == FILA else 0)  # o teleporte para Lorencia custa 2.000
    assert gasto == (30000 if n in (FILA, CHEGA) else 0), f"{n} gastou {gasto} de Zen"
print("ok arena aberta e Mestre das Arenas: PvP sem PK, e x1 pela fila")
