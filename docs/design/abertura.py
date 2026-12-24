"""Monta a tela de abertura (antes do login) e a de troca de mapa com a pintura do site e do launcher.

Uso, na raiz do repo: python docs/design/abertura.py <cena ampliada 4x> [pasta de saída]
A cena é a do montar-capa.py: as duas pinturas de fábrica juntas, ampliadas com o Real-ESRGAN (realesrgan-x4plus).
Sem pasta de saída, grava no pacote do launcher.

O jogo estica a tela para qualquer janela. Desenhada em 1,68:1, quase não deforma em 16:9 nem em 16:10. A barra é do jogo: vai de 72 a 728
e de 540 a 555, em uma tela de 800 x 600, e a cor dela está em themes/fenrir/title_scene.rcss.
"""
import importlib.util
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

AQUI = Path(__file__).parent
FONTE = AQUI.parents[1] / "publico/site/app/estatico/fontes/grenze-gotisch.woff2"
L, A = 2560, 1524
NOITE, OSSO = "#07090f", "#f1ede6"

spec = importlib.util.spec_from_file_location("gerar_telas", AQUI / "gerar-telas.py")
telas = importlib.util.module_from_spec(spec)
spec.loader.exec_module(telas)


def tela(cena: Image.Image) -> Image.Image:
    grande = cena.resize((2700, round(cena.height * 2700 / cena.width)), Image.LANCZOS)
    # Entre a faixa de cima e o meio, o jogo deixa uma linha de 1 pixel sem nada. A pintura começa nela, saindo do escuro, e a linha some.
    topo = round(A * 119 / 1024) - 4
    apaga = Image.new("L", (1, grande.height))
    for y in range(grande.height):
        apaga.putpixel((0, y), round(255 * min(1, max(0, y - 6) / 150, max(0, (grande.height - 30 - y) / 480))))
    # O fundo chega a preto na linha, que é preta.
    fundo = Image.new("L", (1, A))
    for y in range(A):
        fundo.putpixel((0, y), round(255 * min(1, abs(y - topo - 2) / 110)))
    saida = Image.composite(Image.new("RGB", (L, A), NOITE), Image.new("RGB", (L, A)), fundo.resize((L, A)))
    saida.paste(grande, ((L - grande.width) // 2, topo), apaga.resize(grande.size))
    # O nome acaba antes de 5/6 da altura, onde fica a outra emenda.
    letra, centro = ImageFont.truetype(FONTE, 255), (L // 2, round(A * .762))
    sombra = Image.new("L", (L, A))
    ImageDraw.Draw(sombra).text(centro, "MU Fenrir", 255, letra, "mm")
    saida.paste(NOITE, (0, 0), ImageChops.multiply(sombra.filter(ImageFilter.GaussianBlur(28)), Image.new("L", (L, A), 235)))
    ImageDraw.Draw(saida).text(centro, "MU Fenrir", OSSO, letra, "mm")
    return saida


def main() -> None:
    if len(sys.argv) > 2:
        telas.PACOTE = Path(sys.argv[2]).resolve()
    arte = tela(Image.open(sys.argv[1]).convert("RGB"))
    telas.titulo_e_carga(arte, arte)


if __name__ == "__main__":
    main()
