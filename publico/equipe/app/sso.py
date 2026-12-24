"""Login compartilhado (ssdvd/ssdvdlab-login): confere o cookie `sso_sessao` que o login.priv grava.

O serviço de login assina o cookie com Ed25519. O painel só precisa da chave pública, que
busca no próprio serviço pela rede do Coolify (http://ssdvdlab-login-api:8000/chave): não há segredo
para configurar no painel.

Cópia idêntica em cada painel (hub, financas, lalamove, painel-shorts,
utilidades). A original e os testes ficam em ssdvd/ssdvdlab-login, api/cliente/sso.py: mudou lá, copie.
"""

import base64
import binascii
import json
import re
import threading
import urllib.request
from collections.abc import Callable
from datetime import datetime, timedelta

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

COOKIE = "sso_sessao"
URL_CHAVE = "http://ssdvdlab-login-api:8000/chave"
URL_LOGIN = "https://login.priv.ssdvdlab.tech"

_BASE64URL = re.compile(r"^[A-Za-z0-9_-]+$")


def _decodificar(parte: str) -> bytes:
    return base64.urlsafe_b64decode(parte + "=" * (-len(parte) % 4))


def buscar_chave_http(url: str = URL_CHAVE) -> Ed25519PublicKey:
    with urllib.request.urlopen(url, timeout=3) as resposta:  # noqa: S310 (URL fixa da rede interna)
        dados = json.load(resposta)
    return Ed25519PublicKey.from_public_bytes(base64.b64decode(dados["chave"]))


class VerificadorSSO:
    """Guarda a chave pública em memória e a busca de novo:
    - quando uma assinatura não confere (o login pode ter girado a chave), e
    - a cada `validade`, para o "encerrar em todos os aparelhos" chegar aos painéis em até 5 min.
    Nunca mais de uma busca por `intervalo`. Se o login estiver fora do ar, segue com a que tem."""

    def __init__(
        self,
        relogio: Callable[[], datetime],
        buscar: Callable[[], Ed25519PublicKey] = buscar_chave_http,
        intervalo: timedelta = timedelta(seconds=30),
        validade: timedelta = timedelta(minutes=5),
    ):
        self._relogio = relogio
        self._buscar = buscar
        self._intervalo = intervalo
        self._validade = validade
        self._buscada_em: datetime | None = None
        self._chave: Ed25519PublicKey | None = None
        self._ultima_busca: datetime | None = None
        self._trava = threading.Lock()

    def _chave_atual(self, renovar: bool) -> Ed25519PublicKey | None:
        with self._trava:
            agora = self._relogio()
            pode_buscar = self._ultima_busca is None or agora - self._ultima_busca >= self._intervalo
            velha = self._buscada_em is not None and agora - self._buscada_em >= self._validade
            if (self._chave is None or renovar or velha) and pode_buscar:
                self._ultima_busca = agora
                try:
                    self._chave = self._buscar()
                    self._buscada_em = agora
                except Exception:  # login fora do ar: segue com a chave que já tinha (ou nenhuma)
                    pass
            return self._chave

    @staticmethod
    def _assinatura_confere(chave: Ed25519PublicKey, parte: str, assinatura: bytes) -> bool:
        try:
            chave.verify(assinatura, parte.encode())
            return True
        except InvalidSignature:
            return False

    def usuario(self, valor: str | None) -> str | None:
        """Quem está logado, se o cookie é válido e não venceu; senão None."""
        if not valor or len(valor) > 1000:
            return None
        parte, _, assinatura_b64 = valor.partition(".")
        if not _BASE64URL.match(parte) or not _BASE64URL.match(assinatura_b64):
            return None
        try:
            assinatura = _decodificar(assinatura_b64)
            payload = json.loads(_decodificar(parte))
        except (binascii.Error, ValueError):
            return None
        chave = self._chave_atual(renovar=False)
        if chave is None:
            return None
        if not self._assinatura_confere(chave, parte, assinatura):
            nova = self._chave_atual(renovar=True)
            if nova is None or nova is chave or not self._assinatura_confere(nova, parte, assinatura):
                return None
        if not isinstance(payload, dict):
            return None
        sub, expira = payload.get("sub"), payload.get("exp")
        if not isinstance(sub, str) or not isinstance(expira, int):
            return None
        if expira <= self._relogio().timestamp():
            return None
        return sub
