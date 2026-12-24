"""Para os testes dos painéis: um par de chaves de mentira e cookies assinados com ele.

Cópia idêntica em tests/ de cada painel. A original fica em ssdvd/ssdvdlab-login, api/cliente/sso_teste.py.
"""

import base64
import json

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def _b64(dados: bytes) -> str:
    return base64.urlsafe_b64encode(dados).rstrip(b"=").decode()


class LoginFalso:
    """Faz o papel do login.priv: `publica` vai no VerificadorSSO; `cookie()` dá um sso_sessao válido."""

    def __init__(self):
        self._privada = Ed25519PrivateKey.generate()
        self.buscas = 0
        self.fora_do_ar = False

    def publica(self):
        self.buscas += 1
        if self.fora_do_ar:
            raise OSError("login fora do ar")
        return self._privada.public_key()

    def girar(self):
        self._privada = Ed25519PrivateKey.generate()

    def cookie(self, expira: int, usuario: str = "david") -> str:
        parte = _b64(json.dumps({"sub": usuario, "iat": expira - 43200, "exp": expira}).encode())
        return f"{parte}.{_b64(self._privada.sign(parte.encode()))}"
