"""Testes do site sem banco nem jogo: as duas dependências são trocadas por dublês."""
import os

os.environ.update(SITE_ORIGEM="https://mu.teste", SITE_HOST_ANTIGO="antigo.teste", SITE_CHAVE_API="chave", SITE_SEGREDO_SESSAO="segredo", SITE_DB_PW="x")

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
    contas, chamadas = {"joana": "senha-boa-1"}, []

    def jogo(metodo, caminho, **kw):
        chamadas.append((metodo, caminho))
        if caminho == "/api/status":
            return Resposta(200, '{"players": 7}')
        if metodo == "POST":
            nome = kw["json"]["loginName"]
            if nome in contas:
                return Resposta(409)
            contas[nome] = kw["json"]["password"]
            return Resposta(201)
        contas[caminho.split("/")[3]] = kw["json"]["password"]
        return Resposta(200)

    def banco(sql, *v):
        if "conferir" in sql:
            return [{"m": "marca-" + v[1] if contas.get(v[0]) == v[1] else None}]
        if "marca" in sql:
            return [{"m": "marca-" + contas[v[0]] if v[0] in contas else None}]
        if "taxas" in sql:
            return [{"experiencia": 1.0, "nivel_maximo": 400, "servidores": 3, "contas": len(contas)}]
        if "pk > 0" in sql or "personagens" in sql:
            return [{"nome": "Heroi", "classe": "Rage Fighter", "mapa": "Lost Tower"}, {"nome": "Outro", "classe": "Classe Nova"}]
        return [{"nome": "<b>Heroi</b>"}]

    monkeypatch.setattr(p, "chamar_jogo", jogo)
    monkeypatch.setattr(p, "consultar", banco)
    p._cache.clear()
    for limite in (p.pedidos_cadastro, p.contas_por_ip, p.contas_total, p.entradas_ip, p.entradas_conta, p.entradas_total, p.leituras):
        limite.usos.clear()
    c = TestClient(p.app, base_url="https://mu.teste", headers=ORIGEM)
    c.contas, c.chamadas = contas, chamadas
    return c


def criar(site, usuario="maria", senha="outra-boa-1", extra=None, **kw):
    return site.post("/api/cadastro", json={"usuario": usuario, "senha": senha, **(extra or {})}, **kw)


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
    r = antigo.get("/api/estado?x=1")
    assert (r.status_code, r.headers["location"]) == (308, "https://mu.teste/api/estado")
    assert antigo.get("/").headers["location"] == "https://mu.teste/"
    assert antigo.get("/atualizacao/versao.json").status_code == 200
    assert antigo.post("/api/entrar", json={}, headers={"origin": "https://antigo.teste"}).status_code == 403
    assert site.get("/").status_code == 200
