"""Sobe o site em http://127.0.0.1:8095 sem banco nem jogo, com dados fictícios, só para desenhar e conferir telas.

Dentro de publico/site: python tests/dev.py [vazio|povoado|fora]
O modo também muda com o site no ar, sem reiniciar: http://127.0.0.1:8095/dev/povoado
"""
import json
import os
import random
import sys
from pathlib import Path

os.environ.update(SITE_ORIGEM="http://127.0.0.1:8095", SITE_CHAVE_API="dev", SITE_SEGREDO_SESSAO="dev", SITE_DB_PW="dev")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import uvicorn  # noqa: E402
from fastapi import HTTPException  # noqa: E402
from starlette.routing import Route  # noqa: E402
from starlette.responses import PlainTextResponse  # noqa: E402

from app import principal as p  # noqa: E402

MODOS = ("vazio", "povoado", "fora")
modo = sys.argv[1] if len(sys.argv) > 1 else "vazio"
contas = {"joana": "senha-boa-1", "novato": "senha-boa-1", "equipe": "senha-boa-1"}
sorte = random.Random(4)
NOMES = ("Bragi Sigrun Torvald Astrid Ulfgar Freydis Halvard Ingrid Ragnhild Eirik Yrsa Knut Solveig Leif Gudrun "
         "Arne Runa Bjorn Thyra Sten Hilda Orm Signy Vidar Asta Rolf Dagny Skadi Frode Liv").split()
CLASSES = ("Blade Master", "Grand Master", "High Elf", "Duel Master", "Lord Emperor", "Dimension Master", "Fist Master", "Dark Knight")
GUILDAS = ("Matilha", "Fiorde", "Martelo", None)
JOGADORES = sorted(({"nome": n, "classe": sorte.choice(CLASSES), "nivel": sorte.randint(40, 400), "master": sorte.randint(0, 120),
                     "resets": sorte.randint(0, 9), "pk": sorte.randint(0, 40), "guilda": sorte.choice(GUILDAS)} for n in NOMES),
                   key=lambda j: (-j["resets"], -j["nivel"]))


def item(nome, categoria, nivel=0, exc=(), **mais):
    return {"nome": nome, "categoria": categoria, "nivel": nivel, "grupo": 0, "numero": 0, "excelentes": list(exc), "asa": [], "adicional": None, "sorte": False,
            "habilidade": False, "conjunto": None, "harmonia": False, "guardiao": False, "fenrir": None, "pacote": None, "sockets": 0, "sockets_usados": 0, **mais}


# Mercado: nome do vendedor, item e preço (Bênção, Alma, Fenrir Coins).
VIDA, REDUZ, DANO, VELOZ = "Mais vida máxima", "Reduz o dano recebido", "Chance de dano excelente", "Mais velocidade de ataque"
PRACA = [
    ("Sigrun", item("Dragon Armor", "armadura", 13, (VIDA, REDUZ), sorte=True, adicional="+16"), 30, 30, 0),
    ("Torvald", item("Bone Blade", "arma", 15, (DANO, VELOZ), sorte=True, habilidade=True, adicional="+16", harmonia=True), 120, 0, 0),
    ("Astrid", item("Horn of Fenrir", "montaria", 0, fenrir="azul", habilidade=True), 0, 0, 50),
    ("Eirik", item("Wings of Dragon", "asa", 11, asa=["Ignora a defesa"], sorte=True, adicional="+12"), 80, 45, 10),
    ("Yrsa", item("Legendary Staff", "arma", 9, habilidade=True, sorte=True, adicional="+8"), 0, 25, 0),
    ("Knut", item("Plate Helm", "elmo", 5, conjunto="Hyon", sorte=True), 60, 0, 0),
    ("Freydis", item("Ring of Ice", "anel", 0, (VIDA,)), 0, 15, 0),
    ("Bragi", item("Packed Jewel of Chaos", "outro", 1, pacote=20), 12, 0, 0),
    ("Leif", item("Grand Soul Boots", "bota", 7, (REDUZ,), adicional="+12"), 18, 10, 0),
]
VITRINE = [{"id": 90 - i, "vendedor": n, "dados": d, "bencao": b, "alma": a, "coins": c, "criado": f"2026-12-22T{20 - i:02}:10:00Z"}
           for i, (n, d, b, a, c) in enumerate(PRACA)]


def mercado_de_mentira(sql, v):
    if "vitrine" in sql:
        return VITRINE if modo == "povoado" else []
    if "resumo" in sql:
        return [{"vendidos": 3, "novos": 9}]
    if "carteira" not in sql:
        return [{"anuncio": 1}]
    linha = {"bencao": 0, "alma": 0, "recusa": None}
    ouro = [{**linha, "id": "i1", "lugar": "bau", "dados": item("Dark Phoenix Pants", "calca", 9, (REDUZ,), sorte=True)},
            {**linha, "id": "i2", "lugar": "bau", "dados": item("Elemental Shield", "escudo", 7, sorte=True, adicional="+8")},
            {**linha, "id": "i3", "lugar": "bau", "bencao": 30, "dados": item("Packed Jewel of Bless", "outro", 2, pacote=30)},
            {**linha, "id": "i4", "lugar": "bau", "alma": 10, "dados": item("Packed Jewel of Soul", "outro", 0, pacote=10)},
            {**linha, "id": "i5", "lugar": "guardado", "dados": item("Storm Crow Gloves", "luva", 11, (VIDA,), adicional="+16")}]
    dia = "2026-12-22T1{}:00:00Z"
    return [{"carteira": {"bencao": 84, "alma": 37, "coins": 25, "equipe": v[0]["u"] == "equipe", "tem_pin": False}, "itens": ouro,
             "vendas": [{**VITRINE[0], "estado": "aberto", "fechado": None, "comprador": None},
                        {**VITRINE[6], "id": 12, "estado": "vendido", "fechado": dia.format(8), "comprador": "Gudrun"}],
             "extrato": [{"quando": dia.format(8), "tipo": "venda", "bencao": 0, "alma": 15, "coins": 0, "detalhe": "Ring of Ice"},
                         {"quando": dia.format(5), "tipo": "premio", "bencao": 0, "alma": 0, "coins": 25, "detalhe": "vencedor do evento"},
                         {"quando": dia.format(1), "tipo": "deposito", "bencao": 84, "alma": 22, "coins": 0, "detalhe": None}],
             "entregas": [{"quando": dia.format(5), "personagem": n, "coins": c, "detalhe": d, "autor": "AdmCav"}
                          for n, c, d in (("Joana", 25, "vencedor do evento"), ("Sten", 5, "participou do evento"), ("Runa", 5, "participou do evento"))]
             if v[0]["u"] == "equipe" else []}]


class Resposta:
    def __init__(self, status, corpo=None):
        self.status_code, self._corpo = status, corpo

    def json(self):
        return self._corpo


def jogo(metodo, caminho, **kw):
    if modo == "fora":
        raise HTTPException(503, p.FORA_DO_AR)
    if caminho == "/api/status":
        return Resposta(200, json.dumps({"players": 37 if modo == "povoado" else 0}))
    if "/api/mercado/" in caminho:
        return Resposta(200, {})
    if metodo == "POST":
        nome = kw["json"]["loginName"]
        if nome in contas:
            return Resposta(409)
        contas[nome] = kw["json"]["password"]
        return Resposta(201)
    contas[caminho.split("/")[3]] = kw["json"]["password"]
    return Resposta(200)


def banco(sql, *v):
    if modo == "fora":
        raise HTTPException(503, p.FORA_DO_AR)
    if "mercado" in sql:
        return mercado_de_mentira(sql, v)
    if "conferir" in sql:
        return [{"m": "marca-" + v[1] if contas.get(v[0]) == v[1] else None}]
    if "marca" in sql:
        return [{"m": "marca-" + contas[v[0]] if v[0] in contas else None}]
    if "taxas" in sql:
        return [{"experiencia": 400.0, "nivel_maximo": 400, "servidores": 2, "contas": 128 if modo == "povoado" else 0, "nomes": "Odin e Thor"}]
    if "personagens" in sql:
        return [{**j, "mapa": m} for j, m in zip(JOGADORES[2:4], ("Lorencia", "Lost Tower"))] if v[0] == "joana" else []
    if modo == "vazio":
        return []
    if "guildas" in sql:
        return [{"nome": n, "pontos": pt, "membros": m} for n, pt, m in (("Matilha", 42, 14), ("Fiorde", 31, 9), ("Martelo", 8, 5))]
    if "pk" in sql:
        return sorted((j for j in JOGADORES if j["pk"]), key=lambda j: -j["pk"])
    return JOGADORES


def trocar_modo(request):
    global modo
    modo = request.path_params["modo"] if request.path_params["modo"] in MODOS else modo
    p._cache.clear()
    return PlainTextResponse(modo)


p.chamar_jogo, p.consultar = jogo, banco
p.app.router.routes.insert(0, Route("/dev/{modo}", trocar_modo))

if __name__ == "__main__":
    # No container o processo escuta em 0.0.0.0; quem limita a 127.0.0.1 é a publicação da porta.
    uvicorn.run(p.app, host=os.environ.get("DEV_HOST", "127.0.0.1"), port=8095, log_level="warning")
