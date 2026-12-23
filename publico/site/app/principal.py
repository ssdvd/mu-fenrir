"""Site público do servidor: cadastro, rankings e conta do jogador."""
import json
import os
import re
import threading
import time
from collections import deque
from pathlib import Path

import httpx
import psycopg
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from itsdangerous import BadSignature, URLSafeTimedSerializer
from psycopg.rows import dict_row
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as ErroHttp

ORIGEM = os.environ["SITE_ORIGEM"].rstrip("/")
# Endereço que o site já teve. As páginas mudam para o novo; /atualizacao/ segue respondendo, porque os launchers já
# instalados buscam a versão ali.
HOST_ANTIGO = os.environ.get("SITE_HOST_ANTIGO", "")
JOGO = os.environ.get("JOGO_URL", "http://mu-online:8080")
CHAVE = os.environ["SITE_CHAVE_API"]
ABERTO = os.environ.get("SITE_CADASTRO_ABERTO", "1") == "1"
SEGURO = ORIGEM.startswith("https://")
COOKIE = "__Host-conta" if SEGURO else "conta"
VALIDADE = 2 * 3600
ESTATICO = Path(__file__).parent / "estatico"
FORA_DO_AR = "O servidor está iniciando ou em manutenção. Tente em instantes."

# Contas de fábrica do OpenMU (o preparo.sql as apaga todo dia) e nomes que passariam por equipe.
RESERVADOS = re.compile(r"^(test\d*|testgm\d*|testunlock|quest\d*|ancient|socket|admin.*|adm|gm.*|suporte|webzen|moderador)$")

# O banco guarda as classes em inglês. Os mapas ficam em inglês, como no jogo.
CLASSES = {
    "Dark Wizard": "Mago Negro", "Soul Master": "Mestre das Almas", "Grand Master": "Grão-Mestre",
    "Dark Knight": "Cavaleiro Negro", "Blade Knight": "Cavaleiro da Lâmina", "Blade Master": "Mestre da Lâmina",
    "Fairy Elf": "Elfa", "Muse Elf": "Elfa Musa", "High Elf": "Alta Elfa",
    "Magic Gladiator": "Gladiador Mágico", "Duel Master": "Mestre do Duelo",
    "Dark Lord": "Lorde das Trevas", "Lord Emperor": "Lorde Imperador",
    "Summoner": "Invocadora", "Bloody Summoner": "Invocadora Sangrenta", "Dimension Master": "Mestra das Dimensões",
    "Rage Fighter": "Lutador da Fúria", "Fist Master": "Mestre do Punho",
}

sessoes = URLSafeTimedSerializer(os.environ["SITE_SEGREDO_SESSAO"], salt="conta")
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


class Limite:
    """No máximo `n` ações por chave dentro da janela. Em memória: o site roda num processo só."""

    def __init__(self, n: int, janela: float):
        self.n, self.janela = n, janela
        self.usos: dict[str, deque] = {}
        self.trava = threading.Lock()

    def _fila(self, chave: str) -> deque:
        fila, agora = self.usos.get(chave, deque()), time.monotonic()
        while fila and fila[0] <= agora - self.janela:
            fila.popleft()
        return fila

    def livre(self, chave: str) -> bool:
        with self.trava:
            return len(self._fila(chave)) < self.n

    def usar(self, chave: str) -> None:
        with self.trava:
            fila = self._fila(chave)
            if len(fila) >= self.n:
                raise HTTPException(429, "Muitas tentativas. Espere um pouco e tente de novo.")
            if len(self.usos) > 50_000:  # ataque com muitos IPs não pode encher a memória
                self.usos.clear()
            fila.append(time.monotonic())
            self.usos[chave] = fila


pedidos_cadastro = Limite(10, 3600)
contas_por_ip = Limite(3, 86400)
contas_total = Limite(300, 86400)
entradas_ip = Limite(10, 600)
entradas_conta = Limite(10, 600)
entradas_total = Limite(120, 60)
leituras = Limite(120, 60)


def consultar(sql: str, *valores):
    try:
        with psycopg.connect(host=os.environ.get("DB_HOST", "mu-online-db"), dbname="openmu", user="site",
                             password=os.environ["SITE_DB_PW"], connect_timeout=5, autocommit=True,
                             row_factory=dict_row) as conexao:
            return conexao.execute(sql, valores).fetchall()
    except psycopg.Error as erro:
        print("banco:", type(erro).__name__, flush=True)
        raise HTTPException(503, FORA_DO_AR) from None


def com_classe(linhas: list[dict]) -> list[dict]:
    return [{**l, "classe": CLASSES.get(l["classe"], l["classe"])} if "classe" in l else l for l in linhas]


def chamar_jogo(metodo: str, caminho: str, **kw) -> httpx.Response:
    try:
        return httpx.request(metodo, JOGO + caminho, headers={"X-Api-Key": CHAVE}, timeout=15, **kw)
    except httpx.HTTPError as erro:
        print("jogo:", type(erro).__name__, flush=True)
        raise HTTPException(503, FORA_DO_AR) from None


_cache: dict = {}


def guardado(chave: str, segundos: float, gerar):
    agora = time.monotonic()
    if chave not in _cache or _cache[chave][0] < agora:
        _cache[chave] = (agora + segundos, gerar())
    return _cache[chave][1]


def ip_de(request: Request) -> str:
    # O Traefik descarta o X-Forwarded-For do visitante e põe o IP real por último.
    ip = request.headers.get("x-forwarded-for", "").split(",")[-1].strip() or request.client.host
    return ":".join(ip.split(":")[:4]) if ":" in ip else ip  # IPv6: um limite por /64


@app.middleware("http")
async def proteger(request: Request, seguir):
    if HOST_ANTIGO and request.url.hostname == HOST_ANTIGO and request.method in ("GET", "HEAD") \
            and not request.url.path.startswith("/atualizacao/"):
        return RedirectResponse(ORIGEM + request.url.path, 308)
    # Só o próprio site pode mandar formulários (CSRF).
    if request.method not in ("GET", "HEAD") and request.headers.get("origin") != ORIGEM:
        return JSONResponse({"detail": "Origem não permitida."}, 403)
    r = await seguir(request)
    r.headers.update({
        "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                                   "connect-src 'self'; font-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
        "Strict-Transport-Security": "max-age=31536000",
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "same-origin",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    })
    if request.url.path.startswith("/api/"):
        r.headers["Cache-Control"] = "no-store"
    return r


# Os erros próprios já saem em português. Estes são os que o FastAPI escreve em inglês.
@app.exception_handler(ErroHttp)
def erro_http(request: Request, erro: ErroHttp):
    padrao = {404: ("Not Found", "Página não encontrada."), 405: ("Method Not Allowed", "Método não permitido.")}
    ingles, portugues = padrao.get(erro.status_code, (None, None))
    return JSONResponse({"detail": portugues if erro.detail == ingles else erro.detail}, erro.status_code, erro.headers)


@app.exception_handler(RequestValidationError)
def erro_de_campos(request: Request, erro: RequestValidationError):
    return JSONResponse({"detail": "Confira os campos e tente de novo."}, 422)


@app.exception_handler(500)
def erro_interno(request: Request, erro: Exception):
    return JSONResponse({"detail": "Algo deu errado no site. Tente em instantes."}, 500)


class Cadastro(BaseModel):
    usuario: str = Field(max_length=50)
    senha: str = Field(max_length=100)
    apelido: str = Field("", max_length=200)  # campo-isca: gente não vê, robô preenche


class Entrada(BaseModel):
    usuario: str = Field(max_length=50)
    senha: str = Field(max_length=100)


class TrocaSenha(BaseModel):
    atual: str = Field(max_length=100)
    nova: str = Field(max_length=100)


def validar_senha(senha: str, usuario: str) -> None:
    if not re.fullmatch(r"[\x21-\x7e]{8,20}", senha):
        raise HTTPException(400, "A senha precisa ter de 8 a 20 caracteres, sem espaços nem acentos.")
    if senha.lower() == usuario:
        raise HTTPException(400, "A senha não pode ser igual ao usuário.")


@app.get("/saude")
def saude():
    return {"ok": True}


@app.get("/api/estado")
def estado():
    def gerar():
        try:
            online = chamar_jogo("GET", "/api/status").json()
            if isinstance(online, str):  # o OpenMU devolve um JSON dentro de uma string
                online = json.loads(online)
            return {"no_ar": True, "online": online["players"], "cadastro": ABERTO, **consultar("select * from site.taxas")[0]}
        except (HTTPException, ValueError, KeyError, IndexError):
            return {"no_ar": False, "online": 0, "cadastro": ABERTO}
    return guardado("estado", 15, gerar)


RANKINGS = {
    "nivel": "select nome, classe, nivel, master, resets, guilda from site.ranking "
             "order by resets desc, nivel desc, master desc, experiencia desc, nome limit 50",
    "pk": "select nome, classe, nivel, pk, guilda from site.ranking where pk > 0 order by pk desc, nome limit 50",
    "guildas": "select nome, pontos, membros from site.guildas order by pontos desc, membros desc, nome limit 50",
}


@app.get("/api/ranking/{tipo}")
def ranking(tipo: str, request: Request):
    if tipo not in RANKINGS:
        raise HTTPException(404, "Ranking não encontrado.")
    leituras.usar(ip_de(request))
    return guardado("ranking-" + tipo, 60, lambda: com_classe(consultar(RANKINGS[tipo])))


@app.post("/api/cadastro", status_code=201)
def cadastrar(dados: Cadastro, request: Request):
    if not ABERTO:
        raise HTTPException(403, "O cadastro está fechado no momento.")
    ip = ip_de(request)
    pedidos_cadastro.usar(ip)
    usuario = dados.usuario.strip().lower()
    if dados.apelido:
        raise HTTPException(400, "Não foi possível criar a conta.")
    if not re.fullmatch(r"[a-z0-9]{4,10}", usuario):
        raise HTTPException(400, "O usuário precisa ter de 4 a 10 letras ou números, sem acentos.")
    if RESERVADOS.match(usuario):
        raise HTTPException(409, "Esse usuário não está disponível. Escolha outro.")
    validar_senha(dados.senha, usuario)
    if not contas_por_ip.livre(ip) or not contas_total.livre("todas"):
        raise HTTPException(429, "Limite de contas novas atingido por hoje. Tente amanhã.")
    r = chamar_jogo("POST", "/api/accounts", json={"loginName": usuario, "password": dados.senha})
    if r.status_code == 409:
        raise HTTPException(409, "Esse usuário não está disponível. Escolha outro.")
    if r.status_code != 201:
        print("cadastro: resposta", r.status_code, flush=True)
        raise HTTPException(502, "Não foi possível criar a conta agora. Tente em instantes.")
    contas_por_ip.usar(ip)
    contas_total.usar("todas")
    return {"usuario": usuario}


def conferir(usuario: str, senha: str, request: Request) -> str:
    entradas_ip.usar(ip_de(request))
    entradas_conta.usar(usuario)
    entradas_total.usar("todas")
    marca = None
    if "\0" not in usuario + senha:
        marca = consultar("select site.conferir(%s, %s) m", usuario, senha)[0]["m"]
    if not marca:
        raise HTTPException(401, "Usuário ou senha incorretos.")
    return marca


def abrir_sessao(resposta, usuario: str, marca: str) -> None:
    resposta.set_cookie(COOKIE, sessoes.dumps([usuario, marca]), max_age=VALIDADE, httponly=True,
                        secure=SEGURO, samesite="strict", path="/")


def usuario_atual(request: Request) -> str:
    try:
        usuario, marca = sessoes.loads(request.cookies.get(COOKIE, ""), max_age=VALIDADE)
    except (BadSignature, ValueError):
        raise HTTPException(401, "Entre na sua conta.") from None
    if consultar("select site.marca(%s) m", usuario)[0]["m"] != marca:
        raise HTTPException(401, "Entre de novo na sua conta.")
    return usuario


@app.post("/api/entrar")
def entrar(dados: Entrada, request: Request):
    usuario = dados.usuario.strip().lower()
    marca = conferir(usuario, dados.senha, request)
    r = JSONResponse({"usuario": usuario})
    abrir_sessao(r, usuario, marca)
    return r


@app.post("/api/sair")
def sair():
    r = JSONResponse({"ok": True})
    r.delete_cookie(COOKIE, path="/", secure=SEGURO, httponly=True, samesite="strict")
    return r


@app.get("/api/conta")
def conta(request: Request):
    leituras.usar(ip_de(request))
    usuario = usuario_atual(request)
    return {"usuario": usuario, "personagens": com_classe(consultar("select * from site.personagens(%s)", usuario))}


@app.post("/api/senha")
def trocar_senha(dados: TrocaSenha, request: Request):
    usuario = usuario_atual(request)
    validar_senha(dados.nova, usuario)
    conferir(usuario, dados.atual, request)
    r = chamar_jogo("PUT", f"/api/accounts/{usuario}/password", json={"password": dados.nova, "reason": "Troca pelo site"})
    if r.status_code == 409:
        raise HTTPException(409, "Saia do jogo antes de trocar a senha.")
    if r.status_code >= 300:
        print("senha: resposta", r.status_code, flush=True)
        raise HTTPException(502, "Não foi possível trocar a senha agora. Se estiver no jogo, saia e tente de novo.")
    resposta = JSONResponse({"ok": True})
    abrir_sessao(resposta, usuario, consultar("select site.marca(%s) m", usuario)[0]["m"])
    return resposta


@app.api_route("/", methods=["GET", "HEAD"])
def inicio():
    return FileResponse(ESTATICO / "index.html", headers={"Cache-Control": "no-cache"})


app.mount("/", StaticFiles(directory=ESTATICO), name="estatico")
