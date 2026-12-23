"""Amostra do tempo dos efeitos sobre uma captura real do jogo. Uso: amostra-efeitos.py <captura.png> <escala da tela, 640x480 = 1>

Desenha como o cliente desenha (buff_strip.rcss e tooltip.rcss do MuMain 1.51.0): ícones de 20x28 a 15 do topo, 5 de vão.
"""
import io
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

raiz = Path(__file__).resolve().parents[2]
captura, escala = Image.open(sys.argv[1]).convert("RGB"), float(sys.argv[2])
NITIDEZ = 2
e = escala * NITIDEZ
fundo = captura.resize((captura.width * NITIDEZ, captura.height * NITIDEZ), Image.LANCZOS)
atlas = Image.open(io.BytesIO((raiz / "launcher/pacote/Data/TexturePacks/fenrir/Interface/newui_statusicon.OZJ").read_bytes()[24:])).convert("RGB")
k = atlas.width / 200
FONTES = Path("C:/Windows/Fonts")


def letra(tamanho, negrito=False):
    return ImageFont.truetype(FONTES / ("palab.ttf" if negrito else "pala.ttf"), round(tamanho * e))


def icone(numero):
    c, l = (numero - 1) % 10, (numero - 1) // 10
    return atlas.crop([round(v * k) for v in (c * 20, l * 28, c * 20 + 20, l * 28 + 28)]).resize((round(20 * e), round(28 * e)), Image.LANCZOS)


def tela(efeitos, contador, dica=None):
    img = fundo.copy()
    d = ImageDraw.Draw(img, "RGBA")
    x0, y0 = img.width / 2 - 100 * e, 15 * e
    for i, (numero, tempo) in enumerate(efeitos):
        x, y = x0 + i * 25 * e, y0
        img.paste(icone(numero), (round(x), round(y)))
        if contador:
            # Igual a tempo_dos_efeitos.rcss: dourado com contorno de 1 pixel, tudo dentro do ícone; com hora são duas linhas.
            linhas = tempo.split("h") if "h" in tempo else [tempo]
            linhas = [linhas[0] + "h", linhas[1]] if len(linhas) == 2 else linhas
            for n, linha in enumerate(linhas):
                meio = (14.5 + 8 * n) if len(linhas) == 2 else 22
                d.text((x + 10 * e, y + meio * e), linha, font=letra(8.5 if len(linha) == 4 and len(linhas) == 1 else 7.5, True), fill="#f0c878",
                       anchor="mm", stroke_width=NITIDEZ, stroke_fill="#120c08")
        if dica and dica[0] == i:
            linhas, largura = dica[1], max(letra(8, n).getlength(t) for t, _, n in dica[1]) + 10 * e
            cx, topo, alto = x + 10 * e, y + 30 * e, 10 * e
            cx = max(cx, largura / 2 + 2 * e)
            d.rectangle((cx - largura / 2, topo, cx + largura / 2, topo + alto * len(linhas) + 4 * e), fill=(0, 0, 0, 204), outline="black", width=round(e))
            for n, (texto, cor, negrito) in enumerate(linhas):
                d.text((cx, topo + 2 * e + alto * (n + .5)), texto, font=letra(8, negrito), fill=cor, anchor="mm")
            px, py = x + 12 * e, y + 16 * e  # ponteiro
            d.polygon([(px, py), (px, py + 13 * e), (px + 3.4 * e, py + 9.8 * e), (px + 8.4 * e, py + 9.4 * e)], fill="#e8dcc0", outline="#1a120a")
    return img


efeitos = [(29, "1h05:30"), (40, "12h10:59"), (30, "555h33:20"), (2, "12:40"), (1, "3:07"), (8, "0:52"), (55, "0:14"), (56, "0:08")]
gelo = [("Gelo", "#80b3ff", True), ("Diminui a velocidade de mobilidade.", "#ffffff", False), ("Duração: 8 Segundo", "#ff1aff", False)]
saida = raiz / "docs/design/efeitos"
a, b = tela(efeitos, False, (7, gelo)), tela(efeitos, True)
a.crop((0, 0, a.width, a.height)).save(saida / "1-so-servidor.jpg", quality=90)
b.save(saida / "2-contador-no-icone.jpg", quality=90)
faixa = [i.crop((round(i.width * .3), 0, round(i.width * .82), round(i.height * .24))) for i in (a, b)]
juntas = Image.new("RGB", (faixa[0].width, faixa[0].height * 2 + 12), "#120c08")
juntas.paste(faixa[0], (0, 0)); juntas.paste(faixa[1], (0, faixa[0].height + 12))
# Sem ampliar, do tamanho em que aparece na tela.
b.resize((captura.width, captura.height), Image.LANCZOS).crop((round(captura.width * .3), 0, round(captura.width * .82), round(captura.height * .16))).save(saida / "contador-tamanho-real.png")
juntas.save(saida / "comparacao-de-perto.jpg", quality=92)
