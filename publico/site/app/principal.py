"""Site público do servidor: cadastro, rankings, conta do jogador e mercado de itens."""
import binascii
import hashlib
import hmac
import json
import os
import re
import threading
import time
import unicodedata
from collections import deque
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import quote
from uuid import UUID, uuid4

import httpx
import psycopg
import segno
from fastapi import BackgroundTasks, Body, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from itsdangerous import BadSignature, URLSafeTimedSerializer
from psycopg.rows import dict_row
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as ErroHttp

from app import correio

ORIGEM = os.environ["SITE_ORIGEM"].rstrip("/")
# Endereços que o site já teve, separados por espaço. As páginas mudam para o novo. O que o launcher busca segue respondendo ali, porque os
# já instalados só conhecem o endereço antigo e o .NET Framework não segue o 308.
HOST_ANTIGO = os.environ.get("SITE_HOST_ANTIGO", "").split()
DO_LAUNCHER = {"/ServerList.json", "/novidades.json", "/api/estado"}
JOGO = os.environ.get("JOGO_URL", "http://mu-online:8080")
CHAVE = os.environ["SITE_CHAVE_API"]
ABERTO = os.environ.get("SITE_CADASTRO_ABERTO", "1") == "1"
# Sem a chave a página de doação avisa que ainda não abriu.
PIX_CHAVE, PIX_NOME = os.environ.get("SITE_PIX_CHAVE", "").strip(), os.environ.get("SITE_PIX_NOME", "").strip()
PIX_CIDADE = os.environ.get("SITE_PIX_CIDADE", "").strip() or "Brasil"
# Com o token e a assinatura secreta, o Pix sai pelo Mercado Pago e a doação se confirma sozinha. Sem os dois, vale a chave acima.
MP_TOKEN, MP_SEGREDO = os.environ.get("SITE_MP_TOKEN", "").strip(), os.environ.get("SITE_MP_SEGREDO", "").strip()
MP_API, AVISO_MP = "https://api.mercadopago.com", "/api/doacao/aviso"
# O VIP só é vendido aqui, por Pix. Preço em reais inteiros; 0 tira da venda.
VIP_REAIS, VIP_DIAS = int(os.environ.get("SITE_VIP_REAIS", "").strip() or 50), 30
SEGURO = ORIGEM.startswith("https://")
COOKIE = "__Host-conta" if SEGURO else "conta"
VALIDADE = 2 * 3600
MINUTOS_DO_LINK = 60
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
recuperacoes = URLSafeTimedSerializer(os.environ["SITE_SEGREDO_SESSAO"], salt="recuperar")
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
negocios = Limite(40, 60)
senhas_bau = Limite(10, 600)
gerar_pix = Limite(10, 3600)
recuperar_ip = Limite(5, 3600)
recuperar_email = Limite(3, 3600)
recuperar_total = Limite(300, 86400)  # a caixa manda até 1.000 por dia, e o suporte usa a mesma


def consultar(sql: str, *valores):
    try:
        with psycopg.connect(host=os.environ.get("DB_HOST", "mu-online-db"), dbname="openmu", user="site",
                             password=os.environ["SITE_DB_PW"], connect_timeout=5, autocommit=True,
                             row_factory=dict_row) as conexao:
            return conexao.execute(sql, valores[0] if valores and isinstance(valores[0], dict) else valores).fetchall()
    except psycopg.errors.RaiseException as erro:  # recusa do mercado.sql, já escrita para o jogador
        raise HTTPException(409, erro.diag.message_primary) from None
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
    if request.url.hostname in HOST_ANTIGO and request.method in ("GET", "HEAD") \
            and not request.url.path.startswith("/atualizacao/") and request.url.path not in DO_LAUNCHER:
        return RedirectResponse(ORIGEM + request.url.path, 308)
    # Só o próprio site pode mandar formulários (CSRF). O aviso do Mercado Pago vem de fora, não usa o cookie e traz a própria assinatura.
    if request.method not in ("GET", "HEAD") and request.headers.get("origin") != ORIGEM and request.url.path != AVISO_MP:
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
    email: str = Field("", max_length=300)  # vazio passa daqui para a recusa sair com a mensagem certa
    senha: str = Field(max_length=100)
    apelido: str = Field("", max_length=200)  # campo-isca: gente não vê, robô preenche


class Entrada(BaseModel):
    usuario: str = Field(max_length=50)
    senha: str = Field(max_length=100)


class TrocaEmail(BaseModel):
    email: str = Field("", max_length=300)
    senha: str = Field(max_length=100)


class PedidoRecuperar(BaseModel):
    email: str = Field("", max_length=300)


class ChaveRecuperar(BaseModel):
    chave: str = Field(max_length=500)


class SenhaRecuperada(ChaveRecuperar):
    nova: str = Field(max_length=100)


class TrocaSenha(BaseModel):
    atual: str = Field(max_length=100)
    nova: str = Field(max_length=100)


def validar_email(email: str) -> str:
    email = email.strip().lower()
    if len(email) > 100 or not re.fullmatch(r"[a-z0-9_%+-]+(\.[a-z0-9_%+-]+)*@([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}", email):
        raise HTTPException(400, "Digite um e-mail válido, como nome@exemplo.com.")
    return email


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


@app.get("/api/semana")
def semana(request: Request):
    """Os rankings da semana, os prêmios e quem venceu a anterior (publico/backup/ranking.sql)."""
    leituras.usar(ip_de(request))
    return guardado("semana", 60, lambda: {
        "premios": consultar("select lugar, goblin, coins, fim from site.semana_premios order by lugar"),
        "lugares": com_classe(consultar("select tipo, lugar, nome, classe, guilda, pontos from site.semana order by tipo, lugar")),
        "vencedores": consultar("select tipo, lugar, nome, pontos, goblin, coins from site.semana_vencedores order by tipo, lugar"),
    })


@app.get("/api/ranking/{tipo}")
def ranking(tipo: str, request: Request):
    if tipo not in RANKINGS:
        raise HTTPException(404, "Ranking não encontrado.")
    leituras.usar(ip_de(request))
    return guardado("ranking-" + tipo, 60, lambda: com_classe(consultar(RANKINGS[tipo])))


# Quem escreve é a equipe, pela página Notícias do painel do OpenMU (publico/jogo/mercado/Noticias.cs). O site só lê.
@app.get("/api/noticias")
def noticias(request: Request):
    leituras.usar(ip_de(request))
    return guardado("noticias", 15, lambda: consultar("select * from site.noticias()"))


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
    email = validar_email(dados.email)
    validar_senha(dados.senha, usuario)
    if not contas_por_ip.livre(ip) or not contas_total.livre("todas"):
        raise HTTPException(429, "Limite de contas novas atingido por hoje. Tente amanhã.")
    r = chamar_jogo("POST", "/api/accounts", json={"loginName": usuario, "password": dados.senha, "eMail": email})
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
    return {"usuario": usuario, "email": consultar("select site.email(%s) e", usuario)[0]["e"] or "", "personagens": com_classe(consultar("select * from site.personagens(%s)", usuario))}


@app.post("/api/email")
def trocar_email(dados: TrocaEmail, request: Request):
    usuario = usuario_atual(request)
    email = validar_email(dados.email)
    conferir(usuario, dados.senha, request)
    if not consultar("select site.trocar_email(%s, %s) ok", usuario, email)[0]["ok"]:
        raise HTTPException(401, "Entre de novo na sua conta.")
    return {"email": email}


@app.post("/api/senha")
def trocar_senha(dados: TrocaSenha, request: Request):
    usuario = usuario_atual(request)
    validar_senha(dados.nova, usuario)
    conferir(usuario, dados.atual, request)
    return gravar_senha(usuario, dados.nova, "Troca pelo site", "Saia do jogo antes de trocar a senha.")


def gravar_senha(usuario: str, nova: str, motivo: str, em_jogo: str) -> JSONResponse:
    r = chamar_jogo("PUT", f"/api/accounts/{quote(usuario, safe='')}/password", json={"password": nova, "reason": motivo})
    if r.status_code == 409:
        raise HTTPException(409, em_jogo)
    if r.status_code >= 300:
        print("senha: resposta", r.status_code, flush=True)
        raise HTTPException(502, "Não foi possível trocar a senha agora. Se estiver no jogo, saia e tente de novo.")
    resposta = JSONResponse({"ok": True})
    abrir_sessao(resposta, usuario, consultar("select site.marca(%s) m", usuario)[0]["m"])
    return resposta


# ---------- recuperação de senha ----------
# O link leva o usuário e uma marca da senha e do e-mail atuais, assinados. Trocou um dos dois, a marca muda e o link morre: não há o que
# guardar no banco.
@app.post("/api/recuperar")
def recuperar(dados: PedidoRecuperar, request: Request, depois: BackgroundTasks):
    """Responde igual e no mesmo tempo com ou sem conta, para ninguém descobrir quem joga aqui."""
    if not correio.ligado():
        raise HTTPException(503, f"A recuperação por e-mail ainda não abriu. Escreva para {correio.CAIXA}.")
    email = validar_email(dados.email)
    recuperar_ip.usar(ip_de(request))
    recuperar_email.usar(email)
    if not recuperar_total.livre("todas"):
        print("recuperação: limite do dia atingido", flush=True)
        raise HTTPException(503, f"Não dá para enviar mais e-mails hoje. Escreva para {correio.CAIXA}.")
    contas = consultar("select usuario, marca from site.recuperar(%s)", email)
    if contas:
        recuperar_total.usar("todas")
        links = [(c["usuario"], f"{ORIGEM}/#nova-senha={recuperacoes.dumps([c['usuario'], c['marca']])}") for c in contas]
        depois.add_task(correio.enviar, correio.recuperacao(email, links, ORIGEM, MINUTOS_DO_LINK))
    return {"ok": True}


def conta_do_link(chave: str) -> str:
    try:
        usuario, marca = recuperacoes.loads(chave, max_age=MINUTOS_DO_LINK * 60)
    except (BadSignature, ValueError):
        usuario = marca = None
    if not marca or consultar("select site.marca_do_link(%s) m", usuario)[0]["m"] != marca:
        raise HTTPException(410, "Este link venceu ou já foi usado. Peça outro.")
    return usuario


@app.post("/api/recuperar/conta")
def recuperar_conta(dados: ChaveRecuperar, request: Request):
    leituras.usar(ip_de(request))
    return {"usuario": conta_do_link(dados.chave)}


@app.post("/api/recuperar/senha")
def recuperar_senha(dados: SenhaRecuperada, request: Request):
    leituras.usar(ip_de(request))
    usuario = conta_do_link(dados.chave)
    validar_senha(dados.nova, usuario)
    return gravar_senha(usuario, dados.nova, "Recuperação por e-mail",
                        "Esta conta está no jogo agora. Saia dele e tente de novo, com este mesmo link. Se ficou no /offlevel, espere terminar ou escreva para o suporte.")


# ---------- mercado: as regras ficam em publico/backup/mercado.sql ----------
MERCADO_CONTA = """select row_to_json(c) carteira,
  (select coalesce(json_agg(i), '[]') from site.mercado_itens(%(u)s) i) itens,
  (select coalesce(json_agg(v), '[]') from site.mercado_vendas(%(u)s) v) vendas,
  (select coalesce(json_agg(e), '[]') from site.mercado_extrato(%(u)s) e) extrato
  from site.mercado_carteira(%(u)s) c"""


class Preco(BaseModel):
    bencao: int = Field(0, ge=0, le=10_000)
    alma: int = Field(0, ge=0, le=10_000)
    coins: int = Field(0, ge=0, le=1_000_000)


class Venda(Preco):
    item: UUID
    pin: str = Field("", max_length=10)


class Compra(Preco):
    anuncio: int = Field(ge=1, le=2**62)


class Anuncio(BaseModel):
    anuncio: int = Field(ge=1, le=2**62)


class Guardar(BaseModel):
    itens: list[UUID] = Field(min_length=1, max_length=240)
    pin: str = Field("", max_length=10)


class SacarItem(BaseModel):
    item: UUID


class SacarJoias(BaseModel):
    bencao: int = Field(0, ge=0, le=10_000)
    alma: int = Field(0, ge=0, le=10_000)


def negociante(request: Request) -> str:
    usuario = usuario_atual(request)
    negocios.usar(usuario)
    return usuario


def mover(operacao: str, usuario: str, dados: BaseModel) -> dict:
    """O que mexe no baú passa pelo servidor do jogo, que impede a conta de entrar enquanto isso."""
    corpo = dados.model_dump(mode="json")
    if corpo.get("pin") and not senhas_bau.livre(usuario):
        raise HTTPException(429, "Muitas senhas de baú erradas. Espere 10 minutos.")
    r = chamar_jogo("POST", f"/api/mercado/{usuario}/{operacao}", json=corpo)
    if r.status_code == 409:
        erro = r.json()["erro"]
        if corpo.get("pin") and "senha do baú" in erro:
            senhas_bau.usar(usuario)
        raise HTTPException(409, erro)
    if r.status_code != 200:
        print("mercado: resposta", r.status_code, flush=True)
        raise HTTPException(502, "Não deu para confirmar com o servidor do jogo. Atualize a página antes de tentar de novo.")
    _cache.pop("mercado", None)
    return r.json()


@app.get("/api/mercado")
def mercado(request: Request):
    leituras.usar(ip_de(request))
    return guardado("mercado", 5, lambda: {"itens": consultar("select * from site.mercado_vitrine()"),
                                           **consultar("select * from site.mercado_resumo()")[0]})


@app.get("/api/mercado/conta")
def mercado_conta(request: Request):
    leituras.usar(ip_de(request))
    return consultar(MERCADO_CONTA, {"u": usuario_atual(request)})[0]


@app.post("/api/mercado/vender")
def mercado_vender(dados: Venda, request: Request):
    return mover("vender", negociante(request), dados)


@app.post("/api/mercado/guardar")
def mercado_guardar(dados: Guardar, request: Request):
    return mover("guardar", negociante(request), dados)


@app.post("/api/mercado/sacar-item")
def mercado_sacar_item(dados: SacarItem, request: Request):
    return mover("sacar_item", negociante(request), dados)


@app.post("/api/mercado/sacar-joias")
def mercado_sacar_joias(dados: SacarJoias, request: Request):
    return mover("sacar_joias", negociante(request), dados)


# Daqui para baixo nada sai nem entra no baú: vale com o jogador online.
@app.post("/api/mercado/anunciar")
def mercado_anunciar(dados: Venda, request: Request):
    r = consultar("select site.mercado_anunciar(%s, %s, %s, %s, %s) anuncio", negociante(request), dados.item, dados.bencao, dados.alma, dados.coins)
    _cache.pop("mercado", None)
    return r[0]


@app.post("/api/mercado/cancelar")
def mercado_cancelar(dados: Anuncio, request: Request):
    consultar("select site.mercado_cancelar(%s, %s)", negociante(request), dados.anuncio)
    _cache.pop("mercado", None)
    return {"ok": True}


@app.post("/api/mercado/comprar")
def mercado_comprar(dados: Compra, request: Request):
    consultar("select site.mercado_comprar(%s, %s, %s, %s, %s)", negociante(request), dados.anuncio, dados.bencao, dados.alma, dados.coins)
    _cache.pop("mercado", None)
    return {"ok": True}


# ---------- doação e VIP ----------
# Com o Mercado Pago ligado, ele gera o Pix e as Fenrir Coins, ou os dias de VIP, entram quando a consulta ao pedido diz que foi pago. Sem ele, o site só monta
# o Pix com a chave, e quem confere o recebimento é a equipe, que confirma no jogo com /doacao (publico/backup/loja.sql).
def pix(centavos: int, numero: int) -> str:
    """Pix copia e cola (BR Code estático do Banco Central) com valor. O número volta no extrato de quem recebe, como FENRIR<número>."""
    def simples(texto: str, maximo: int) -> str:
        limpo = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
        return re.sub(r"[^A-Za-z0-9 .-]", "", limpo).strip()[:maximo] or "MU Fenrir"

    def campo(codigo: str, valor: str) -> str:
        return f"{codigo}{len(valor):02}{valor}"

    texto = (campo("00", "01") + campo("26", campo("00", "br.gov.bcb.pix") + campo("01", PIX_CHAVE)) + campo("52", "0000") + campo("53", "986")
             + campo("54", f"{centavos // 100}.{centavos % 100:02}") + campo("58", "BR") + campo("59", simples(PIX_NOME, 25)) + campo("60", simples(PIX_CIDADE, 15))
             + campo("62", campo("05", f"FENRIR{numero}")) + "6304")
    return f"{texto}{binascii.crc_hqx(texto.encode(), 0xFFFF):04X}"


def mp_ligado() -> bool:
    return bool(MP_TOKEN and MP_SEGREDO)


def mercado_pago(metodo: str, caminho: str, **kw) -> dict | None:
    """Resposta da API, ou None se o recurso não existe. No registro não entra a resposta, que pode repetir o e-mail do doador."""
    try:
        r = httpx.request(metodo, MP_API + caminho, timeout=15, **kw,
                          headers={"Authorization": f"Bearer {MP_TOKEN}", **({"X-Idempotency-Key": str(uuid4())} if metodo == "POST" else {})})
        if r.status_code == 404:
            return None
        corpo = r.json()
        if r.status_code < 300 and isinstance(corpo, dict):
            return corpo
        erros = corpo.get("errors") if isinstance(corpo, dict) else None
        codigos = [e.get("code") for e in erros if isinstance(e, dict)] if isinstance(erros, list) else []
        print("mercado pago:", metodo, r.status_code, codigos, flush=True)
    except (httpx.HTTPError, ValueError) as erro:
        print("mercado pago:", metodo, type(erro).__name__, flush=True)
    raise HTTPException(503, "O Mercado Pago não respondeu. Tente de novo em instantes.")


def primeiro_pagamento(pedido: dict) -> dict:
    return next(iter((pedido.get("transactions") or {}).get("payments") or []), {})


def conta_de_teste() -> bool:
    """As contas de teste do Mercado Livre e do Mercado Pago trazem a marca test_user. Sem resposta, valem só os sinais do pedido."""
    try:
        return "test_user" in ((mercado_pago("GET", "/users/me") or {}).get("tags") or [])
    except HTTPException:
        return False


def de_teste(pedido: dict) -> bool:
    """O token de teste também começa com APP_USR e a consulta ao pedido não traz live_mode. O que denuncia o teste é o endereço do Pix, no
    sandbox, o nome de quem recebe e a marca da conta. Basta um deles para não valer."""
    meio = primeiro_pagamento(pedido).get("payment_method") or {}
    return ("/sandbox/" in str(meio.get("ticket_url")) or quem_recebe(str(meio.get("qr_code") or "")).upper().startswith("TESTUSER")
            or guardado("mp-conta", 3600, conta_de_teste))


def criar_pedido(numero: int, reais: int, email: str, oque: str) -> tuple[str, str]:
    """Cria o pedido e devolve (id, Pix copia e cola). Vence em 1 hora."""
    valor = f"{reais}.00"
    pedido = mercado_pago("POST", "/v1/orders", json={
        "type": "online", "processing_mode": "automatic", "total_amount": valor, "external_reference": f"mufenrir-{numero}",
        "description": f"MU Fenrir, {oque} nº {numero}", "payer": {"email": email},
        "transactions": {"payments": [{"amount": valor, "payment_method": {"id": "pix", "type": "bank_transfer"}, "expiration_time": "PT1H"}]}}) or {}
    for _ in range(4):  # às vezes o Pix fica pronto um pouco depois do pedido
        codigo = (primeiro_pagamento(pedido).get("payment_method") or {}).get("qr_code")
        if pedido.get("id") and codigo:
            if de_teste(pedido):
                print("mercado pago: SITE_MP_TOKEN é de teste. Troque pelo Access Token de produção.", flush=True)
                raise HTTPException(503, "O pagamento por Pix ainda não está aberto. Volte em breve.")
            return pedido["id"], codigo
        if not pedido.get("id") or pedido.get("status") not in ("created", "processing", "action_required"):
            break
        time.sleep(1)
        pedido = mercado_pago("GET", f"/v1/orders/{pedido['id']}") or {}
    print("mercado pago: pedido sem Pix", pedido.get("status"), pedido.get("status_detail"), flush=True)
    raise HTTPException(503, "O Mercado Pago não gerou o Pix. Tente de novo em instantes.")


def quem_recebe(codigo: str) -> str:
    """O nome de quem recebe, lido do próprio Pix (campo 59 do BR Code)."""
    while len(codigo) > 4 and codigo[2:4].isdigit():
        fim = 4 + int(codigo[2:4])
        if codigo[:2] == "59":
            return codigo[4:fim]
        codigo = codigo[fim:]
    return ""


def conferir_pedido(codigo: str) -> None:
    """Pergunta ao Mercado Pago como está o pedido e aplica no banco. Só a resposta dele conta, nunca o que o aviso diz."""
    pedido = mercado_pago("GET", f"/v1/orders/{codigo}")
    referencia = re.fullmatch(r"mufenrir-(\d{1,18})", str((pedido or {}).get("external_reference")))
    if not referencia or pedido.get("id") != codigo:
        return  # não é um pagamento daqui
    situacao, detalhe = pedido.get("status"), pedido.get("status_detail")
    if (situacao, detalhe) == ("processed", "accredited"):
        evento = "pago"
    elif situacao == "refunded" or situacao == "charged_back" and detalhe in ("in_process", "settled"):
        evento = "estornado"
    elif situacao in ("canceled", "failed"):
        evento = "vencido"
    else:
        if detalhe in ("partially_refunded", "reimbursed"):
            print("mercado pago: a equipe precisa olhar o pagamento", referencia[1], situacao, detalhe, flush=True)
        return
    pago = None
    if evento == "pago":
        if de_teste(pedido):
            print("mercado pago: pagamento de teste, nada entra para o de número", referencia[1], flush=True)
            return
        try:
            pago = int(Decimal(str(pedido.get("total_paid_amount") or primeiro_pagamento(pedido).get("paid_amount"))) * 100)
        except (InvalidOperation, ValueError, OverflowError):
            pago = 0
        pago = max(0, min(pago, 2**31 - 1))
    mudou = consultar("select site.doacao_mercado_pago(%s, %s, %s, %s) situacao", int(referencia[1]), codigo, evento, pago)[0]["situacao"]
    if mudou:
        print("pagamento", referencia[1], mudou, flush=True)


def reconferir(codigo: str, segundos: float) -> None:
    """Para o aviso que não chegou: confere por conta própria, sem repetir a pergunta antes do prazo nem derrubar a página."""
    def tentar() -> None:
        try:
            conferir_pedido(codigo)
        except HTTPException:
            pass
    guardado("mp-" + codigo, segundos, tentar)


class Doacao(BaseModel):
    reais: int = Field(ge=1, le=10_000)
    email: str = Field("", max_length=300)


class CompraDeVip(BaseModel):
    reais: int = Field(ge=1, le=10_000)  # o preço que a página mostrou
    email: str = Field("", max_length=300)


class DoacaoPaga(BaseModel):
    numero: int = Field(ge=1, le=2**62)


@app.get("/api/doacao")
def doacao(request: Request):
    leituras.usar(ip_de(request))
    return {"aberta": mp_ligado() or bool(PIX_CHAVE), "automatica": mp_ligado(), "faixas": guardado("doacao", 60, lambda: consultar("select * from site.doacao_faixas()"))}


@app.get("/api/doacao/minhas")
def doacao_minhas(request: Request):
    leituras.usar(ip_de(request))
    usuario = usuario_atual(request)
    if mp_ligado():
        for pendente in consultar("select * from site.doacao_pendentes(%s)", usuario):
            reconferir(pendente["pedido"], 60)
    return consultar("select * from site.doacao_minhas(%s)", usuario)


@app.post("/api/doacao", status_code=201)
def doacao_abrir(dados: Doacao, request: Request):
    if not (mp_ligado() or PIX_CHAVE):
        raise HTTPException(403, "A doação ainda não está aberta.")
    usuario, email = pagador(dados.email, request)
    r = consultar("select * from site.doacao_abrir(%s, %s)", usuario, dados.reais)[0]
    return {**cobrar(r["numero"], dados.reais, email, "doação"), "coins": r["ganho"]}


@app.get("/api/vip")
def vip(request: Request):
    leituras.usar(ip_de(request))
    return {"aberta": VIP_REAIS > 0 and (mp_ligado() or bool(PIX_CHAVE)), "automatica": mp_ligado(), "reais": VIP_REAIS, "dias": VIP_DIAS}


@app.get("/api/vip/meu")
def vip_meu(request: Request):
    leituras.usar(ip_de(request))
    return consultar("select * from site.vip_ate(%s)", usuario_atual(request))[0]


@app.post("/api/vip", status_code=201)
def vip_comprar(dados: CompraDeVip, request: Request):
    if VIP_REAIS < 1 or not (mp_ligado() or PIX_CHAVE):
        raise HTTPException(403, "O VIP não está à venda agora.")
    usuario, email = pagador(dados.email, request)
    if dados.reais != VIP_REAIS:
        raise HTTPException(409, "O preço do VIP mudou. Atualize a página.")
    numero = consultar("select site.vip_abrir(%s, %s, %s) numero", usuario, VIP_REAIS, VIP_DIAS)[0]["numero"]
    return {**cobrar(numero, VIP_REAIS, email, f"VIP de {VIP_DIAS} dias,"), "dias": VIP_DIAS}


def pagador(email: str, request: Request) -> tuple[str, str]:
    usuario = negociante(request)
    if mp_ligado():
        email = validar_email(email)
        gerar_pix.usar(usuario)
    return usuario, email


def cobrar(numero: int, reais: int, email: str, oque: str) -> dict:
    """O Pix de um pagamento já aberto no banco, do jeito que a página mostra."""
    nome = PIX_NOME
    if mp_ligado():
        pedido, codigo = criar_pedido(numero, reais, email, oque)
        consultar("select site.doacao_pedido(%s, %s, %s)", numero, reais, pedido)
        nome = quem_recebe(codigo)
        # Conta sem nome de negócio vem com um código, como BDAHFCBEG54907, que não é o que o banco mostra a quem paga.
        if re.fullmatch(r"[A-Z]+\d+", nome):
            nome = ""
    else:
        codigo = pix(reais * 100, numero)
    return {"numero": numero, "nome": nome, "codigo": codigo, "automatica": mp_ligado(),
            "qr": segno.make(codigo, error="m").svg_data_uri(scale=5, border=3, dark="#000", light="#fff")}


@app.post("/api/doacao/paguei")
def doacao_paguei(dados: DoacaoPaga, request: Request):
    if mp_ligado():
        raise HTTPException(409, "Este pagamento se confirma sozinho assim que o Pix cai.")
    consultar("select site.doacao_paguei(%s, %s)", negociante(request), dados.numero)
    return {"ok": True}


@app.get("/api/doacao/situacao/{numero}")
def doacao_situacao(numero: int, request: Request):
    leituras.usar(ip_de(request))
    usuario = usuario_atual(request)
    if not 1 <= numero <= 2**62:
        raise HTTPException(404, "Pagamento não encontrado.")
    for vez in range(2):
        linhas = consultar("select * from site.doacao_situacao(%s, %s)", usuario, numero)
        if not linhas:
            raise HTTPException(404, "Pagamento não encontrado.")
        if vez or linhas[0]["situacao"] != "aberta" or not linhas[0]["pedido"] or not mp_ligado():
            break
        reconferir(linhas[0]["pedido"], 15)
    return {"situacao": linhas[0]["situacao"]}


@app.post(AVISO_MP)
def aviso_mercado_pago(request: Request, aviso: object = Body(None)):
    """O aviso só diz qual pedido olhar. Erro faz o Mercado Pago mandar de novo mais tarde."""
    if not mp_ligado():
        raise HTTPException(404, "Página não encontrada.")
    codigo = request.query_params.get("data.id", "")
    partes = dict(p.strip().split("=", 1) for p in request.headers.get("x-signature", "").split(",") if "=" in p)
    manifesto = "".join(f"{nome}:{valor};" for nome, valor in
                        (("id", codigo.lower()), ("request-id", request.headers.get("x-request-id", "")), ("ts", partes.get("ts", ""))) if valor)
    esperado = hmac.new(MP_SEGREDO.encode(), manifesto.encode(), hashlib.sha256).hexdigest()
    if not codigo or not partes.get("ts") or not hmac.compare_digest(esperado.encode(), partes.get("v1", "").encode()):
        raise HTTPException(401, "Assinatura inválida.")
    if isinstance(aviso, dict) and aviso.get("live_mode") is False:
        print("mercado pago: aviso de teste ignorado", flush=True)
    elif request.query_params.get("type", "order") == "order" and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", codigo):
        conferir_pedido(codigo)
    return {"ok": True}


@app.api_route("/", methods=["GET", "HEAD"])
def inicio():
    return FileResponse(ESTATICO / "index.html", headers={"Cache-Control": "no-cache"})


app.mount("/", StaticFiles(directory=ESTATICO), name="estatico")
