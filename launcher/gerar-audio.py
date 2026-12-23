"""Lista os sons e as músicas que o launcher busca no cliente oficial da Webzen, sem copiar nada para o nosso site.

Uso: python launcher/gerar-audio.py <pasta de um cliente> <pasta com os áudios já baixados>

Lê só o índice do zip da Webzen e grava atualizacao/audio.json: onde está cada arquivo que o jogo pede e o sha256 dele.
O sha256 sai da cópia local (Data/Sound e Data/Music), que precisa bater com o CRC do zip. A cópia fica fora do git.
"""
import hashlib
import io
import json
import re
import sys
import urllib.request
import zipfile
import zlib
from pathlib import Path

URL = "https://full-wkr.mu.webzen.co.kr/muweb/full/MU_Red_1_20_61_Full.zip"
AQUI = Path(__file__).parent
SAIDA = AQUI.parent / "publico/site/app/estatico/atualizacao/audio.json"
LISTAS = ("Data/Audio/SoundFiles.json", "Data/Monsters/Sounds.json", "Data/Maps/ObjectSounds.json")


class Remoto(io.RawIOBase):
    """Arquivo da internet lido por trechos."""

    def __init__(self, url: str):
        self.url, self.pos = url, 0
        with self.pedir(0, 0) as r:
            self.tamanho = int(r.headers["Content-Range"].split("/")[1])

    def pedir(self, inicio: int, fim: int):
        r = urllib.request.urlopen(urllib.request.Request(self.url, headers={"Range": f"bytes={inicio}-{fim}"}), timeout=30)
        assert r.status == 206, "o servidor não aceita trechos"
        return r

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, n: int, de: int = 0) -> int:
        self.pos = n + (0, self.pos, self.tamanho)[de]
        return self.pos

    def readinto(self, destino) -> int:
        fim = min(self.tamanho, self.pos + len(destino))
        if fim <= self.pos:
            return 0
        with self.pedir(self.pos, fim - 1) as r:
            dados = r.read()
        destino[:len(dados)] = dados
        self.pos += len(dados)
        return len(dados)


def pedidos(cliente: Path) -> dict[str, str]:
    """Os áudios que o jogo procura, pelo nome em minúsculas: sons nas listas do cliente e músicas no programa."""
    nomes = []
    for lista in LISTAS:
        for n in re.findall(r'"([^"]+\.wav)"', (cliente / lista).read_text(encoding="utf-8-sig"), re.I):
            n = n.replace("\\", "/")
            nomes.append(n if n.lower().startswith("data/") else "Data/Sound/" + n)
    exe = (cliente / "Main.exe").read_bytes()
    musicas = re.findall(rb"data[\\/]music[\\/]([\w\- ().]+\.(?:mp3|ogg))", exe, re.I)
    nomes += ["Data/Music/" + m.decode("ascii") for m in musicas]
    return {n.lower(): n for n in reversed(nomes)}


def main() -> None:
    cliente, copias = Path(sys.argv[1]), Path(sys.argv[2])
    remoto = Remoto(URL)
    entradas = sorted(zipfile.ZipFile(io.BufferedReader(remoto, 1 << 18)).infolist(), key=lambda e: e.header_offset)
    # Cada trecho vai do cabeçalho do arquivo até o do próximo.
    seguinte = {a.filename: b.header_offset for a, b in zip(entradas, entradas[1:])}
    quero, arquivos = pedidos(cliente), []
    for e in entradas:
        nome = quero.pop(e.filename.lower(), None)
        if not nome:
            continue
        dados = (copias / nome).read_bytes()
        assert zlib.crc32(dados) == e.CRC and len(dados) == e.file_size, f"a cópia local difere da Webzen: {nome}"
        assert e.compress_type == zipfile.ZIP_DEFLATED, nome
        arquivos.append([nome, e.header_offset, seguinte[e.filename], e.compress_size, e.file_size, hashlib.sha256(dados).hexdigest()])
    lista = {"url": URL, "tamanho": remoto.tamanho, "campos": ["nome", "inicio", "fim", "compactado", "tamanho", "sha256"], "arquivos": arquivos}
    # Uma linha só, sem quebra no fim: o sha256 não muda com a conversão de fim de linha do git.
    SAIDA.write_text(json.dumps(lista, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
    print(f"{len(arquivos)} arquivos, {sum(a[3] for a in arquivos) / 1e6:.0f} MB para baixar, {sum(a[4] for a in arquivos) / 1e6:.0f} MB no disco")
    print("fora do cliente da Webzen:", ", ".join(sorted(quero.values())) or "nenhum")


main()
