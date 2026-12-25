"""Testa a versão pública no ar, de ponta a ponta. Uso: testar_publico.py <ip do jogo> <url do site>

Cria uma conta descartável, então consome 1 dos 3 cadastros diários do IP.
"""
import http.cookiejar
import base64
import json
import os
import secrets
import socket
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

import testar_servidor as t

SITE = sys.argv[2].rstrip("/")
BOT = os.environ.get("IMAGEM_BOT", "mu-online-carga")
navegador = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def pedir(caminho, dados=None, origem=SITE):
    req = urllib.request.Request(SITE + caminho, None if dados is None else json.dumps(dados).encode(),
                                 {"Content-Type": "application/json", "Origin": origem})
    try:
        with navegador.open(req, timeout=20) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


destinos = t.testar_connect_server(44406)
for destino in destinos:
    t.testar_game_server(*destino)

for porta in (44405, 45901, 45903, 45905, 45906, 5432):
    try:
        socket.create_connection((t.IP, porta), 3).close()
        raise SystemExit(f"FALHA: a porta {porta} está aberta")
    except OSError:
        pass
print("ok portas que não devem abrir continuam fechadas")

estado = pedir("/api/estado")[1]
assert estado["no_ar"], estado
assert estado["nomes"] == "Odin e Thor" and len(destinos) == 2, (estado, destinos)
print("ok estado:", estado)

for usuario in ("test0", "testgm", "socket"):
    assert pedir("/api/entrar", {"usuario": usuario, "senha": usuario})[0] == 401, f"conta de fábrica {usuario} existe"
print("ok contas de fábrica não entram")

usuario, senha, nova = "z" + secrets.token_hex(4), secrets.token_hex(8), secrets.token_hex(8)
email = usuario + "@exemplo.com"
assert pedir("/api/cadastro", {"usuario": usuario, "email": email, "senha": senha}, "https://outro.exemplo")[0] == 403
codigo, corpo = pedir("/api/cadastro", {"usuario": usuario, "email": email, "senha": senha})
assert codigo == 201, corpo
assert pedir("/api/cadastro", {"usuario": usuario, "email": email, "senha": senha})[0] == 409
assert pedir("/api/entrar", {"usuario": usuario, "senha": nova})[0] == 401
assert pedir("/api/entrar", {"usuario": usuario, "senha": senha})[0] == 200
assert pedir("/api/conta")[1] == {"usuario": usuario, "email": email, "personagens": []}
codigo, corpo = pedir("/api/senha", {"atual": senha, "nova": nova})
assert codigo == 200, corpo
assert pedir("/api/entrar", {"usuario": usuario, "senha": senha})[0] == 401
assert pedir("/api/entrar", {"usuario": usuario, "senha": nova})[0] == 200
for ranking in ("nivel", "pk", "guildas"):
    assert pedir("/api/ranking/" + ranking)[0] == 200
print(f"ok site: cadastro, login, troca de senha e rankings (conta {usuario})")


def login(serial, usuario, senha):
    """Resposta do servidor ao login de um cliente com esse serial: 1 entrou, 0 senha errada, 6 versão errada."""
    r = subprocess.run(["docker", "run", "--rm", *os.environ.get("REDE_BOT", "").split(), "-e", "SERIAL=" + serial, BOT,
                        os.environ.get("IP_BOT", t.IP), "45904", "entrar", usuario, senha], capture_output=True, text=True, timeout=90)
    assert r.returncode == 0, r.stderr[-500:]
    return int(r.stdout.strip())


manifesto = Path(__file__).parent.parent / "publico/site/app/estatico/atualizacao/versao.json"
publicado = json.loads(base64.b64decode(json.loads(manifesto.read_text())["dados"]))
assert publicado["serial"] != "k1Pk2jcET48mxL3b"
assert login(publicado["serial"], usuario, "senha-errada") == 0
assert login("k1Pk2jcET48mxL3b", usuario, nova) == 6, "o cliente comum, sem o launcher, entrou"
assert login("A" * 16, usuario, nova) == 6, "cliente de outra versão entrou"
assert login(publicado["serial"], usuario, nova) == 1, "o cliente da versão publicada não entrou"
print(f"ok trava: só entra o cliente da versão {publicado['versao']}")

r = subprocess.run(["docker", "run", "--rm", *os.environ.get("REDE_BOT", "").split(), "-e", "SERIAL=" + publicado["serial"], BOT,
                    os.environ.get("IP_BOT", t.IP), "45904", "comandos", usuario, nova, usuario], capture_output=True, text=True, timeout=90, encoding="utf-8")
assert r.returncode == 0, r.stderr[-500:]
lista = {c["comando"]: c for c in (json.loads(x) for x in r.stdout.splitlines() if x.startswith("{"))}
assert lista["/post"]["campos"] == ["Mensagem"], "o painel de comandos não está ativo"
assert all(c["status"] == 0 for c in lista.values()) and "/item" not in lista, "jogador comum recebeu comandos de admin"
print(f"ok painel de comandos: jogador comum recebe {len(lista)}, nenhum de admin")
print("TUDO OK")
