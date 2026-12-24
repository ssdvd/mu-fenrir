"""Testa a arena de x1 (azul) de Lorencia com duelos de verdade. Uso: testar_arenas.py <container do banco>

As contas são criadas direto no banco. Só rodar em cópia de teste. Precisa da imagem do bot (testes/carga).
Ao mesmo tempo: um duelo até o fim, um que acaba porque alguém sai por teleporte, um pedido sem resposta e alguém que entra no jogo dentro da arena.
"""
import base64
import json
import os
import re
import secrets
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).parent.parent
sys.path.insert(0, str(RAIZ / "launcher"))
import arenas  # noqa: E402

# O chão que o servidor abre é o que o cliente desenha.
fonte = (RAIZ / "publico/jogo/trava/ArenasDeX1.cs").read_text(encoding="utf-8").split("Livres =")[1].split("];")[0]
servidor = {(x, y) for x1, y1, x2, y2 in ([int(n) for n in r] for r in re.findall(r"\((\d+), (\d+), (\d+), (\d+)\)", fonte))
            for x in range(x1, x2 + 1) for y in range(y1, y2 + 1)}
assert servidor == arenas.casas_livres(), "o servidor e o desenho das arenas não têm as mesmas casas"

BANCO = sys.argv[1]
IP, REDE = os.environ["IP_BOT"], os.environ.get("REDE_BOT", "").split()
BOT = [os.environ.get("IMAGEM_BOT", "mu-online-carga")]
SERIAL = json.loads(base64.b64decode(json.loads((RAIZ / "publico/site/app/estatico/atualizacao/versao.json").read_text())["dados"]))["serial"]
sufixo, SENHA, ZEN = secrets.token_hex(2), secrets.token_hex(8), 1_000_000
FORTE, FRACO, FOGE, FICA, PEDE, MUDO, CAIU, QUER, NEGA = todos = [n + sufixo for n in ("for", "fra", "fog", "fic", "ped", "mud", "cai", "que", "neg")]


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def jogar(nome, *passos):
    r = subprocess.run(["docker", "run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, *BOT, IP, "45904", "roteiro", nome, SENHA, nome, *passos],
                       capture_output=True, text=True, encoding="utf-8", timeout=170)
    assert r.returncode == 0, (r.stdout + r.stderr)[-900:]
    return r.stdout


def lugares(nome):
    return [tuple(map(int, l.split()[1:])) for l in saidas[nome].splitlines() if l.startswith("lugar: ")]


def duelo(nome, sub):
    return [bytes.fromhex(l.split()[2]) for l in saidas[nome].splitlines() if l.startswith(f"duelo: {sub} ")]


def qual(lugar):
    """A arena em que o lugar fica, ou None."""
    return next((n for n, y in arenas.ARENAS.items() if arenas.X <= lugar[0] < arenas.X + arenas.LADO and y <= lugar[1] < y + arenas.LADO), None)


sql("".join(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{n}', public.crypt('{SENHA}', public.gen_salt('bf', 8)), '', '', now(), 0, 0, '', false);""" for n in todos))
with ThreadPoolExecutor(9) as p:  # a primeira entrada cria o personagem, com o nome da conta
    list(p.map(lambda n: jogar(n, "esperar:2"), todos))
time.sleep(3)  # a saída grava o personagem

for i, n in enumerate(todos):
    x, y = (163, 117) if n == CAIU else (136 + i, 120)
    sql(f"""update data."StatAttribute" s set "Value" = case when split_part(d."Designation", '||', 1) = 'Level' then 300 else {30000 if n == FORTE else 100} end
        from config."AttributeDefinition" d, data."Character" c where d."Id" = s."DefinitionId" and c."Id" = s."CharacterId" and c."Name" = '{n}'
          and split_part(d."Designation", '||', 1) in ('Level', 'Base Strength', 'Base Agility', 'Current Health');
      update data."Character" set "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = 0 and "Discriminator" = 0), "PositionX" = {x}, "PositionY" = {y}
        where "Name" = '{n}';
      update data."ItemStorage" i set "Money" = {ZEN} from data."Character" c where c."InventoryId" = i."Id" and c."Name" = '{n}';""")

roteiros = {
    # A contagem dura 5 s: o forte já bate nela, e não pode valer.
    FORTE: [f"desafiar:{FRACO}", f"bater:{FRACO}:3", "aguardar:7", "onde", f"bater:{FRACO}:55", "aguardar:12", "esperar:13", "onde"],
    FRACO: [f"aceitar:{FORTE}", "aguardar:7", "onde", "aguardar:12", "esperar:13", "onde"],
    FOGE: ["esperar:5", f"desafiar:{FICA}", "aguardar:7", "onde", "teleporte:2", "aguardar:3", "esperar:5", "onde"],
    FICA: [f"aceitar:{FOGE}", "aguardar:7", "onde", "aguardar:3", "esperar:5", "onde"],
    PEDE: ["esperar:12", f"desafiar:{MUDO}", "aguardar:1"],
    MUDO: ["esperar:90"],
    CAIU: ["esperar:6", "onde"],
    QUER: ["esperar:8", f"desafiar:{NEGA}", "esperar:12"],
    NEGA: ["esperar:6", f"recusar:{QUER}", "esperar:4"],
}
with ThreadPoolExecutor(9) as p:
    saidas = dict(zip(roteiros, p.map(lambda n: jogar(n, *roteiros[n]), roteiros)))
time.sleep(3)
if os.environ.get("MOSTRAR"):
    for n, s in saidas.items():
        print(f"--- {n}\n{s}")

(a, fim_a), (b, fim_b) = lugares(FORTE), lugares(FRACO)
assert qual(a) == qual(b) == "azul" and a != b, f"os dois não foram para a arena azul: {a} e {b}"
assert qual(fim_a) is None and qual(fim_b) is None, f"depois do duelo, alguém ficou na arena: {fim_a} e {fim_b}"
mortes = saidas[FRACO].count("morreu")
assert mortes == 10 and "morreu" not in saidas[FORTE], f"o fraco morreu {mortes} vezes"
assert len(duelo(FORTE, 12)) == len(duelo(FRACO, 12)) == 1, "faltou o aviso de fim do duelo"
print(f"duelo até o fim na arena {qual(a)}: 10 a 0, e os dois de volta à cidade em {fim_a} e {fim_b}")

(c, fim_c), (d, fim_d) = lugares(FOGE), lugares(FICA)
# A segunda sala do duelo, no mapa Arena de Duelo: portas em 101, 113 e 101, 124.
assert {c, d} == {(101, 113), (101, 124)}, f"o segundo duelo devia estar na Arena de Duelo: {c} e {d}"
assert duelo(FOGE, 3) and duelo(FICA, 3) and qual(fim_c) is None and qual(fim_d) is None, f"sair por teleporte não encerrou o duelo: {fim_c} e {fim_d}"
print("segundo duelo ao mesmo tempo na Arena de Duelo, encerrado por teleporte")

assert any(r[0] == 15 for r in duelo(PEDE, 1)), "o pedido sem resposta não venceu"
# A recusa chega na hora, e não um minuto depois.
assert any(r[0] == 15 for r in duelo(QUER, 1)), "quem desafiou não soube da recusa"
# Ele entra no jogo em 163, 117 e sai de lá em um segundo, antes do primeiro passo do roteiro: duas entradas no mapa, com dois avisos
# de terreno cada, ou mais, porque o OpenMU sorteia a chegada na cidade e repete quando cai em cima da fonte ou de um canteiro.
fim_e = lugares(CAIU)[-1]
assert saidas[CAIU].count("terreno: ") >= 4 and qual(fim_e) is None, f"quem entrou no jogo dentro da arena devia ir para a cidade: {fim_e}"

for n in (FORTE, FRACO, FOGE, FICA, PEDE, QUER, NEGA):
    # Estado até 3 é jogador comum; o PK começa no 4.
    zen, mortes, estado = map(int, sql(f"""select i."Money", c."PlayerKillCount", c."State" from data."Character" c join data."ItemStorage" i on i."Id" = c."InventoryId" where c."Name" = '{n}'""").split("|"))
    assert mortes == 0 and estado <= 3, f"{n} ficou com PK: {mortes} mortes, estado {estado}"
    gasto = ZEN - zen - (0 if n != FOGE else 2000)  # o teleporte para Lorencia custa 2.000
    assert gasto == (0 if n in (PEDE, QUER, NEGA) else 30000), f"{n} gastou {gasto} de Zen"
print("ok arena de x1: dois duelos ao mesmo tempo, sem PK, 30.000 de Zen de cada um, pedido vencido e arena vazia no fim")
