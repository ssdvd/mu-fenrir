"""Sobe o site em http://127.0.0.1:8095 sem banco nem jogo, com dados fictícios, só para desenhar e conferir telas.

Dentro de publico/site: python tests/dev.py [vazio|povoado|fora]
O modo também muda com o site no ar, sem reiniciar: http://127.0.0.1:8095/dev/povoado
A recuperação de senha acha contas em joana@exemplo.com e escreve o e-mail aqui no terminal.
A doação sai por um Mercado Pago de mentira, sem rede: http://127.0.0.1:8095/dev/pago faz o Pix cair, /dev/vencido e /dev/diferente mudam o desfecho.
"""
import json
import os
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

os.environ.update(SITE_ORIGEM="http://127.0.0.1:8095", SITE_CHAVE_API="dev", SITE_SEGREDO_SESSAO="dev", SITE_DB_PW="dev")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import uvicorn  # noqa: E402
from fastapi import HTTPException  # noqa: E402
from starlette.routing import Route  # noqa: E402
from starlette.responses import PlainTextResponse  # noqa: E402

from app import principal as p  # noqa: E402

MODOS = ("vazio", "povoado", "fora")
DESFECHOS = {"pago": "confirmada", "vencido": "vencida", "diferente": "aguardando"}
doacoes = []
modo = sys.argv[1] if len(sys.argv) > 1 else "vazio"
contas = {"joana": "senha-boa-1", "novato": "senha-boa-1"}
emails = {"joana": "joana@exemplo.com"}
sorte = random.Random(4)
NOMES = ("Bragi Sigrun Torvald Astrid Ulfgar Freydis Halvard Ingrid Ragnhild Eirik Yrsa Knut Solveig Leif Gudrun "
         "Arne Runa Bjorn Thyra Sten Hilda Orm Signy Vidar Asta Rolf Dagny Skadi Frode Liv").split()
CLASSES = ("Blade Master", "Grand Master", "High Elf", "Duel Master", "Lord Emperor", "Dimension Master", "Fist Master", "Dark Knight")
GUILDAS = ("Matilha", "Fiorde", "Martelo", None)
JOGADORES = sorted(({"nome": n, "classe": sorte.choice(CLASSES), "nivel": sorte.randint(40, 400), "master": sorte.randint(0, 120),
                     "resets": sorte.randint(0, 9), "pk": sorte.randint(0, 40), "guilda": sorte.choice(GUILDAS)} for n in NOMES),
                   key=lambda j: (-j["resets"], -j["nivel"]))


def item(nome, grupo, numero, categoria, nivel=0, exc=(), **mais):
    return {"nome": nome, "categoria": categoria, "nivel": nivel, "grupo": grupo, "numero": numero, "excelentes": list(exc), "asa": [], "adicional": None, "sorte": False,
            "habilidade": False, "conjunto": None, "harmonia": False, "guardiao": False, "fenrir": None, "pacote": None, "sockets": 0, "sockets_usados": 0, **mais}


# Mercado: nome do vendedor, item e preço (Bênção, Alma, Fenrir Coins).
VIDA, REDUZ, DANO, VELOZ = "Mais vida máxima", "Reduz o dano recebido", "Chance de dano excelente", "Mais velocidade de ataque"
PRACA = [
    ("Sigrun", item("Dragon Armor", 8, 1, "armadura", 13, (VIDA, REDUZ), sorte=True, adicional="+16"), 30, 30, 0),
    ("Torvald", item("Bone Blade", 0, 22, "arma", 15, (DANO, VELOZ), sorte=True, habilidade=True, adicional="+16", harmonia=True), 120, 0, 0),
    ("Astrid", item("Horn of Fenrir", 13, 37, "montaria", 0, fenrir="azul", habilidade=True), 0, 0, 50),
    ("Eirik", item("Wings of Dragon", 12, 5, "asa", 11, asa=["Ignora a defesa"], sorte=True, adicional="+12"), 80, 45, 10),
    ("Yrsa", item("Legendary Staff", 5, 5, "arma", 9, habilidade=True, sorte=True, adicional="+8"), 0, 25, 0),
    ("Knut", item("Plate Helm", 7, 9, "elmo", 5, conjunto="Hyon", sorte=True), 60, 0, 0),
    ("Freydis", item("Ring of Ice", 13, 8, "anel", 0, (VIDA,)), 0, 15, 0),
    ("Bragi", item("Packed Jewel of Chaos", 12, 141, "outro", 1, pacote=20), 12, 0, 0),
    ("Leif", item("Grand Soul Boots", 11, 18, "bota", 7, (REDUZ,), adicional="+12"), 18, 10, 0),
]
VITRINE = [{"id": 90 - i, "vendedor": n, "dados": d, "bencao": b, "alma": a, "coins": c, "criado": f"2026-12-22T{20 - i:02}:10:00Z"}
           for i, (n, d, b, a, c) in enumerate(PRACA)]


AGORA = datetime.now(timezone.utc)
NOTICIAS = [{"id": 90 - i, "tipo": t, "titulo": titulo, "resumo": resumo, "texto": texto, "arte": arte, "fixada": fixada,
             "inicio": inicio and AGORA + timedelta(hours=inicio), "fim": fim and AGORA + timedelta(hours=fim), "publicada": AGORA - timedelta(hours=8 + 30 * i)}
            for i, (t, titulo, resumo, texto, arte, fixada, inicio, fim) in enumerate((
    ("evento", "Exemplo: fim de semana de invasões", "Dragões Dourados de hora em hora em Lorencia, Devias e Noria, até domingo à noite.",
     "Durante o evento, a invasão dourada acontece **de hora em hora**, no lugar do horário de sempre.\n\n## Como participar\n\n- Fique de olho no aviso azul no alto da tela, que diz o mapa.\n"
     "- Aperte **H** no jogo para ver quanto falta para a próxima.\n- Vá em party: o Zen que cai é dividido em partes iguais.\n\n## O que cai\n\nAs caixas são as mesmas de sempre. Só a quantidade de invasões muda.", "lamina", True, -5, 50),
    ("aviso", "Exemplo: manutenção na quarta de manhã", "O servidor sai do ar por cerca de 30 minutos. Quem estiver no jogo é salvo antes.",
     "O servidor para na quarta, às 6h, e volta por volta das 6h30.\n\nVocê não perde nada: o personagem é salvo antes de o servidor fechar.\nDepois, abra pelo MU Fenrir para ele se atualizar.", "raio", False, None, None),
    ("evento", "Exemplo: torneio de x1 na arena", "Chave única, melhor de três, com inscrição no chat até a hora de começar.",
     "Inscreva-se falando com a equipe no jogo.\n\n- Todas as classes juntas.\n- Melhor de três.", "mago", False, 75, None)))]


def mercado_de_mentira(sql):
    if "vitrine" in sql:
        return VITRINE if modo == "povoado" else []
    if "resumo" in sql:
        return [{"vendidos": 3, "novos": 9}]
    if "carteira" not in sql:
        return [{"anuncio": 1}]
    linha = {"bencao": 0, "alma": 0, "recusa": None}
    ouro = [{**linha, "id": "i1", "lugar": "bau", "dados": item("Dark Phoenix Pants", 9, 17, "calca", 9, (REDUZ,), sorte=True)},
            {**linha, "id": "i2", "lugar": "bau", "dados": item("Elemental Shield", 6, 16, "escudo", 7, sorte=True, adicional="+8")},
            {**linha, "id": "i3", "lugar": "bau", "bencao": 30, "dados": item("Packed Jewel of Bless", 12, 30, "outro", 2, pacote=30)},
            {**linha, "id": "i4", "lugar": "bau", "alma": 10, "dados": item("Packed Jewel of Soul", 12, 31, "outro", 0, pacote=10)},
            {**linha, "id": "i5", "lugar": "guardado", "dados": item("Storm Crow Gloves", 10, 15, "luva", 11, (VIDA,), adicional="+16")}]
    dia = "2026-12-22T1{}:00:00Z"
    return [{"carteira": {"bencao": 84, "alma": 37, "coins": 25, "tem_pin": False}, "itens": ouro,
             "vendas": [{**VITRINE[0], "estado": "aberto", "fechado": None, "comprador": None},
                        {**VITRINE[6], "id": 12, "estado": "vendido", "fechado": dia.format(8), "comprador": "Gudrun"}],
             "extrato": [{"quando": dia.format(8), "tipo": "venda", "bencao": 0, "alma": 15, "coins": 0, "detalhe": "Ring of Ice", "item": VITRINE[6]["dados"]},
                         {"quando": dia.format(5), "tipo": "premio", "bencao": 0, "alma": 0, "coins": 25, "detalhe": "vencedor do evento"},
                         {"quando": dia.format(1), "tipo": "deposito", "bencao": 84, "alma": 22, "coins": 0, "detalhe": None}]}]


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


def doacao_de_mentira(sql, v):
    if "faixas" in sql:
        return [{"ate": a, "bonus": x} for a, x in ((49, 0), (99, 10), (199, 15), (10000, 20))]
    if "minhas" in sql:
        return [d for d in reversed(doacoes) if d["situacao"] not in ("aberta", "vencida")]
    if "situacao" in sql:
        return [{"situacao": d["situacao"], "pedido": None} for d in doacoes if d["id"] == v[1]]
    if "abrir" in sql:
        ganho = v[1] + v[1] * (0 if v[1] < 50 else 10 if v[1] < 100 else 15 if v[1] < 200 else 20) // 100
        doacoes.append({"id": len(doacoes) + 1, "centavos": v[1] * 100, "coins": ganho, "dias": 0, "situacao": "aberta", "criado": "2026-12-22T20:00:00Z"})
        return [{"numero": len(doacoes), "ganho": ganho}]
    return []


def vip_de_mentira(sql, v):
    if "vip_ate" in sql:
        pago = any(d["dias"] and d["situacao"] == "confirmada" for d in doacoes)
        return [{"ate": "2027-01-25T15:00:00Z" if pago else None, "sem_prazo": False}]
    doacoes.append({"id": len(doacoes) + 1, "centavos": v[1] * 100, "coins": 0, "dias": v[2], "situacao": "aberta", "criado": "2026-12-26T20:00:00Z"})
    return [{"numero": len(doacoes)}]


def pedido_de_mentira(numero, reais, email, oque):
    p.PIX_CHAVE, p.PIX_NOME = "chave@exemplo.com", "Loja Exemplo"
    return f"ORD{numero}", p.pix(reais * 100, numero)


def banco(sql, *v):
    if modo == "fora":
        raise HTTPException(503, p.FORA_DO_AR)
    if "site.noticias" in sql:
        return NOTICIAS if modo == "povoado" else []
    if "site.vip_" in sql:
        return vip_de_mentira(sql, v)
    if "doacao_" in sql:
        return doacao_de_mentira(sql, v)
    if "mercado" in sql:
        return mercado_de_mentira(sql)
    if "recuperar" in sql:
        return [{"usuario": u, "marca": "marca-" + s} for u, s in contas.items()] if v[0] == "joana@exemplo.com" else []
    if "trocar_email" in sql:
        emails[v[0]] = v[1]
        return [{"ok": True}]
    if "site.email" in sql:
        return [{"e": emails.get(v[0], "")}]
    if "conferir" in sql:
        return [{"m": "marca-" + v[1] if contas.get(v[0]) == v[1] else None}]
    if "marca" in sql:
        return [{"m": "marca-" + contas[v[0]] if v[0] in contas else None}]
    if "taxas" in sql:
        return [{"experiencia": 400.0, "nivel_maximo": 400, "servidores": 2, "contas": 128 if modo == "povoado" else 0, "nomes": "Odin e Thor"}]
    if "personagens" in sql:
        return [{**j, "mapa": m} for j, m in zip(JOGADORES[2:4], ("Lorencia", "Lost Tower"))] if v[0] == "joana" else []
    if "site.semana_premios" in sql:
        return [{"lugar": i + 1, "goblin": g, "coins": 0, "fim": fim_da_semana()} for i, g in enumerate((5000, 3000, 1500))]
    if modo == "vazio":
        return []
    if "site.semana" in sql:
        return semana_de_mentira("vencedores" in sql)
    if "guildas" in sql:
        return [{"nome": n, "pontos": pt, "membros": m} for n, pt, m in (("Matilha", 42, 14), ("Fiorde", 31, 9), ("Martelo", 8, 5))]
    if "pk" in sql:
        return sorted((j for j in JOGADORES if j["pk"]), key=lambda j: -j["pk"])
    return JOGADORES


def fim_da_semana():
    hoje = datetime.now(timezone(timedelta(hours=-3))).replace(hour=0, minute=0, second=0, microsecond=0)
    return (hoje + timedelta(days=7 - hoje.weekday())).isoformat()


def semana_de_mentira(vencedores):
    linhas = []
    for n, (tipo, topo, quantos) in enumerate((("evento", 1840, 24), ("heroi", 9, 2), ("pk", 21, 11), ("reset", 34, 18))):
        fila = random.Random(n + 10 * vencedores).sample(JOGADORES, 3 if vencedores else quantos)
        for i, j in enumerate(fila):
            pontos = max(1, round(topo * 0.86 ** i))
            linhas.append({"tipo": tipo, "lugar": i + 1, "nome": j["nome"], "pontos": pontos, **({"goblin": (5000, 3000, 1500)[i], "coins": 0} if vencedores else {"classe": j["classe"], "guilda": j["guilda"]})})
    return linhas


def trocar_modo(request):
    global modo
    if request.path_params["modo"] in DESFECHOS and doacoes:
        doacoes[-1]["situacao"] = DESFECHOS[request.path_params["modo"]]
    modo = request.path_params["modo"] if request.path_params["modo"] in MODOS else modo
    p._cache.clear()
    return PlainTextResponse(modo)


p.chamar_jogo, p.consultar, p.criar_pedido = jogo, banco, pedido_de_mentira
p.correio.SENHA, p.correio.enviar = "dev", lambda m: print(m.get_body(("plain",)).get_content(), flush=True)
p.MP_TOKEN = p.MP_SEGREDO = "" if os.environ.get("DEV_SEM_MP") else "dev"
p.app.router.routes.insert(0, Route("/dev/{modo}", trocar_modo))

if __name__ == "__main__":
    # No container o processo escuta em 0.0.0.0; quem limita a 127.0.0.1 é a publicação da porta.
    uvicorn.run(p.app, host=os.environ.get("DEV_HOST", "127.0.0.1"), port=8095, log_level="warning")
