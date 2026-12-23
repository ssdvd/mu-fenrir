"""Gera e assina uma versão do cliente. Uso: python launcher/publicar.py <versao, ex. 1.0.1>

O que mudou sai de publico/site/app/estatico/novidades.json: a primeira entrada, ainda sem "versao" e "data", vira a desta versão.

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
import tarfile
from pathlib import Path

AQUI = Path(__file__).parent
PUBLICO = Path(os.environ.get("FENRIR_PUBLICO", AQUI.parent / "publico/site/app/estatico")) / "atualizacao"
CHAVE = Path.home() / ".munin/assinatura.pem"
FONTES = json.loads((AQUI / "fontes.json").read_text(encoding="utf-8"))
NOVIDADES = PUBLICO.parent / "novidades.json"
GRUPOS = ("novo", "melhorou", "corrigido")
SERIAL_ORIGINAL = b"k1Pk2jcET48mxL3b"


def sha(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


def arquivo(caminho: Path) -> dict:
    dados = caminho.read_bytes()
    return {"sha256": sha(dados), "tamanho": len(dados)}


def lancar_novidades(versao: str, data: str) -> list[dict]:
    """Põe versão e data na entrada pendente. Sem ela não há publicação: toda atualização conta ao jogador o que mudou."""
    primeira, *resto = json.loads(NOVIDADES.read_text(encoding="utf-8"))
    if "data" in primeira or not primeira.get("resumo") or not any(primeira.get(g) for g in GRUPOS):
        sys.exit(f"Falta contar o que mudou: ponha no começo de {NOVIDADES} uma entrada sem versao e sem data, com resumo e pelo menos uma lista ({', '.join(GRUPOS)}).")
    return [{"versao": versao, "data": data, **primeira}, *resto]


def main() -> None:
    versao, hoje = sys.argv[1], datetime.date.today().isoformat()
    assert re.fullmatch(r"\d+\.\d+\.\d+", versao), "versão no formato 1.2.3"
    destino = PUBLICO / "versao.json"
    if destino.exists():
        atual = json.loads(base64.b64decode(json.loads(destino.read_text())["dados"]))["versao"]
        assert [*map(int, versao.split("."))] > [*map(int, atual.split("."))], f"a versão publicada já é a {atual}"

    novidades = lancar_novidades(versao, hoje)

    # O nosso pacote muda a cada geração: tamanho e sha256 saem do arquivo. O programa já sai dele com os textos novos.
    pacotes = [p if "sha256" in p else {**p, **arquivo(PUBLICO.parent / p["url"])} for p in FONTES["pacotes"]]
    with tarfile.open(PUBLICO / "fenrir.tar.gz") as t:
        receita = next(r for r in json.load(t.extractfile("fenrir/receitas.json")) if r["destino"] == "Main.exe")

    original = Path(FONTES["exe_original"]).expanduser()
    exe = (AQUI.parent / original).read_bytes()
    assert sha(exe) == FONTES["exe_sha256"], "Main.exe não é o original do pacote do cliente"
    exe = b"".join(base64.b64decode(p) if isinstance(p, str) else exe[p[0]:p[0] + p[1]] for p in receita["passos"])
    assert sha(exe) == receita["sha256"]
    assert exe.count(SERIAL_ORIGINAL) == 1
    posicao = exe.index(SERIAL_ORIGINAL)
    serial = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(16))
    novo = exe[:posicao] + serial.encode() + exe[posicao + 16:]

    dados = json.dumps({
        "versao": versao,
        "data": hoje,
        "notas": novidades[0]["resumo"],
        "serial": serial,
        "servidor": FONTES["servidor"],
        "pacotes": pacotes,
        "exe": {"arquivo": "Main.exe", "posicao": posicao, "sha256_original": sha(exe), "sha256": sha(novo)},
        "arquivos": [{"destino": d, "origem": o, **arquivo(PUBLICO.parent / o)} for d, o in FONTES["arquivos"].items()],
        "audio": {"origem": "atualizacao/audio.json", **arquivo(PUBLICO / "audio.json")},
        "ajustes": FONTES["ajustes"],
        "launcher": {"origem": "atualizacao/MU-Fenrir.exe", "versao": FONTES["launcher_versao"], **arquivo(PUBLICO / "MU-Fenrir.exe")},
    }, ensure_ascii=False, separators=(",", ":")).encode()
    assinatura = subprocess.run(["openssl", "dgst", "-sha256", "-sign", str(CHAVE)], input=dados, capture_output=True, check=True).stdout
    destino.write_text(json.dumps({"dados": base64.b64encode(dados).decode(), "assinatura": base64.b64encode(assinatura).decode()}, indent=1) + "\n",
                       encoding="utf-8", newline="\n")
    NOVIDADES.write_text(json.dumps(novidades, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"versão {versao} assinada em {destino}. Commit e push na main publicam.")


main()
