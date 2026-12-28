"""Testa os rankings da semana no jogo: o que conta, o que não conta, a janela /ranking, o fechamento e a entrega. Uso: testar_ranking.py <container do banco>

As contas são criadas direto no banco. Só rodar em cópia de teste, com o plugin /espia: fecha a semana passada. Precisa da imagem do bot (testes/carga).
"""
import base64
import json
import os
import re
import secrets
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BANCO = sys.argv[1]
IP, REDE = os.environ["IP_BOT"], os.environ.get("REDE_BOT", "").split()
BOT = os.environ.get("IMAGEM_BOT", "mu-online-carga")
SERIAL = json.loads(base64.b64decode(json.loads((Path(__file__).parent.parent / "publico/site/app/estatico/atualizacao/versao.json").read_text())["dados"]))["serial"]
SENHA, sufixo = secrets.token_hex(8), secrets.token_hex(2)
NIVEL, RESETS = "560931ad-0901-4342-b7f4-fd2e2fcc0563", "89a891a7-f9f9-4ab5-af36-12056e53a5f7"
MATA, CAI, COVARDE, NOVATO, HEROI, PK, RESETA, EQUIPE = todos = [n + sufixo for n in ("rma", "rca", "rco", "rno", "rhe", "rpk", "rre", "req")]


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def jogar(nome, *passos, modo="roteiro"):
    r = subprocess.run(["docker", "run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, BOT, IP, "45904", modo, nome, SENHA, nome, *passos],
                       capture_output=True, text=True, encoding="utf-8", timeout=200)
    assert r.returncode == 0, (r.stdout + r.stderr)[-900:]
    return r.stdout


def juntos(roteiros):
    with ThreadPoolExecutor(len(roteiros)) as fila:
        return dict(zip(roteiros, fila.map(lambda n: jogar(n, *roteiros[n]), roteiros)))


def por(nome, x, y, resets, forte, estado=3, nivel=300):
    sql(f"""update data."Character" set "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = 0 and "Discriminator" = 0), "PositionX" = {x}, "PositionY" = {y},
        "State" = {estado}, "StateRemainingSeconds" = {3000 if estado > 3 else 0} where "Name" = '{nome}';
      update data."StatAttribute" s set "Value" = case when s."DefinitionId" = '{RESETS}' then {resets} when s."DefinitionId" = '{NIVEL}' then {nivel} else {30000 if forte else 100} end
        from config."AttributeDefinition" d, data."Character" c where d."Id" = s."DefinitionId" and c."Id" = s."CharacterId" and c."Name" = '{nome}'
          and (s."DefinitionId" in ('{RESETS}', '{NIVEL}') or split_part(d."Designation", '||', 1) in ('Base Strength', 'Base Agility', 'Base Vitality', 'Current Health'));
      update data."ItemStorage" i set "Money" = 500000000 from data."Character" c where c."InventoryId" = i."Id" and c."Name" = '{nome}'""")


def pontos(nome):
    """O que o personagem fez nesta semana, por ranking. O jogo grava a cada 10 segundos."""
    linhas = sql(f"""select tipo, pontos from ranking.pontos p join data."Character" c on c."Id" = p.personagem where c."Name" = '{nome}' and semana = ranking.semana(now())""")
    return {t: int(n) for t, n in (l.split("|") for l in linhas.splitlines())}


def mortes(nome):
    return int(sql(f"""select "PlayerKillCount" from data."Character" where "Name" = '{nome}'"""))


sql("".join(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{n}', public.crypt('{SENHA}', public.gen_salt('bf', 6)), '', '', now(), 0, 0, '', false);""" for n in todos))
juntos({n: ["esperar:1"] for n in todos})  # a primeira entrada cria o personagem, com o nome da conta
time.sleep(3)

# Três duplas em casas separadas. O novato tem menos da metade dos resets de quem o mata.
for quem, alvo, x, alvo_resets, estado in ((MATA, CAI, 172, 10, 3), (COVARDE, NOVATO, 175, 4, 3), (HEROI, PK, 178, 10, 5)):
    por(quem, x, 138, 10, True)
    por(alvo, x, 139, alvo_resets, False, estado)
por(RESETA, 131, 127, 10, False, nivel=400)
saidas = juntos({MATA: [f"bater:{CAI}:12"], CAI: ["esperar:14"], COVARDE: [f"bater:{NOVATO}:12"], NOVATO: ["esperar:14"], HEROI: [f"bater:{PK}:12"], PK: ["esperar:14"],
                 RESETA: ["falar:371", "falar:371", "sim"]})
time.sleep(13)
assert all("morreu" in saidas[n] for n in (CAI, NOVATO, PK)), {n: saidas[n][-300:] for n in (CAI, NOVATO, PK)}
assert (mortes(MATA), mortes(COVARDE), mortes(HEROI)) == (1, 1, 0), "o servidor não deu PK a quem devia"
assert pontos(MATA) == {"pk": 1} and pontos(COVARDE) == {} and pontos(HEROI) == {"heroi": 1}, (pontos(MATA), pontos(COVARDE), pontos(HEROI))
assert pontos(RESETA) == {"reset": 1}, (pontos(RESETA), saidas[RESETA][-600:])
print("ok PK e Herói vão para o ranking certo, o novato não vale, e o reset conta", flush=True)

# A mesma vítima no mesmo dia não vale de novo. Ao mesmo tempo, a equipe mata tudo em volta, fora e dentro de um evento.
por(MATA, 172, 138, 10, True)
por(CAI, 172, 139, 10, False)
sql(f"""update data."Character" set "CharacterStatus" = 32 where "Name" = '{EQUIPE}'""")
por(EQUIPE, 175, 146, 10, True)  # forte: quem morre na Devil Square sai dela
with ThreadPoolExecutor(2) as fila:
    evento = fila.submit(jogar, EQUIPE, "dizer:/killall", "esperar:16000", "dizer:/espia evento DevilSquare 1", "esperar:72000", "dizer:/killall", "esperar:14000", modo="itens")
    saidas = juntos({MATA: [f"bater:{CAI}:12"], CAI: ["esperar:14"]})
    assert "morreu" in saidas[CAI] and mortes(MATA) == 2 and pontos(MATA) == {"pk": 1}, ("a mesma vítima valeu duas vezes no dia", mortes(MATA), pontos(MATA))
    assert pontos(EQUIPE) == {}, "monstro de fora de evento contou"
    saida = evento.result()
assert pontos(EQUIPE).get("evento", 0) > 0, (pontos(EQUIPE), saida[-600:])
assert sql(f"select count(*) from ranking.placar where nome = '{EQUIPE}'") == "0", "a equipe apareceu no ranking"
print(f"ok a mesma vítima vale uma vez por dia; monstro só conta em evento ({pontos(EQUIPE)['evento']} na Devil Square), e a equipe fica fora", flush=True)

# A janela: bem formada, cabe, e mostra os primeiros e a posição de quem abriu.
saida = jogar(HEROI, "diz:/ranking", "esperar:1")
tela = ET.fromstring("<x>" + re.search(r"^janela pronta: (.*)$", saida, re.M)[1].replace("&nbsp;", " ") + "</x>")
com = lambda e, c: [x for x in e.iter() if c in x.get("class", "").split()]  # noqa: E731
texto = lambda e: "".join(e.itertext())  # noqa: E731
linhas = [texto(l) for l in com(tela, "t-li")]
assert [texto(a) for a in com(tela, "t-assunto")] == ["Resets", "PK", "Herói", "Monstros de eventos"] and len(linhas) == 16, linhas
assert any(RESETA in l for l in linhas[:3]) and any(MATA in l for l in linhas[4:7]) and any(HEROI in l for l in linhas[8:11]), linhas
assert linhas[3] == "Você ainda não pontuou" and linhas[11] == "Você está no pódio", linhas
assert 40 + 13 * 4 + 11 * 16 <= 356 and all(len(com(f, "lt")) <= 9 for f in com(tela, "ficha")), "a tela não cabe"
assert "5.000 Pontos Goblin" in texto(tela), "faltou o prêmio na ficha"
print("ok janela /ranking", flush=True)

# Semana passada: quatro contas pontuam em resets, uma delas a da equipe. O jogo fecha sozinho e entrega na entrada de cada um.
passada = "ranking.semana(now()) - 7"
goblin = lambda n: int(sql(f"""select "GoblinPoints" from data."Account" where "LoginName" = '{n}'"""))  # noqa: E731
antes = {n: goblin(n) for n in (MATA, CAI, HEROI, PK)}
sql(f"delete from ranking.premios where semana = {passada}; delete from ranking.semanas where semana = {passada}; delete from ranking.pontos where semana = {passada};"
    + "".join(f"""insert into ranking.pontos select {passada}, 'reset', "Id", {q}, now() - interval '{m} minutes' from data."Character" where "Name" = '{n}';"""
              for n, q, m in ((EQUIPE, 99, 1), (MATA, 9, 1), (CAI, 7, 1), (HEROI, 7, 5), (PK, 2, 1))))
fim = time.time() + 40
while sql(f"select count(*) from ranking.semanas where semana = {passada}") == "0":
    assert time.time() < fim, "o jogo não fechou a semana"
    time.sleep(2)
podio = sql(f"select lugar, nome, goblin from ranking.premios where semana = {passada} order by lugar").splitlines()
assert podio == [f"1|{MATA}|5000", f"2|{HEROI}|3000", f"3|{CAI}|1500"], podio  # no empate, vale quem chegou antes
saidas = juntos({n: ["esperar:25"] for n in antes})
time.sleep(4)
assert {n: goblin(n) - antes[n] for n in antes} == {MATA: 5000, HEROI: 3000, CAI: 1500, PK: 0}, {n: goblin(n) - antes[n] for n in antes}
assert "ficou em 1º no ranking da semana (Resets). Prêmio: 5.000 Pontos Goblin." in saidas[MATA], saidas[MATA][-600:]
juntos({MATA: ["esperar:14"]})
time.sleep(4)
assert goblin(MATA) - antes[MATA] == 5000, "o prêmio caiu duas vezes"
print("ok a semana fecha sozinha, o empate vai para quem chegou antes, e o prêmio cai uma vez só", flush=True)

# Prêmio em Fenrir Coins, fechando a semana de agora dentro de uma transação que é desfeita.
r = sql(f"""begin; update config."PlugInConfiguration" set "CustomConfiguration" = '{{"Goblin1": 0, "Coins1": 10}}' where "TypeId" = '7c0c1e52-54d3-4c0b-9e9e-52414e4b0001';
  select 'abriu ' || count(*) from ranking.fechar(now() + interval '8 days') where coins = 10; select 'de novo ' || count(*) from ranking.fechar(now() + interval '8 days');
  select 'saldo ' || coins from mercado.contas m join data."Account" a on a."Id" = m.conta where a."LoginName" = (select a."LoginName" from ranking.premios p join data."Account" a on a."Id" = p.conta
    where p.tipo = 'heroi' and p.lugar = 1 order by semana desc limit 1); rollback;""")
assert re.search("abriu [34]", r) and "de novo 0" in r and re.search(r"saldo [1-9]", r), r  # um 1º lugar por ranking; o de eventos só tem alguém se outro teste pontuou
print("ok prêmio em Fenrir Coins entra no saldo na hora, e fechar de novo não paga outra vez")
