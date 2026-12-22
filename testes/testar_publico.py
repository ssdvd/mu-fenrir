"""Testa a versão pública no ar, de ponta a ponta. Uso: testar_publico.py <ip do jogo> <url do site>

Cria uma conta descartável, então consome 1 dos 3 cadastros diários do IP.
"""
import http.cookiejar
import json
import secrets
import socket
import sys
import urllib.error
import urllib.request

import testar_servidor as t

SITE = sys.argv[2].rstrip("/")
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
assert pedir("/api/cadastro", {"usuario": usuario, "senha": senha}, "https://outro.exemplo")[0] == 403
codigo, corpo = pedir("/api/cadastro", {"usuario": usuario, "senha": senha})
assert codigo == 201, corpo
assert pedir("/api/cadastro", {"usuario": usuario, "senha": senha})[0] == 409
assert pedir("/api/entrar", {"usuario": usuario, "senha": nova})[0] == 401
assert pedir("/api/entrar", {"usuario": usuario, "senha": senha})[0] == 200
assert pedir("/api/conta")[1] == {"usuario": usuario, "personagens": []}
codigo, corpo = pedir("/api/senha", {"atual": senha, "nova": nova})
assert codigo == 200, corpo
assert pedir("/api/entrar", {"usuario": usuario, "senha": senha})[0] == 401
assert pedir("/api/entrar", {"usuario": usuario, "senha": nova})[0] == 200
for ranking in ("nivel", "pk", "guildas"):
    assert pedir("/api/ranking/" + ranking)[0] == 200
print(f"ok site: cadastro, login, troca de senha e rankings (conta {usuario})")
print("TUDO OK")
