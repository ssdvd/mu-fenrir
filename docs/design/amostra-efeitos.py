"""Amostra do tempo dos efeitos sobre uma captura real do jogo. Uso: amostra-efeitos.py <captura.png> <escala da tela, 640x480 = 1>

Desenha como o cliente desenha (buff_strip.rcss e tooltip.rcss do MuMain 1.51.0): ícones de 20x28 a 15 do topo, 5 de vão.
"""
import io
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

raiz = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(raiz / "testes"))
from testar_tempo_no_icone import letra as letra_do_jogo, ESTILOS, medir, partes, tamanho  # noqa: E402

captura, escala = Image.open(sys.argv[1]).convert("RGB"), float(sys.argv[2])
atlas = Image.open(io.BytesIO((raiz / "launcher/pacote/Data/TexturePacks/fenrir/Interface/newui_statusicon.OZJ").read_bytes()[24:])).convert("RGB")
k = atlas.width / 200
FONTES = Path("C:/Windows/Fonts")


def letra(corpo, e, negrito=False):
    return ImageFont.truetype(FONTES / ("palab.ttf" if negrito else "pala.ttf"), round(corpo * e))


def icone(numero, e):
    c, l = (numero - 1) % 10, (numero - 1) // 10
    return atlas.crop([round(v * k) for v in (c * 20, l * 28, c * 20 + 20, l * 28 + 28)]).resize((round(20 * e), round(28 * e)), Image.LANCZOS)


def escrever(d, x, y, segundos, e):
    """O tempo como o jogo desenha: letra por letra, nas posições de testar_tempo_no_icone.py, com contorno de 1 pixel."""
    classe, linhas = partes(segundos)
    topo, entrelinha = ESTILOS[classe][:2]
    d.rectangle((x, y + round(topo * e), x + round(20 * e) - 1, y + round((topo + entrelinha * len(linhas)) * e) - 1), fill=(18, 12, 8, 140))
    fonte, _, _, tinta = letra_do_jogo(tamanho(ESTILOS[partes(segundos)[0]][2], e))
    for contorno in (1, 0):
        for linha, lx, ly in medir(segundos, e)[0]:
            px, py = round(x + lx), round(y + ly)
            for c in linha:
                d.text((px, py), c, font=fonte, anchor="ls", fill="#120c08" if contorno else "#f0c878", stroke_width=contorno, stroke_fill="#120c08")
                px += tinta[c][0]


def tela(efeitos, contador, dica=None, ampliar=1):
    e = escala * ampliar
    img = captura.resize((captura.width * ampliar, captura.height * ampliar), Image.LANCZOS)
    d = ImageDraw.Draw(img, "RGBA")
    x0, y0 = img.width / 2 - 100 * e, 15 * e
    for i, (numero, tempo) in enumerate(efeitos):
        x, y = round(x0 + i * 25 * e), round(y0)
        img.paste(icone(numero, e), (x, y))
        if contador:
            escrever(d, x, y, tempo, e)
        if dica and dica[0] == i:
            linhas, largura = dica[1], max(letra(8, e, n).getlength(t) for t, _, n in dica[1]) + 10 * e
            cx, topo, alto = x + 10 * e, y + 30 * e, 10 * e
            cx = max(cx, largura / 2 + 2 * e)
            d.rectangle((cx - largura / 2, topo, cx + largura / 2, topo + alto * len(linhas) + 4 * e), fill=(0, 0, 0, 204), outline="black", width=round(e))
            for n, (texto, cor, negrito) in enumerate(linhas):
                d.text((cx, topo + 2 * e + alto * (n + .5)), texto, font=letra(8, e, negrito), fill=cor, anchor="mm")
            px, py = x + 12 * e, y + 16 * e  # ponteiro
            d.polygon([(px, py), (px, py + 13 * e), (px + 3.4 * e, py + 9.8 * e), (px + 8.4 * e, py + 9.4 * e)], fill="#e8dcc0", outline="#1a120a")
    return img


efeitos = [(56, 8), (55, 52), (1, 187), (2, 760), (8, 3599), (4, 3930), (9, 35999), (29, 86399)]
gelo = [("Gelo", "#80b3ff", True), ("Diminui a velocidade de mobilidade.", "#ffffff", False), ("Duração: 8 Segundo", "#ff1aff", False)]
saida = raiz / "docs/design/efeitos"
tela(efeitos, False, (0, gelo), 2).save(saida / "1-so-servidor.jpg", quality=90)
tela(efeitos, True, ampliar=2).save(saida / "2-contador-no-icone.jpg", quality=92)


def faixa(img):
    return img.crop((round(img.width * .33), 0, round(img.width * .67), round(img.height * .11)))


# Do tamanho em que aparece na janela da captura, e a mesma imagem ampliada 4 vezes, ponto por ponto, para ver a borda.
real = faixa(tela(efeitos, True))
real.save(saida / "contador-tamanho-real.png")
real.resize((real.width * 4, real.height * 4), Image.NEAREST).save(saida / "contador-ampliado.png")
