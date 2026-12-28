"""Testes do site sem banco nem jogo: as duas dependências são trocadas por dublês."""
import base64
import hashlib
import hmac
import json
import os
import re
from pathlib import Path

os.environ.update(SITE_ORIGEM="https://mu.teste", SITE_HOST_ANTIGO="antigo.teste www.mu.teste", SITE_CHAVE_API="chave", SITE_SEGREDO_SESSAO="segredo", SITE_DB_PW="x")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import principal as p  # noqa: E402

ORIGEM = {"origin": "https://mu.teste"}


class Resposta:
    def __init__(self, status, corpo=None):
        self.status_code, self._corpo = status, corpo

    def json(self):
        return self._corpo


@pytest.fixture
def site(monkeypatch):
    contas, chamadas, emails = {"joana": "senha-boa-1"}, [], {}

    def jogo(metodo, caminho, **kw):
        chamadas.append((metodo, caminho))
        if caminho == "/api/status":
            return Resposta(200, '{"players": 7}')
        if metodo == "POST":
            nome = kw["json"]["loginName"]
            if nome in contas:
                return Resposta(409)
            contas[nome] = kw["json"]["password"]
            emails[nome] = kw["json"]["eMail"]
            return Resposta(201)
        contas[caminho.split("/")[3]] = kw["json"]["password"]
        return Resposta(200)

    def banco(sql, *v):
        if "recuperar" in sql:
            return [{"usuario": u, "marca": f"link-{contas[u]}-{e}"} for u, e in emails.items() if e == v[0]]
        if "marca_do_link" in sql:
            return [{"m": f"link-{contas[v[0]]}-{emails.get(v[0], '')}" if v[0] in contas else None}]
        if "trocar_email" in sql:
            emails[v[0]] = v[1]
            return [{"ok": True}]
        if "site.email" in sql:
            return [{"e": emails.get(v[0], "")}]
        if "conferir" in sql:
            return [{"m": "marca-" + v[1] if contas.get(v[0]) == v[1] else None}]
        if "marca" in sql:
            return [{"m": "marca-" + contas[v[0]] if v[0] in contas else None}]
        if "vip_ate" in sql:
            return [{"ate": None, "sem_prazo": False}]
        if "vip_abrir" in sql:
            chamadas.append(("vip", v))
            return [{"numero": 8}]
        if "doacao_faixas" in sql:
            return [{"ate": 49, "bonus": 0}, {"ate": 10000, "bonus": 20}]
        if "doacao_" in sql:
            chamadas.append(("doacao", v))
            return [{"numero": 7, "ganho": 250}]
        if "taxas" in sql:
            return [{"experiencia": 1.0, "nivel_maximo": 400, "servidores": 3, "contas": len(contas)}]
        if "pk > 0" in sql or "personagens" in sql:
            return [{"nome": "Heroi", "classe": "Rage Fighter", "mapa": "Lost Tower"}, {"nome": "Outro", "classe": "Classe Nova"}]
        return [{"nome": "<b>Heroi</b>"}]

    monkeypatch.setattr(p, "chamar_jogo", jogo)
    monkeypatch.setattr(p, "consultar", banco)
    p._cache.clear()
    for limite in (p.pedidos_cadastro, p.contas_por_ip, p.contas_total, p.entradas_ip, p.entradas_conta, p.entradas_total, p.leituras,
                   p.negocios, p.senhas_bau, p.gerar_pix, p.recuperar_ip, p.recuperar_email, p.recuperar_total):
        limite.usos.clear()
    c = TestClient(p.app, base_url="https://mu.teste", headers=ORIGEM)
    c.contas, c.chamadas, c.emails = contas, chamadas, emails
    return c


def criar(site, usuario="maria", senha="outra-boa-1", extra=None, **kw):
    return site.post("/api/cadastro", json={"usuario": usuario, "email": "Maria@Exemplo.com", "senha": senha, **(extra or {})}, **kw)


def test_pagina_com_cabecalhos_de_seguranca(site):
    r = site.get("/")
    assert r.status_code == 200 and "MU Fenrir" in r.text
    assert "default-src 'none'" in r.headers["content-security-policy"]
    assert r.headers["x-frame-options"] == "DENY"
    assert site.head("/").status_code == 200


def test_estado(site):
    assert site.get("/api/estado").json()["online"] == 7


def test_cadastro_e_repetido(site):
    assert criar(site, "Maria").status_code == 201
    assert "maria" in site.contas
    assert criar(site, "maria").status_code == 409


@pytest.mark.parametrize("usuario", ["abc", "a" * 11, "com espaco", "joão1", "../x1", "test0", "testgm", "socket", "admin1", "gmdavid"])
def test_usuarios_recusados(site, usuario):
    assert criar(site, usuario).status_code in (400, 409)
    assert not site.chamadas


@pytest.mark.parametrize("senha", ["curta", "x" * 21, "com espaço 1", "maria123"])
def test_senhas_recusadas(site, senha):
    assert criar(site, "maria123", senha).status_code == 400


def test_email_vai_para_o_jogo(site):
    assert criar(site, "maria", extra={"email": " Maria.S+mu@Exemplo.com.br "}).status_code == 201
    assert site.emails["maria"] == "maria.s+mu@exemplo.com.br"


@pytest.mark.parametrize("email", ["", "maria", "maria@", "@exemplo.com", "maria@exemplo", "ma ria@exemplo.com", "a@b..com", "a@-b.com", "x" * 95 + "@a.com", "a@b.com\n"[:-1] + "\nc"])
def test_emails_recusados(site, email):
    r = criar(site, extra={"email": email})
    assert r.status_code == 400 and "e-mail" in r.json()["detail"]
    assert not site.chamadas


def test_cadastro_sem_email_e_recusado(site):
    assert site.post("/api/cadastro", json={"usuario": "maria", "senha": "outra-boa-1"}).status_code == 400
    assert not site.chamadas


@pytest.fixture
def caixa(site, monkeypatch):
    """O site com o e-mail ligado e a Joana cadastrada. `enviados` guarda as mensagens."""
    site.emails["joana"], site.enviados = "joana@exemplo.com", []
    monkeypatch.setattr(p.correio, "SENHA", "x")
    monkeypatch.setattr(p.correio, "enviar", site.enviados.append)
    return site


def links(mensagem):
    return re.findall(r"https://mu\.teste/#nova-senha=(\S+)", mensagem.get_body(("plain",)).get_content())


def test_recuperar_senha(caixa):
    assert caixa.post("/api/recuperar", json={"email": " Joana@Exemplo.com "}).json() == {"ok": True}
    [m] = caixa.enviados
    [chave] = links(m)
    assert m["To"] == "joana@exemplo.com" and "suporte@mufenrironline.com.br" in m["From"]
    html = m.get_body(("html",)).get_content()
    assert chave in html and "joana" in html and "60 minutos" in html
    assert caixa.post("/api/recuperar/conta", json={"chave": chave}).json() == {"usuario": "joana"}
    assert caixa.post("/api/recuperar/senha", json={"chave": chave, "nova": "curta"}).status_code == 400
    assert caixa.contas["joana"] == "senha-boa-1"
    assert caixa.post("/api/recuperar/senha", json={"chave": chave, "nova": "senha-nova-2"}).status_code == 200
    assert caixa.contas["joana"] == "senha-nova-2"
    assert caixa.get("/api/conta").json()["usuario"] == "joana"  # já sai conectada
    assert caixa.post("/api/recuperar/senha", json={"chave": chave, "nova": "senha-nova-3"}).status_code == 410  # uma vez só
    assert caixa.contas["joana"] == "senha-nova-2"


def test_recuperar_nao_conta_quem_tem_conta(caixa):
    com, sem = (caixa.post("/api/recuperar", json={"email": e}) for e in ("joana@exemplo.com", "ninguem@exemplo.com"))
    assert (com.status_code, com.json()) == (sem.status_code, sem.json()) and len(caixa.enviados) == 1


def test_recuperar_varias_contas(caixa):
    criar(caixa, "maria")
    criar(caixa, "maria2")
    caixa.post("/api/recuperar", json={"email": "maria@exemplo.com"})
    chaves = links(caixa.enviados[0])
    assert [caixa.post("/api/recuperar/conta", json={"chave": c}).json()["usuario"] for c in chaves] == ["maria", "maria2"]


def test_recuperar_chave_ruim_ou_vencida(caixa, monkeypatch):
    sessao = p.sessoes.dumps(["joana", "marca-senha-boa-1"])  # o cookie de sessão não serve de link
    for chave in ("", "x", sessao, p.recuperacoes.dumps(["joana", None]), p.recuperacoes.dumps(["ninguem", "marca-x"])):
        assert caixa.post("/api/recuperar/conta", json={"chave": chave}).status_code == 410
    boa = p.recuperacoes.dumps(["joana", "link-senha-boa-1-joana@exemplo.com"])
    assert caixa.post("/api/recuperar/conta", json={"chave": boa}).status_code == 200
    monkeypatch.setattr(p, "MINUTOS_DO_LINK", -1)
    assert caixa.post("/api/recuperar/senha", json={"chave": boa, "nova": "senha-nova-2"}).status_code == 410
    assert caixa.contas["joana"] == "senha-boa-1"


def test_recuperar_com_a_conta_no_jogo(caixa, monkeypatch):
    monkeypatch.setattr(p, "chamar_jogo", lambda *a, **kw: Resposta(409))
    r = caixa.post("/api/recuperar/senha", json={"chave": p.recuperacoes.dumps(["joana", "link-senha-boa-1-joana@exemplo.com"]), "nova": "senha-nova-2"})
    assert r.status_code == 409 and "no jogo" in r.json()["detail"]


def test_recuperar_tem_limites(caixa):
    codigos = [caixa.post("/api/recuperar", json={"email": "joana@exemplo.com"}).status_code for _ in range(4)]
    assert codigos == [200, 200, 200, 429] and len(caixa.enviados) == 3
    codigos = [caixa.post("/api/recuperar", json={"email": f"a{i}@exemplo.com"}).status_code for i in range(2)]
    assert codigos == [200, 429]  # 5 por IP


def test_trocar_email(caixa):
    novo = {"email": " Joana.Nova@Exemplo.com", "senha": "senha-boa-1"}
    assert caixa.post("/api/email", json=novo).status_code == 401  # sem entrar
    caixa.post("/api/recuperar", json={"email": "joana@exemplo.com"})
    [antigo] = links(caixa.enviados[0])
    caixa.post("/api/entrar", json={"usuario": "joana", "senha": "senha-boa-1"})
    assert caixa.get("/api/conta").json()["email"] == "joana@exemplo.com"
    assert caixa.post("/api/email", json={**novo, "senha": "errada-123"}).status_code == 401
    assert caixa.post("/api/email", json={**novo, "email": "joana"}).status_code == 400
    assert caixa.emails["joana"] == "joana@exemplo.com"
    assert caixa.post("/api/email", json=novo).json() == {"email": "joana.nova@exemplo.com"}
    assert caixa.get("/api/conta").json()["email"] == "joana.nova@exemplo.com"
    assert caixa.post("/api/recuperar/conta", json={"chave": antigo}).status_code == 410  # o link do endereço antigo morre


def test_recuperar_sem_a_caixa(site):
    r = site.post("/api/recuperar", json={"email": "joana@exemplo.com"})
    assert r.status_code == 503 and "suporte@mufenrironline.com.br" in r.json()["detail"]


def test_envio_tenta_de_novo_e_nao_registra_o_endereco(monkeypatch, capsys):
    tentativas = []

    class Servidor:
        def __init__(self, *a, **kw):
            tentativas.append(a)
            if len(tentativas) == 1:
                raise TimeoutError("joana@exemplo.com")

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def login(self, *a):
            if len(tentativas) == 3:
                raise p.correio.smtplib.SMTPAuthenticationError(535, b"joana@exemplo.com")

        def send_message(self, m):
            pass

    monkeypatch.setattr(p.correio.smtplib, "SMTP_SSL", Servidor)
    monkeypatch.setattr(p.correio.time, "sleep", lambda s: None)
    m = p.correio.recuperacao("joana@exemplo.com", [("joana", "https://mu.teste/#nova-senha=x")], "https://mu.teste", 60)
    assert p.correio.enviar(m) and len(tentativas) == 2
    assert not p.correio.enviar(m) and len(tentativas) == 3  # senha errada da caixa: não insiste
    saida = capsys.readouterr().out
    assert "SMTPAuthenticationError 535" in saida and "joana" not in saida


def test_doacao(site, monkeypatch):
    assert site.get("/api/doacao").json() == {"aberta": False, "automatica": False, "faixas": [{"ate": 49, "bonus": 0}, {"ate": 10000, "bonus": 20}]}
    assert site.post("/api/doacao", json={"reais": 10}).status_code == 403  # sem chave Pix não abre
    monkeypatch.setattr(p, "PIX_CHAVE", "chave@exemplo.com")
    assert site.post("/api/doacao", json={"reais": 10}).status_code == 401
    assert site.post("/api/doacao/paguei", json={"numero": 7}).status_code == 401
    assert site.get("/api/doacao/minhas").status_code == 401
    site.post("/api/entrar", json={"usuario": "joana", "senha": "senha-boa-1"})
    for ruim in (0, -5, 10_001, 1.5, "x"):
        assert site.post("/api/doacao", json={"reais": ruim}).status_code == 422
    r = site.post("/api/doacao", json={"reais": 25}).json()
    assert (r["numero"], r["coins"]) == (7, 250) and "540525.00" in r["codigo"] and r["qr"].startswith("data:image/svg+xml")
    assert site.chamadas[-1] == ("doacao", ("joana", 25))
    assert site.post("/api/doacao/paguei", json={"numero": 7}).status_code == 200


def test_vip_sem_mercado_pago(site, monkeypatch):
    assert site.get("/api/vip").json() == {"aberta": False, "automatica": False, "reais": 50, "dias": 30}
    assert site.post("/api/vip", json={"reais": 50}).status_code == 403
    monkeypatch.setattr(p, "PIX_CHAVE", "chave@exemplo.com")
    assert site.get("/api/vip/meu").status_code == site.post("/api/vip", json={"reais": 50}).status_code == 401
    site.post("/api/entrar", json={"usuario": "joana", "senha": "senha-boa-1"})
    assert site.post("/api/vip", json={"reais": 1}).status_code == 409 and not site.chamadas  # preço que não é o da casa
    r = site.post("/api/vip", json={"reais": 50}).json()
    assert (r["numero"], r["dias"]) == (8, 30) and "540550.00" in r["codigo"] and "coins" not in r
    assert site.chamadas == [("vip", ("joana", 50, 30))]
    monkeypatch.setattr(p, "VIP_REAIS", 0)
    assert site.get("/api/vip").json()["aberta"] is False and site.post("/api/vip", json={"reais": 50}).status_code == 403


def test_pix_no_padrao_do_banco_central(monkeypatch):
    # Valor de conferência do CRC-16/CCITT-FALSE, o que o BR Code usa.
    assert f"{p.binascii.crc_hqx(b'123456789', 0xFFFF):04X}" == "29B1"
    monkeypatch.setattr(p, "PIX_CHAVE", "123e4567-e12b-12d1-a456-426655440000")
    monkeypatch.setattr(p, "PIX_NOME", "José da Conceição & Filhos Muito Compridos")
    monkeypatch.setattr(p, "PIX_CIDADE", "São Paulo")
    codigo, campos = p.pix(12345, 42), {}
    resto = codigo
    while resto:
        campos[resto[:2]], resto = resto[4:4 + int(resto[2:4])], resto[4 + int(resto[2:4]):]
    assert campos["26"] == "0014br.gov.bcb.pix0136123e4567-e12b-12d1-a456-426655440000"
    assert (campos["54"], campos["59"], campos["60"], campos["62"]) == ("123.45", "Jose da Conceicao  Filhos", "Sao Paulo", "0508FENRIR42")
    assert campos["63"] == f"{p.binascii.crc_hqx(codigo[:-4].encode(), 0xFFFF):04X}"


def test_campo_isca(site):
    assert criar(site, extra={"apelido": "robô"}).status_code == 400
    assert not site.chamadas


def test_outra_origem_nao_envia_formulario(site):
    for origem in ("https://mal.exemplo", "null"):
        assert criar(site, headers={"origin": origem}).status_code == 403
    sem = TestClient(p.app, base_url="https://mu.teste")
    assert sem.post("/api/sair").status_code == 403


def test_tres_contas_por_ip_por_dia(site):
    ip = {"x-forwarded-for": "1.2.3.4, 9.9.9.9"}
    assert [criar(site, f"jogador{i}", headers=ip).status_code for i in range(4)] == [201, 201, 201, 429]
    # Mudar o começo do cabeçalho (que o visitante controla) não escapa do limite.
    assert criar(site, "jogador8", headers={"x-forwarded-for": "5.5.5.5, 9.9.9.9"}).status_code == 429
    assert criar(site, "jogador9", headers={"x-forwarded-for": "8.8.8.8"}).status_code == 201


def test_cadastro_fechado(site, monkeypatch):
    monkeypatch.setattr(p, "ABERTO", False)
    assert criar(site).status_code == 403


def test_conta_exige_login(site):
    assert site.get("/api/conta").status_code == 401
    site.cookies.set(p.COOKIE, "forjado.x.y")
    assert site.get("/api/conta").status_code == 401


def test_entrar_trocar_senha_e_derrubar_outra_sessao(site):
    outra = TestClient(p.app, base_url="https://mu.teste", headers=ORIGEM)
    for c in (site, outra):
        r = c.post("/api/entrar", json={"usuario": "joana", "senha": "senha-boa-1"})
        assert r.status_code == 200
        cookie = r.headers["set-cookie"].lower()
        assert "httponly" in cookie and "secure" in cookie and "samesite=strict" in cookie
    assert site.post("/api/senha", json={"atual": "errada-123", "nova": "nova-boa-22"}).status_code == 401
    assert site.post("/api/senha", json={"atual": "senha-boa-1", "nova": "nova-boa-22"}).status_code == 200
    assert site.get("/api/conta").status_code == 200
    assert outra.get("/api/conta").status_code == 401


def test_forca_bruta_na_mesma_conta(site):
    codigos = [site.post("/api/entrar", json={"usuario": "joana", "senha": f"errada-{i}"},
                         headers={"x-forwarded-for": f"7.7.7.{i}"}).status_code for i in range(11)]
    assert codigos == [401] * 10 + [429]


def test_ranking_desconhecido(site):
    assert site.get("/api/ranking/contas").status_code == 404
    assert site.get("/api/ranking/pk").status_code == 200


def test_semana_junta_premios_lugares_e_vencedores(site, monkeypatch):
    respostas = {"semana_premios": [{"lugar": 1, "goblin": 5000, "coins": 0, "fim": "2027-01-04T03:00:00Z"}], "semana_vencedores": [{"tipo": "pk", "lugar": 1, "nome": "Outro"}],
                 "site.semana ": [{"tipo": "reset", "lugar": 1, "nome": "Heroi", "classe": "Rage Fighter", "pontos": 3}]}
    monkeypatch.setattr(p, "consultar", lambda sql, *v: next(r for trecho, r in respostas.items() if trecho in sql))
    dados = site.get("/api/semana").json()
    assert dados["premios"][0]["goblin"] == 5000 and dados["vencedores"][0]["nome"] == "Outro"
    assert dados["lugares"][0]["classe"] == "Lutador da Fúria"


def test_classe_em_portugues_e_mapa_em_ingles(site):
    assert [l["classe"] for l in site.get("/api/ranking/pk").json()] == ["Lutador da Fúria", "Classe Nova"]
    site.post("/api/entrar", json={"usuario": "joana", "senha": "senha-boa-1"})
    heroi = site.get("/api/conta").json()["personagens"][0]
    assert (heroi["classe"], heroi["mapa"]) == ("Lutador da Fúria", "Lost Tower")


def test_erros_do_fastapi_em_portugues(site):
    assert site.get("/nao-existe").json() == {"detail": "Página não encontrada."}
    assert site.get("/api/sair").json()["detail"] in ("Método não permitido.", "Página não encontrada.")
    r = site.post("/api/entrar", json={"usuario": "x" * 51})
    assert (r.status_code, r.json()) == (422, {"detail": "Confira os campos e tente de novo."})
    assert site.get("/api/ranking/contas").json() == {"detail": "Ranking não encontrado."}


def test_endereco_antigo_leva_ao_novo_e_mantem_as_atualizacoes(site):
    antigo = TestClient(p.app, base_url="https://antigo.teste", follow_redirects=False)
    r = antigo.get("/api/ranking/nivel?x=1")
    assert (r.status_code, r.headers["location"]) == (308, "https://mu.teste/api/ranking/nivel")
    www = TestClient(p.app, base_url="https://www.mu.teste", follow_redirects=False)
    assert www.get("/").headers["location"] == "https://mu.teste/"
    assert antigo.get("/").headers["location"] == "https://mu.teste/"
    for caminho in ("/atualizacao/versao.json", "/ServerList.json", "/novidades.json"):  # o launcher antigo busca ali e não segue o 308
        assert antigo.get(caminho).status_code == 200
    assert "location" not in antigo.get("/api/estado").headers
    assert antigo.post("/api/entrar", json={}, headers={"origin": "https://antigo.teste"}).status_code == 403
    assert site.get("/").status_code == 200


def test_novidades_contam_cada_versao_lancada(site):
    versoes = site.get("/novidades.json").json()
    lancadas = [v for v in versoes if "data" in v]
    manifesto = json.loads(base64.b64decode(site.get("/atualizacao/versao.json").json()["dados"]))
    assert (lancadas[0]["versao"], lancadas[0]["data"], lancadas[0]["resumo"]) == (manifesto["versao"], manifesto["data"], manifesto["notas"])
    numeros = [[*map(int, v["versao"].split("."))] for v in lancadas]
    assert numeros == sorted(numeros, reverse=True) and versoes[-len(lancadas):] == lancadas and len(versoes) - len(lancadas) <= 1
    for v in versoes:
        assert set(v) <= {"versao", "data", "resumo", "novo", "melhorou", "corrigido"} and v["resumo"]
        itens = [i for g in ("novo", "melhorou", "corrigido") for i in v.get(g, [])]
        assert itens and all(isinstance(i, str) and i for i in itens)


# ---------- notícias ----------
def test_noticias_mostra_o_que_a_equipe_publicou(site, monkeypatch):
    noticia = {"id": 3, "tipo": "evento", "titulo": "<b>Torneio</b>", "resumo": "x", "texto": "y", "arte": "mago", "fixada": True, "inicio": None, "fim": None, "publicada": "2026-12-28T17:00:00Z"}
    pedidos = []
    monkeypatch.setattr(p, "consultar", lambda sql, *v: pedidos.append(sql) or [noticia])
    p._cache.clear()
    assert site.get("/api/noticias").json() == [noticia]
    assert site.get("/api/noticias").json() == [noticia] and pedidos == ["select * from site.noticias()"]  # a segunda sai da memória
    assert site.post("/api/noticias", json=noticia, headers={"origin": p.ORIGEM}).status_code == 405  # o site só lê


def test_as_imagens_das_noticias_sao_as_mesmas_em_todo_lugar():
    raiz = Path(__file__).resolve().parents[3]
    ler = lambda caminho: (raiz / caminho).read_text(encoding="utf-8")
    recortes = lambda css: {nome: resto.replace("/noticias/arquivo", "").replace("?v=10", "") for nome, resto in re.findall(r'\[data-arte="(\w+)"\] (\{ --pintura: url.*?--zoom.*?\})', css)}
    site, painel = recortes(ler("publico/site/app/estatico/estilo.css")), recortes(ler("publico/jogo/mercado/noticias/pagina.css"))
    assert site == painel and len(site) == 7
    assert set(re.findall(r'name="arte" value="(\w+)"', ler("publico/jogo/mercado/noticias/pagina.html"))) == set(site)
    listas = re.findall(r"arte_? (?:not )?in \(([^)]*)\)", ler("publico/backup/noticias.sql"))
    assert len(listas) == 2 and all(set(re.findall(r"\w+", x)) == set(site) for x in listas)


# ---------- mercado ----------
ITEM = "11111111-2222-3333-4444-555555555555"


@pytest.fixture
def loja(site, monkeypatch):
    """O site com a joana dentro. `loja.pedidos` guarda o que foi ao banco e ao jogo; `loja.recusa` faz o jogo recusar."""
    site.post("/api/entrar", json={"usuario": "joana", "senha": "senha-boa-1"})
    banco, site.pedidos, site.recusa = p.consultar, [], None

    def consultar(sql, *v):
        if "mercado" not in sql:
            return banco(sql, *v)
        site.pedidos.append((sql, v))
        return [{"anuncio": 7, "vendidos": 0, "novos": 0}]

    def jogo(metodo, caminho, **kw):
        site.pedidos.append((caminho, kw["json"]))
        return Resposta(409, {"erro": site.recusa}) if site.recusa else Resposta(200, {"itens": 1})

    monkeypatch.setattr(p, "consultar", consultar)
    monkeypatch.setattr(p, "chamar_jogo", jogo)
    return site


ACOES = {
    "vender": {"item": ITEM, "bencao": 30, "alma": 30}, "guardar": {"itens": [ITEM]}, "sacar-item": {"item": ITEM}, "sacar-joias": {"bencao": 1},
    "anunciar": {"item": ITEM, "coins": 5}, "cancelar": {"anuncio": 7}, "comprar": {"anuncio": 7, "bencao": 30, "alma": 30},
}


@pytest.mark.parametrize("acao", ACOES)
def test_mercado_exige_login_e_origem(site, loja, acao):
    fora = TestClient(p.app, base_url="https://mu.teste", headers=ORIGEM)
    assert fora.post("/api/mercado/" + acao, json=ACOES[acao]).status_code == 401
    assert loja.post("/api/mercado/" + acao, json=ACOES[acao], headers={"origin": "https://mal.exemplo"}).status_code == 403
    assert not loja.pedidos
    assert loja.post("/api/mercado/" + acao, json=ACOES[acao]).status_code == 200


def test_mercado_usa_a_conta_da_sessao(loja):
    # Um usuário mandado no corpo não vale nada: quem decide é o cookie.
    loja.post("/api/mercado/comprar", json={**ACOES["comprar"], "usuario": "maria"})
    loja.post("/api/mercado/vender", json={**ACOES["vender"], "conta": "maria"})
    assert loja.pedidos[0][1] == ("joana", 7, 30, 30, 0)
    assert loja.pedidos[1] == ("/api/mercado/joana/vender", {"bencao": 30, "alma": 30, "coins": 0, "item": ITEM, "pin": ""})


@pytest.mark.parametrize("acao, corpo", [
    ("comprar", {"anuncio": 7, "bencao": -1}), ("comprar", {"anuncio": 7, "alma": 10_001}), ("comprar", {"anuncio": 0}), ("vender", {"item": "x' or 1"}),
    ("sacar-joias", {"bencao": -5}), ("sacar-joias", {"bencao": 1.5}), ("guardar", {"itens": []}), ("guardar", {"itens": [ITEM] * 241}),
])
def test_mercado_recusa_valores_invalidos(loja, acao, corpo):
    assert loja.post("/api/mercado/" + acao, json=corpo).status_code == 422
    assert not loja.pedidos


def test_mercado_repassa_a_recusa_do_jogo(loja):
    loja.recusa = "Saia do jogo antes."
    r = loja.post("/api/mercado/guardar", json=ACOES["guardar"])
    assert (r.status_code, r.json()) == (409, {"detail": "Saia do jogo antes."})


def test_mercado_senha_do_bau_por_tentativa(loja):
    loja.recusa = "O baú tem senha no jogo. Confira a senha do baú."
    codigos = [loja.post("/api/mercado/guardar", json={**ACOES["guardar"], "pin": f"{i:04}"}).status_code for i in range(11)]
    assert codigos == [409] * 10 + [429]


def test_vitrine_e_publica(site, loja):
    fora = TestClient(p.app, base_url="https://mu.teste")
    assert fora.get("/api/mercado").status_code == 200
    assert fora.get("/api/mercado/conta").status_code == 401


# ---------- Mercado Pago ----------
PIX_MP = "00020126580014br.gov.bcb.pix0136b76aa9c2-2ec4-4110-954e-ebfe34f05b61520400005303986540525.005802BR5912Loja Exemplo6009Sao Paulo62070503***6304B70B"


@pytest.fixture
def mp(site, monkeypatch):
    """O site com o Mercado Pago ligado: `pedido` é o que a API devolve, `aplicados` o que chega ao banco."""
    monkeypatch.setattr(p, "MP_TOKEN", "token-de-mentira")
    monkeypatch.setattr(p, "MP_SEGREDO", "assinatura")
    monkeypatch.setattr(p.time, "sleep", lambda s: None)
    site.pedido = {"id": "ORD01ABC", "status": "action_required", "status_detail": "waiting_transfer", "external_reference": "mufenrir-7",
                   "total_paid_amount": None, "transactions": {"payments": [{"payment_method": {"id": "pix", "qr_code": PIX_MP}}]}}
    site.enviados, site.aplicados, site.ligados, site.api, site.doacao = [], [], [], 200, "aberta"
    site.conta = {"id": 1, "tags": ["normal"]}
    antes = p.consultar

    def api(metodo, url, **kw):
        if url.endswith("/users/me"):
            return Resposta(200, site.conta) if site.conta else Resposta(500, {})
        site.enviados.append((metodo, url, kw))
        return Resposta(site.api if site.api != 200 or metodo == "GET" else 201, site.pedido)

    def banco(sql, *v):
        if "doacao_mercado_pago" in sql:
            site.aplicados.append(v)
            site.doacao = {"pago": "confirmada", "estornado": "estornada", "vencido": "vencida"}[v[2]]
            return [{"situacao": site.doacao}]
        if "doacao_situacao" in sql:
            return [{"situacao": site.doacao, "pedido": "ORD01ABC"}] if v == ("joana", 7) else []
        if "doacao_pendentes" in sql:
            return [{"pedido": "ORD01ABC"}]
        if "doacao_pedido" in sql:
            site.ligados.append(v)
            return [{}]
        return antes(sql, *v)

    monkeypatch.setattr(p.httpx, "request", api)
    monkeypatch.setattr(p, "consultar", banco)
    return site


def avisar(site, codigo="ORD01ABC", segredo="assinatura", tipo="order", corpo=None, **cabecalhos):
    manifesto = f"id:{codigo.lower()};request-id:pedido-1;ts:1742505638683;"
    v1 = hmac.new(segredo.encode(), manifesto.encode(), hashlib.sha256).hexdigest()
    return site.post(f"/api/doacao/aviso?data.id={codigo}&type={tipo}", json=corpo or {"live_mode": True, "data": {"status": "processed"}},
                     headers={"origin": "", "x-request-id": "pedido-1", "x-signature": f"ts=1742505638683,v1={v1}", **cabecalhos})


def pagar(site, valor="25.00"):
    site.pedido.update(status="processed", status_detail="accredited", total_paid_amount=valor)


def test_mp_gera_o_pix(mp):
    assert mp.get("/api/doacao").json()["automatica"] is True
    assert mp.post("/api/doacao", json={"reais": 25, "email": "a@b.com"}).status_code == 401
    mp.post("/api/entrar", json={"usuario": "joana", "senha": "senha-boa-1"})
    for ruim in ("", "sem-arroba", "a@b"):
        assert mp.post("/api/doacao", json={"reais": 25, "email": ruim}).status_code == 400 and not mp.enviados
    r = mp.post("/api/doacao", json={"reais": 25, "email": "Doador@Exemplo.com"})
    assert r.status_code == 201 and "token-de-mentira" not in r.text
    assert (r.json()["codigo"], r.json()["nome"], r.json()["automatica"]) == (PIX_MP, "Loja Exemplo", True)
    metodo, url, kw = mp.enviados[0]
    assert (metodo, url) == ("POST", "https://api.mercadopago.com/v1/orders") and kw["headers"]["X-Idempotency-Key"]
    assert (kw["json"]["external_reference"], kw["json"]["total_amount"], kw["json"]["payer"]) == ("mufenrir-7", "25.00", {"email": "doador@exemplo.com"})
    assert mp.ligados == [(7, 25, "ORD01ABC")]
    assert mp.post("/api/doacao/paguei", json={"numero": 7}).status_code == 409


def test_mp_vende_o_vip(mp):
    mp.post("/api/entrar", json={"usuario": "joana", "senha": "senha-boa-1"})
    assert mp.post("/api/vip", json={"reais": 50, "email": "sem-arroba"}).status_code == 400 and not mp.enviados
    r = mp.post("/api/vip", json={"reais": 50, "email": "a@b.com"})
    assert (r.status_code, r.json()["numero"], r.json()["codigo"], r.json()["dias"]) == (201, 8, PIX_MP, 30)
    corpo = mp.enviados[0][2]["json"]
    assert (corpo["external_reference"], corpo["total_amount"], corpo["description"]) == ("mufenrir-8", "50.00", "MU Fenrir, VIP de 30 dias, nº 8")
    assert mp.ligados == [(8, 50, "ORD01ABC")]


def test_mp_fora_do_ar_nao_mostra_pix(mp, capsys):
    mp.post("/api/entrar", json={"usuario": "joana", "senha": "senha-boa-1"})
    mp.api = 500
    assert mp.post("/api/doacao", json={"reais": 25, "email": "doador@exemplo.com"}).status_code == 503
    mp.api, mp.pedido = 200, {"id": "ORD01ABC", "status": "processing", "transactions": {}}
    assert mp.post("/api/doacao", json={"reais": 25, "email": "doador@exemplo.com"}).status_code == 503
    assert not mp.ligados and "doador@exemplo.com" not in capsys.readouterr().out


def test_mp_aviso_so_vale_com_assinatura_e_consulta(mp):
    pagar(mp)
    assert avisar(mp, segredo="outra").status_code == 401
    assert avisar(mp, **{"x-signature": ""}).status_code == 401
    assert avisar(mp, **{"x-signature": "ts=1,v1=é".encode("latin-1")}).status_code == 401
    assert avisar(mp, **{"x-request-id": "trocado"}).status_code == 401
    assert mp.enviados == [] and mp.aplicados == []
    assert avisar(mp).status_code == 200
    assert mp.aplicados == [(7, "ORD01ABC", "pago", 2500)]
    # O corpo do aviso diz "processed", mas quem decide é a consulta.
    mp.aplicados.clear()
    mp.pedido.update(status="action_required", status_detail="waiting_transfer")
    assert avisar(mp).status_code == 200 and mp.aplicados == []


@pytest.mark.parametrize("situacao,detalhe,evento", [
    ("refunded", "refunded", "estornado"), ("charged_back", "in_process", "estornado"), ("charged_back", "settled", "estornado"),
    ("charged_back", "reimbursed", None), ("processed", "partially_refunded", None), ("canceled", "expired", "vencido"),
    ("failed", "expired", "vencido"), ("processing", "in_process", None)])
def test_mp_situacoes(mp, situacao, detalhe, evento):
    mp.pedido.update(status=situacao, status_detail=detalhe, total_paid_amount="25.00")
    assert avisar(mp).status_code == 200
    assert mp.aplicados == ([(7, "ORD01ABC", evento, None)] if evento else [])


def test_mp_ignora_o_que_nao_e_daqui(mp):
    pagar(mp)
    for referencia in ("cobranca-7", None, "mufenrir-7x", "xmufenrir-7"):
        mp.pedido["external_reference"] = referencia
        assert avisar(mp).status_code == 200
    mp.pedido["external_reference"] = "mufenrir-7"
    assert avisar(mp, "ORDOUTRO").status_code == 200  # a API devolveu outro pedido
    assert avisar(mp, tipo="payment").status_code == 200
    mp.api = 404  # o botão de teste do painel manda um pedido que não existe
    assert avisar(mp).status_code == 200
    assert mp.aplicados == []
    mp.api = 500
    assert avisar(mp).status_code == 503  # o Mercado Pago tenta de novo


def test_mp_valor_estranho_vai_como_veio(mp):
    for valor, centavos in (("25.01", 2501), ("10", 1000), ("nada", 0), (None, 0), ("NaN", 0)):
        mp.aplicados.clear()
        pagar(mp, valor)
        assert avisar(mp).status_code == 200 and mp.aplicados[0][3] == centavos


def test_mp_pagina_confere_sem_o_aviso(mp):
    assert mp.get("/api/doacao/situacao/7").status_code == 401
    mp.post("/api/entrar", json={"usuario": "joana", "senha": "senha-boa-1"})
    assert mp.get("/api/doacao/situacao/8").status_code == 404
    assert mp.get("/api/doacao/situacao/7").json() == {"situacao": "aberta"}
    mp.get("/api/doacao/situacao/7")
    assert len(mp.enviados) == 1  # não repete a pergunta a cada consulta da página
    p._cache.clear()
    pagar(mp)
    assert mp.get("/api/doacao/situacao/7").json() == {"situacao": "confirmada"}


def test_mp_so_liga_com_as_duas_credenciais(mp, monkeypatch):
    monkeypatch.setattr(p, "MP_SEGREDO", "")
    assert mp.get("/api/doacao").json()["aberta"] is False
    assert avisar(mp, segredo="").status_code == 404
    monkeypatch.setattr(p, "PIX_CHAVE", "chave@exemplo.com")
    assert mp.get("/api/doacao").json() | {"faixas": 0} == {"aberta": True, "automatica": False, "faixas": 0}
    # Só o aviso dispensa a origem; o resto continua fechado.
    assert mp.post("/api/doacao", json={"reais": 5}, headers={"origin": "https://outro.site"}).status_code == 403


def marcar_teste(mp, sinal):
    meio = mp.pedido["transactions"]["payments"][0]["payment_method"]
    if sinal == "endereco":
        meio["ticket_url"] = "https://www.mercadopago.com.br/sandbox/payments/1/ticket"
    elif sinal == "nome":
        meio["qr_code"] = PIX_MP.replace("5912Loja Exemplo", "5918TESTUSER2054376092")
    else:
        mp.conta = {"id": 2, "tags": ["normal", "test_user"]}


@pytest.mark.parametrize("sinal", ["endereco", "nome", "conta"])
def test_mp_de_teste_nao_mostra_pix_nem_credita(mp, sinal, capsys):
    marcar_teste(mp, sinal)
    mp.post("/api/entrar", json={"usuario": "joana", "senha": "senha-boa-1"})
    assert mp.post("/api/doacao", json={"reais": 25, "email": "doador@exemplo.com"}).status_code == 503
    pagar(mp)
    assert avisar(mp).status_code == 200
    p._cache.pop("mp-ORD01ABC", None)
    assert mp.get("/api/doacao/situacao/7").json() == {"situacao": "aberta"}
    saida = capsys.readouterr().out
    assert mp.ligados == [] and mp.aplicados == [] and "de teste" in saida and "token-de-mentira" not in saida


def test_mp_aviso_de_teste_e_ignorado(mp):
    pagar(mp)
    assert avisar(mp, corpo={"live_mode": False}).status_code == 200 and mp.aplicados == []
    mp.conta = None  # sem saber da conta, um pedido sem sinal de teste segue valendo
    mp.pedido["transactions"]["payments"][0]["payment_method"]["ticket_url"] = "https://www.mercadopago.com.br/payments/1/ticket"
    assert avisar(mp).status_code == 200 and len(mp.aplicados) == 1


@pytest.mark.parametrize("no_pix, mostrado", [("5914BDAHFCBEG54907", ""), ("5912Loja Exemplo", "Loja Exemplo"), ("5907FENRIR7", "")])
def test_mp_nao_mostra_codigo_no_lugar_do_nome(mp, monkeypatch, no_pix, mostrado):
    monkeypatch.setattr(p, "criar_pedido", lambda *_: ("ORD01ABC", PIX_MP.replace("5912Loja Exemplo", no_pix)))
    mp.post("/api/entrar", json={"usuario": "joana", "senha": "senha-boa-1"})
    assert mp.post("/api/doacao", json={"reais": 25, "email": "a@b.com"}).json()["nome"] == mostrado
