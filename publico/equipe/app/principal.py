"""Fenrir Coins pelo hub do David. Só responde pela rede interna: nenhum domínio aponta para cá.

Cria moeda, então não confia em quem chama: o hub repassa o cookie do login compartilhado e ele é conferido aqui de novo.
As regras e o registro ficam no banco (publico/backup/equipe.sql).
"""
import os
from datetime import datetime, timezone
from uuid import UUID

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from psycopg.rows import dict_row
from pydantic import BaseModel, Field

from app.sso import COOKIE, VerificadorSSO

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.state.sso = VerificadorSSO(lambda: datetime.now(timezone.utc))


def exigir_login(request: Request) -> None:
    if request.app.state.sso.usuario(request.cookies.get(COOKIE)) is None:
        raise HTTPException(401, "Entre de novo pelo login.")


def consultar(sql: str, *valores) -> list[dict]:
    try:
        with psycopg.connect(host=os.environ.get("DB_HOST", "mu-online-db"), dbname="openmu", user="equipe",
                             password=os.environ.get("EQUIPE_DB_PW", ""), connect_timeout=5, autocommit=True,
                             row_factory=dict_row) as conexao:
            return conexao.execute(sql, valores).fetchall()
    except psycopg.errors.RaiseException as erro:  # recusa das regras, já escrita para quem lê
        raise HTTPException(409, erro.diag.message_primary) from None
    except psycopg.Error as erro:
        print("banco:", type(erro).__name__, flush=True)
        raise HTTPException(503, "O banco do jogo não respondeu.") from None


class Credito(BaseModel):
    pedido: UUID  # gerado pela página: repetir o mesmo pedido não credita de novo
    personagem: str = Field(min_length=1, max_length=10)
    quantidade: int = Field(ge=-100_000, le=100_000)
    motivo: str = Field(min_length=1, max_length=120)


@app.get("/saude")
def saude():
    return {"ok": True}


@app.get("/jogadores", dependencies=[Depends(exigir_login)])
def jogadores(q: str = Query(min_length=2, max_length=10)):
    return consultar("select * from equipe.buscar(%s)", q)


@app.get("/registro", dependencies=[Depends(exigir_login)])
def registro():
    return consultar("select * from equipe.registro()")


@app.post("/creditos", dependencies=[Depends(exigir_login)])
def creditar(c: Credito):
    feito = consultar("select * from equipe.creditar(%s, %s, %s, %s)", c.pedido, c.personagem, c.quantidade, c.motivo)[0]
    print(f"credito {c.pedido}: {feito['coins']:+d} para {feito['personagem']}{' (repetido)' if feito['repetido'] else ''}", flush=True)
    return feito
