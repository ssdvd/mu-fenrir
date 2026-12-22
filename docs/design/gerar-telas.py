"""Fotografa telas.html e grava o logo, o ícone e a faixa das páginas internas do site.

A abertura, a capa do site e o fundo do launcher saem de adaptar-arte.py; as telas do jogo, de ampliar-telas.py.
Uso: python docs/design/gerar-telas.py   (precisa do Chrome e do Pillow)

O cliente troca as texturas dele pelas de Data/TexturePacks/<pacote>, em 2x ou 4x o tamanho original:
OZJ = 24 bytes + JPG, OZT = 4 bytes + TGA de 32 bits; os 4 primeiros bytes são "MUX" e a escala.
"""
import concurrent.futures
import io
import os
import struct
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

AQUI = Path(__file__).parent
RAIZ = AQUI.parents[1]
PACOTE = RAIZ / "launcher/pacote/Data/TexturePacks/fenrir"
CHROME = os.environ.get("CHROME", "C:/Program Files/Google/Chrome/Application/chrome.exe")


def foto(modo: str, largura: int, altura: int, escala: int) -> Image.Image:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as pasta:
        saida = Path(pasta, "foto.png")
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files", f"--user-data-dir={pasta}/perfil",
                        "--default-background-color=00000000", f"--force-device-scale-factor={escala}", "--virtual-time-budget=20000",
                        f"--window-size={largura},{altura}", f"--screenshot={saida}", f"{(AQUI / 'telas.html').as_uri()}?{modo}&{largura}x{altura}"],
                       check=True, capture_output=True, timeout=110)
        return Image.open(io.BytesIO(saida.read_bytes())).convert("RGBA")


def gravar(nome: str, imagem: Image.Image, original: tuple[int, int], escala: int) -> None:
    """Ajusta ao tamanho exato que o cliente exige e grava no formato dele."""
    imagem = imagem.resize((original[0] * escala, original[1] * escala), Image.LANCZOS)
    destino = PACOTE / nome
    destino.parent.mkdir(parents=True, exist_ok=True)
    marca = b"MUX" + bytes([escala])
    if nome.endswith(".OZJ"):
        jpg = io.BytesIO()
        imagem.convert("RGB").save(jpg, "JPEG", quality=92, subsampling=0)
        destino.write_bytes(marca + bytes(20) + jpg.getvalue())
    else:
        r, g, b, a = imagem.transpose(Image.FLIP_TOP_BOTTOM).split()
        cabeca = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, *imagem.size, 32, 8)
        destino.write_bytes(marca + cabeca + Image.merge("RGBA", (b, g, r, a)).tobytes())


def titulo_e_carga(titulo: Image.Image, carga: Image.Image) -> None:
    # O cliente estica as duas telas para qualquer janela. Desenhadas em 1,55:1, ficam entre o 4:3 e o 16:9.
    def pedaco(arte: Image.Image, x: float, y: float, l: float, a: float, base: tuple[int, int]) -> Image.Image:
        fx, fy = arte.width / base[0], arte.height / base[1]
        return arte.crop((round(x * fx), round(y * fy), round((x + l) * fx), round((y + a) * fy)))

    for i in (0, 1):
        gravar(f"Interface/New_lo_back_0{i + 1}.OZJ", pedaco(titulo, 400 * i, 0, 400, 69, (800, 600)), (400, 69), 4)
        gravar(f"Interface/lo_back_s5_0{i + 3}.OZJ", pedaco(titulo, 400 * i, 500, 400, 100, (800, 600)), (400, 100), 4)
        gravar(f"Interface/LSBg0{i + 1}.OZJ", pedaco(carga, 400 * i, 0, 400, 512, (800, 600)), (400, 512), 2)
        gravar(f"Interface/LSBg0{i + 3}.OZJ", pedaco(carga, 400 * i, 512, 400, 88, (800, 600)), (400, 88), 2)
    # O meio da abertura é um mosaico em outra escala (1280 x 1024). O cliente sorteia um de dois; os dois viram o nosso.
    for n, (x, y, l, a) in enumerate(((0, 119, 512, 512), (512, 119, 512, 512), (1024, 119, 256, 512),
                                      (0, 631, 512, 223), (512, 631, 512, 223), (1024, 631, 256, 223)), 1):
        for serie in ("lo_back_im", "lo_back_s5_im"):
            gravar(f"Interface/{serie}0{n}.OZJ", pedaco(titulo, x, y, l, a, (1280, 1024)), (l, a), 2)


def main() -> None:
    pedidos = {"cadastro": (1800, 420, 1), "logo": (512, 256, 2), "brilho": (512, 256, 1), "creditos": (290, 41, 4), "icone": (512, 512, 1)}
    with concurrent.futures.ThreadPoolExecutor(4) as fila:
        fotos = dict(zip(pedidos, fila.map(lambda m: foto(m, *pedidos[m]), pedidos)))

    gravar("Interface/cr_mu_lo.OZT", fotos["creditos"], (290, 41), 4)
    gravar("Logo/MU-logo.OZT", fotos["logo"], (512, 256), 2)
    gravar("Logo/MU-logo_g.OZJ", fotos["brilho"], (512, 256), 2)

    estatico = RAIZ / "publico/site/app/estatico"
    fotos["cadastro"].convert("RGB").save(estatico / "faixa.jpg", quality=82, progressive=True)
    fotos["logo"].save(estatico / "marca.png", optimize=True)
    fotos["icone"].resize((192, 192), Image.LANCZOS).save(estatico / "favicon.png", optimize=True)
    fotos["icone"].save(RAIZ / "launcher/app/icone.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])


if __name__ == "__main__":
    main()
