from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import principal
from app.sso import VerificadorSSO
from tests.sso_teste import LoginFalso

CREDITO = {"pedido": str(uuid4()), "personagem": "Lobo", "quantidade": 50, "motivo": "evento"}


@pytest.fixture
def login(monkeypatch):
    falso = LoginFalso()
    monkeypatch.setattr(principal.app.state, "sso", VerificadorSSO(lambda: datetime.now(timezone.utc), buscar=falso.publica))
    return falso


@pytest.fixture
def banco(monkeypatch):
    chamadas = []

    def falso(sql, *valores):
        chamadas.append((sql, valores))
        return [{"personagem": "Lobo", "coins": 50, "saldo": 80, "repetido": False}]

    monkeypatch.setattr(principal, "consultar", falso)
    return chamadas


@pytest.fixture
def cliente(login):
    return TestClient(principal.app)


def entrar(cliente, login, horas=1):
    cliente.cookies.set("sso_sessao", login.cookie(int((datetime.now(timezone.utc) + timedelta(hours=horas)).timestamp())))


def test_sem_login_nada_chega_ao_banco(cliente, banco):
    assert cliente.get("/jogadores?q=lo").status_code == 401
    assert cliente.get("/registro").status_code == 401
    assert cliente.post("/creditos", json=CREDITO).status_code == 401
    assert banco == []


def test_cookie_vencido_ou_de_outra_chave_nao_credita(cliente, login, banco):
    entrar(cliente, login, horas=-1)
    assert cliente.post("/creditos", json=CREDITO).status_code == 401
    entrar(cliente, LoginFalso())
    assert cliente.post("/creditos", json=CREDITO).status_code == 401
    assert banco == []


def test_com_login_credita(cliente, login, banco):
    entrar(cliente, login)
    r = cliente.post("/creditos", json=CREDITO)
    assert r.status_code == 200 and r.json()["saldo"] == 80
    assert banco[0][1][1:] == ("Lobo", 50, "evento")


@pytest.mark.parametrize("campo,valor", [("quantidade", 100_001), ("quantidade", 1.5), ("motivo", ""), ("personagem", ""), ("pedido", "x")])
def test_pedido_invalido_e_recusado(cliente, login, banco, campo, valor):
    entrar(cliente, login)
    assert cliente.post("/creditos", json={**CREDITO, campo: valor}).status_code == 422
    assert banco == []


def test_recusa_da_regra_chega_escrita(cliente, login, monkeypatch):
    def recusar(*_):
        raise HTTPException(409, "Personagem não encontrado: Lobo")

    monkeypatch.setattr(principal, "consultar", recusar)
    entrar(cliente, login)
    r = cliente.post("/creditos", json=CREDITO)
    assert r.status_code == 409 and "não encontrado" in r.json()["detail"]
