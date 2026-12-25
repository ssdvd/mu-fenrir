"""Desenha o botão de organizar: a moldura dos outros botões, com espada, escudo e joias. Uso: icone.py, e refaz fenrir_organizar.OZT.

Três quadros de 72 x 58, lado a lado: normal, com o mouse em cima e apertado.
"""
import io
import struct
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

PACOTE = Path(__file__).resolve().parents[3] / "launcher/pacote/Data"
ARTE = PACOTE / "TexturePacks/fenrir/Interface"


def arte(nome):
    b = (ARTE / nome).read_bytes()
    return Image.open(io.BytesIO(b[24:] if nome.endswith("J") else b[4:])).convert("RGBA")


def metal(forma, alto, baixo, z, luz=1.0, sombra=1.2):
    """Uma peça de metal: degradê, luz na borda de cima à esquerda, sombra na de baixo à direita."""
    cor = Image.new("RGBA", (1, forma.height))
    a0, a1 = forma.getbbox()[1], forma.getbbox()[3]
    for y in range(forma.height):
        k = min(1, max(0, (y - a0) / (a1 - a0)))
        cor.putpixel((0, y), tuple(round(a + (b - a) * k) for a, b in zip(alto, baixo)) + (255,))
    cor = cor.resize(forma.size)
    claro = ImageChops.subtract(forma, ImageChops.offset(forma, int(luz * z), int(luz * z)))
    escuro = ImageChops.subtract(forma, ImageChops.offset(forma, -int(sombra * z), -int(sombra * z)))
    cor = Image.composite(Image.new("RGBA", cor.size, (84, 32, 4, 255)), cor, escuro.point(lambda v: v * 8 // 10))
    cor = Image.composite(Image.new("RGBA", cor.size, (255, 246, 190, 255)), cor, claro.point(lambda v: v * 8 // 10))
    cor.putalpha(forma)
    return cor


def icone(lado=(44, 36)):
    """Espada, escudo e joias encaixados: o que o botão faz. Ouro com contorno preto, como o martelo e o baú dos botões do jogo."""
    z, (w, h) = 16, lado
    tela, tudo = Image.new("RGBA", (w * z, h * z)), Image.new("L", (w * z, h * z))
    ouro, cobre = ((255, 222, 96), (236, 128, 14)), ((214, 104, 20), (120, 48, 8))

    def peca(cores, *poligonos, luz=1.0, sombra=1.2):
        forma = Image.new("L", tela.size)
        for pontos in poligonos:
            ImageDraw.Draw(forma).polygon([(x * z, y * z) for x, y in pontos], fill=255)
        tela.alpha_composite(metal(forma, *cores, z, luz, sombra))
        tudo.paste(255, (0, 0), forma)

    # Espada em pé, à esquerda.
    peca(ouro, [(10.5, 2.4), (13.2, 6), (13.2, 23.2), (7.8, 23.2), (7.8, 6)], luz=.9, sombra=1.5)
    peca(cobre, [(9.2, 25), (11.8, 25), (11.8, 31), (9.2, 31)], luz=.6, sombra=.7)
    peca(ouro, [(5, 22.6), (16, 22.6), (16.8, 25.6), (4.2, 25.6)], [(8.4, 30.6), (12.6, 30.6), (12.6, 33.4), (8.4, 33.4)], luz=.7, sombra=.9)
    # Escudo em cima, à direita: a borda de ouro e o meio de cobre, com a cruz.
    escudo = lambda e: [(19.4 + e, 3 + e), (28.5, 4.6 + e), (37.6 - e, 3 + e), (37.6 - e, 11.5), (34.6 - e * .7, 17.6 - e * .4), (28.5, 21.8 - e * 1.3), (22.4 + e * .7, 17.6 - e * .4), (19.4 + e, 11.5)]  # noqa: E731
    peca(ouro, escudo(0))
    peca(cobre, escudo(2.4), luz=.4, sombra=.4)
    peca(ouro, [(27.3, 5.6), (29.7, 5.6), (29.7, 19.6), (27.3, 19.6)], [(21.2, 9.4), (35.8, 9.4), (35.8, 11.8), (21.2, 11.8)], luz=.5, sombra=.6)
    # Duas joias embaixo dele, com as cores da Bênção e da Alma.
    for x, claro, escuro in ((23.6, (206, 190, 255), (92, 70, 214)), (33.4, (255, 176, 200), (208, 24, 84))):
        peca((claro, escuro), [(x - 2.6, 24.6), (x + 2.6, 24.6), (x + 4.5, 27.4), (x, 33.6), (x - 4.5, 27.4)], luz=.8, sombra=1)
    fora = Image.new("RGBA", tela.size, (0, 0, 0, 255))
    fora.putalpha(tudo.filter(ImageFilter.MaxFilter(2 * int(1.1 * z) + 1)))
    fora.alpha_composite(tela)
    return fora.resize(lado, Image.Resampling.LANCZOS)


def botao(estado="normal"):
    topo = 58 if estado == "apertado" else 0
    b = arte("newui_Bt_lock02.OZT").crop((0, topo, 72, topo + 58))
    px, miolo, m = b.load(), Image.new("RGBA", (72, 58)), Image.new("L", (72, 58))
    for y in range(58):
        for x in range(72):
            miolo.putpixel((x, y), tuple(int(v * .62) for v in px[14 if x < 36 else 57, y][:3]) + (255,))
    m.paste(255, (15, 9, 57, 46))
    b.paste(miolo, (0, 0), m.filter(ImageFilter.GaussianBlur(1.5)))
    i = icone()
    if estado == "apertado":
        i = Image.merge("RGBA", [c.point(lambda v: v * 6 // 10) for c in i.split()[:3]] + [i.getchannel("A")])
    if estado == "sobre":
        brilho = Image.new("RGBA", b.size)
        brilho.paste((255, 122, 24, 255), (14, 10), i.getchannel("A"))
        b.alpha_composite(brilho.filter(ImageFilter.GaussianBlur(5)))
        i = Image.blend(i, Image.merge("RGBA", [c.point(lambda v: min(255, v * 5 // 4 + 12)) for c in i.split()[:3]] + [i.getchannel("A")]), 1)
    b.alpha_composite(i, (14, 10))
    return b


if __name__ == "__main__":
    folha = Image.new("RGBA", (256, 64))
    for n, estado in enumerate(("normal", "sobre", "apertado")):
        folha.paste(botao(estado), (72 * n, 0))
    tga = struct.pack("<3B5x4H2B", 0, 0, 2, 0, 0, *folha.size, 32, 8)
    (PACOTE / "Interface/fenrir_organizar.OZT").write_bytes(tga[:4] + tga + folha.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes("raw", "BGRA"))
