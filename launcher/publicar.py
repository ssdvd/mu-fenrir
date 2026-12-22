"""Gera e assina uma versão do cliente. Uso: python launcher/publicar.py <versao, ex. 1.0.1> [notas]

Cada versão ganha um serial novo: depois do deploy, só entra no servidor quem atualizou.
A chave privada fica fora do repo (%USERPROFILE%\\.munin\\assinatura.pem). Sem ela não há como publicar
atualização que os launchers já instalados aceitem: guarde uma cópia.
"""
import base64
import datetime
import hashlib
import json
import os
import re
import secrets
import string
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).parent
PUBLICO = Path(os.environ.get("MUNIN_PUBLICO", AQUI.parent / "publico/site/app/estatico")) / "atualizacao"
CHAVE = Path.home() / ".munin/assinatura.pem"
FONTES = json.loads((AQUI / "fontes.json").read_text(encoding="utf-8"))
SERIAL_ORIGINAL = b"k1Pk2jcET48mxL3b"


def sha(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


def arquivo(caminho: Path) -> dict:
    dados = caminho.read_bytes()
    return {"sha256": sha(dados), "tamanho": len(dados)}


def main() -> None:
    versao, notas = sys.argv[1], " ".join(sys.argv[2:])
    assert re.fullmatch(r"\d+\.\d+\.\d+", versao), "versão no formato 1.2.3"
    destino = PUBLICO / "versao.json"
    if destino.exists():
        atual = json.loads(base64.b64decode(json.loads(destino.read_text())["dados"]))["versao"]
        assert [*map(int, versao.split("."))] > [*map(int, atual.split("."))], f"a versão publicada já é a {atual}"

    original = Path(FONTES["exe_original"]).expanduser()
    exe = (AQUI.parent / original).read_bytes()
    assert sha(exe) == FONTES["exe_sha256"], "Main.exe não é o original do pacote do cliente"
    assert exe.count(SERIAL_ORIGINAL) == 1
    posicao = exe.index(SERIAL_ORIGINAL)
    serial = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(16))
    novo = exe[:posicao] + serial.encode() + exe[posicao + 16:]

    dados = json.dumps({
        "versao": versao,
        "data": datetime.date.today().isoformat(),
        "notas": notas,
        "serial": serial,
        "servidor": FONTES["servidor"],
        "pacotes": FONTES["pacotes"],
        "exe": {"arquivo": "Main.exe", "posicao": posicao, "sha256_original": sha(exe), "sha256": sha(novo)},
        "arquivos": [{"destino": d, "origem": o, **arquivo(PUBLICO.parent / o)} for d, o in FONTES["arquivos"].items()],
        "ajustes": FONTES["ajustes"],
        "launcher": {"origem": "atualizacao/Munin.exe", "versao": FONTES["launcher_versao"], **arquivo(PUBLICO / "Munin.exe")},
    }, ensure_ascii=False, separators=(",", ":")).encode()
    assinatura = subprocess.run(["openssl", "dgst", "-sha256", "-sign", str(CHAVE)], input=dados, capture_output=True, check=True).stdout
    destino.write_text(json.dumps({"dados": base64.b64encode(dados).decode(), "assinatura": base64.b64encode(assinatura).decode()}, indent=1) + "\n",
                       encoding="utf-8", newline="\n")
    print(f"versão {versao} assinada em {destino}. Commit e push na main publicam.")


main()
