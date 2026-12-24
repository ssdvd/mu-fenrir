"""Amostra do botão de organizar no inventário e no baú. Uso: amostra.py <pasta com as capturas da 1.3.0>

Montagem sobre capturas reais do jogo em 1920 x 1080: as janelas são as das capturas; os itens, o botão novo e a dica são postos por cima, com a
arte do cliente. O "depois" sai da mesma conta do servidor (Arrumacao.cs), repetida em planejar().
"""
import io
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

AQUI = Path(__file__).resolve().parent
RAIZ, FOTOS = AQUI.parents[2], Path(sys.argv[1])
ARTE, ITENS = RAIZ / "launcher/pacote/Data/TexturePacks/fenrir/Interface", RAIZ / "publico/site/app/estatico/itens"
U, C = 2.25, 45  # pixels por unidade da janela e por casa, em 1080p
letra = lambda n, negrito=True: ImageFont.truetype(f"C:/Windows/Fonts/{'palab' if negrito else 'pala'}.ttf", n)  # noqa: E731

# Largura, altura e tipo de cada item usado na amostra.
TAMANHOS = {"0-5": (1, 3), "0-3": (1, 3), "5-5": (1, 4), "6-6": (2, 2), "7-1": (2, 2), "8-1": (2, 3), "9-1": (2, 2), "10-1": (2, 2), "11-1": (2, 2), "12-5": (4, 3), "13-3": (1, 1)}
TIPOS = [("12-15", "14-13", "14-14", "14-16", "14-22", "14-31"), ("14-11", "12-32", "14-32", "14-45", "14-141"), ("14-3", "14-6", "14-35")]


def ordem(i):
    grupo, numero = map(int, i[0].split("-"))
    tipo = 3 if i[0] in ("12-5", "13-3") else 4 if grupo == 13 and numero < 28 and numero != 15 else 0 if grupo < 6 else 1 if grupo == 6 else 2 if grupo < 12 else \
        next((5 + n for n, t in enumerate(TIPOS) if i[0] in t), 8)
    return (tipo, -TAMANHOS.get(i[0], (1, 1))[1] if tipo == 0 else 0, *((numero, grupo) if tipo == 2 else (grupo, numero)), -i[3], i[2] * 8 + i[1])


def planejar(itens, linhas):
    cheias, saida = set(), []
    for nome, _, _, pilha in sorted(itens, key=ordem):
        w, h = TAMANHOS.get(nome, (1, 1))
        x, y = next((x, y) for y in range(linhas - h + 1) for x in range(9 - w) if not cheias & {(x + a, y + b) for a in range(w) for b in range(h)})
        cheias |= {(x + a, y + b) for a in range(w) for b in range(h)}
        saida.append((nome, x, y, pilha))
    return saida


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


def texto(d, xy, t, fonte, cor, ancora="la", borda=0):
    d.text(xy, t, font=fonte, fill=cor, anchor=ancora, stroke_width=borda, stroke_fill=(0, 0, 0))


def grade(im, x0, y0, linhas, itens, molde):
    """Redesenha as casas com um pedaço vazio da própria captura (duas linhas da grade) e põe os itens."""
    for y in range(linhas):
        im.paste(molde.crop((0, y % 2 * C, 8 * C, (y % 2 + 1) * C)), (x0, y0 + y * C))
    verde = Image.new("RGB", (C - 2, C - 3), (17, 31, 31))
    m = Image.new("L", verde.size, 90)
    m.paste(255, (3, 4, C - 4, C - 5))
    verde = Image.composite(verde, Image.new("RGB", verde.size), m.filter(ImageFilter.GaussianBlur(2)))
    for nome, x, y, _ in itens:
        w, h = TAMANHOS.get(nome, (1, 1))
        for a in range(w):
            for b in range(h):
                canto = (x0 + (x + a) * C, y0 + (y + b) * C)
                caixa = (*canto, canto[0] + verde.width, canto[1] + verde.height)
                im.paste(ImageChops.add(im.crop(caixa), verde), canto)
    d = ImageDraw.Draw(im)
    for nome, x, y, pilha in itens:
        w, h = TAMANHOS.get(nome, (1, 1))
        i = Image.open(ITENS / f"{nome}.webp").convert("RGBA")
        i = i.crop(i.getbbox())
        cabe = (w * C - 6, h * C - 6) if w * h > 1 else (30, 34)
        k = min(cabe[0] / i.width, cabe[1] / i.height)
        i = i.resize((max(1, round(i.width * k)), max(1, round(i.height * k))), Image.Resampling.LANCZOS)
        im.paste(i, (x0 + x * C + (w * C - 2 - i.width) // 2, y0 + y * C + (h * C - i.height) // 2), i)
        if pilha:
            texto(d, (x0 + (x + 1) * C + 1, y0 + y * C + 3), str(pilha), letra(17), (255, 255, 255), "ra", 1)


def barra(im, esq, dir_, topo, base, painel, zen=None):
    """A barra de Zen perde 36 unidades à direita e o botão entra no lugar, no tamanho dos outros."""
    corta, ponta = 81, im.crop((dir_ - 10, topo, dir_, base))
    fundo = arte("newui_msgbox_back.OZJ")
    fundo = fundo.resize((round(fundo.width * U / 2), round(fundo.height * U / 2))).convert("RGB")
    movido = im.crop(zen) if zen else None
    x, y = round(dir_ - corta - painel[0]), round(topo - 3 - painel[1])
    remendo = fundo.crop((x, y, x + corta + 8, y + base - topo + 8))
    # O brilho da pedra na captura, medido na faixa entre a barra e os botões.
    media = lambda q: q.convert("L").resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))  # noqa: E731
    ganho = media(im.crop((esq + 60, base + 4, dir_ - 20, base + 9))) / max(1, media(remendo))
    remendo = remendo.point(lambda v: min(255, round(v * ganho)))
    borda = Image.new("L", remendo.size)
    borda.paste(255, (0, 3, remendo.width - 5, remendo.height - 3))
    im.paste(remendo, (dir_ - corta, topo - 4), borda.filter(ImageFilter.GaussianBlur(1.5)))
    if movido:
        im.paste(im.crop((zen[0] - corta - 60, zen[1], zen[0] - 60, zen[3])).resize((zen[2] - zen[0], zen[3] - zen[1])), (zen[0] - corta, zen[1]))
        im.paste(movido, (zen[0] - corta, zen[1]))
    im.paste(ponta, (dir_ - corta - 10, topo))
    return dir_ - 73, (topo + base) // 2 - 29


def por_botao(im, onde, estado="normal"):
    b = botao(estado)
    im.paste(b, onde, b)


def dica(im, onde, t, direita):
    d, f = ImageDraw.Draw(im, "RGBA"), letra(17, False)
    w = d.textlength(t, f) + 18
    x = min(onde[0] + 36 - w / 2, direita - w)
    y = onde[1] - 34
    d.rectangle((x, y, x + w, y + 26), fill=(0, 0, 0, 215))
    texto(d, (x + w / 2, y + 13), t, f, (255, 255, 255), "mm")


def mao(im, onde):
    # O cursor do jogo, da própria captura.
    c = arte("Cursor.OZT")
    c = c.crop(c.getbbox())
    c.thumbnail((56, 56))
    im.paste(c, (onde[0] + 40, onde[1] + 26), c)


def lado_a_lado(nome, telas, rotulos, rodape, sub=()):
    margem, topo, pe = 40, 92, 70 + 26 * len(sub)
    w = sum(t.width for t in telas) + margem * (len(telas) + 1)
    folha = Image.new("RGB", (w, max(t.height for t in telas) + topo + pe), (14, 11, 9))
    d, x = ImageDraw.Draw(folha), margem
    for t, r in zip(telas, rotulos):
        folha.paste(t, (x, topo))
        texto(d, (x + t.width / 2, 48), r, letra(34), (255, 220, 120), "mm")
        x += t.width + margem
    for i, s in enumerate(sub):
        texto(d, (w / 2, folha.height - pe + 24 + 26 * i), s, letra(19, False), (228, 220, 203), "mm")
    texto(d, (w / 2, folha.height - 22), rodape, letra(16, False), (160, 146, 120), "mm")
    folha.save(AQUI / nome)


MONTAGEM = "MONTAGEM sobre capturas reais da 1.3.0. O botão ainda não está no jogo."
mochila = [("14-13", 5, 0, 0), ("0-5", 0, 0, 0), ("14-3", 2, 1, 120), ("8-1", 3, 1, 0), ("14-14", 7, 0, 0), ("13-8", 1, 0, 0), ("14-6", 7, 2, 255), ("11-1", 5, 2, 0), ("14-3", 0, 4, 255),
           ("7-1", 1, 4, 0), ("14-11", 4, 5, 0), ("14-13", 6, 5, 0), ("6-6", 2, 6, 0), ("14-22", 7, 6, 0), ("14-14", 0, 7, 0), ("12-15", 5, 7, 0), ("13-12", 7, 4, 0), ("14-3", 6, 7, 255), ("14-13", 3, 5, 0)]
bau = [("12-5", 2, 1, 0), ("14-13", 0, 0, 0), ("14-14", 4, 0, 0), ("0-5", 7, 0, 0), ("14-11", 1, 3, 0), ("8-1", 0, 4, 0), ("14-16", 7, 4, 0), ("5-5", 4, 5, 0), ("12-32", 2, 5, 0), ("14-13", 6, 6, 0), ("7-1", 5, 8, 0),
       ("14-13", 3, 8, 0), ("9-1", 0, 8, 0), ("14-22", 2, 10, 0), ("14-14", 7, 9, 0), ("10-1", 3, 11, 0), ("12-15", 0, 11, 0), ("6-6", 6, 11, 0), ("14-31", 1, 13, 0), ("11-1", 4, 13, 0), ("14-13", 7, 14, 0),
       ("0-3", 2, 12, 0), ("14-141", 6, 5, 0), ("14-11", 0, 14, 0), ("14-14", 6, 14, 0), ("13-3", 1, 0, 0), ("14-45", 3, 7, 0)]

cena = Image.open(FOTOS / "f9.png").convert("RGB")
molde = cena.crop((1528, 490, 1528 + 8 * C, 490 + 2 * C))
inventario = []
for itens, estado in ((mochila, "sobre"), (planejar(mochila, 8), "normal")):
    im = cena.copy()
    grade(im, 1528, 445, 8, itens, molde)
    onde = barra(im, 1522, 1899, 814, 861, (1492.5, 0))
    por_botao(im, onde, estado)
    if estado == "sobre":
        dica(im, onde, "Organizar o inventário", 1916)
        mao(im, onde)
    inventario.append(im)
lado_a_lado("inventario.png", [i.crop((1488, 0, 1920, 976)) for i in inventario], ["Antes", "Depois"], MONTAGEM,
            ["Um clique junta os itens por tipo. O que está vestido e a loja pessoal não mudam."])
d = ImageDraw.Draw(inventario[1], "RGBA")
d.rectangle((500, 14, 1090, 46), fill=(0, 0, 0, 190))
texto(d, (795, 30), MONTAGEM, letra(17, False), (255, 220, 120), "mm")
inventario[1].save(AQUI / "na-tela.png")

cena = Image.open(FOTOS / "david13/6-baus-do-vip.png").convert("RGB")
molde = cena.crop((1099, 121 + 5 * C, 1099 + 8 * C, 121 + 7 * C))
baus = []
for itens, estado in ((bau, "sobre"), (planejar(bau, 15), "normal")):
    im = cena.copy()
    grade(im, 1099, 121, 15, itens, molde)
    onde = barra(im, 1092, 1463, 816, 863, (1065, 0), (1360, 820, 1452, 855))
    por_botao(im, onde, estado)
    if estado == "sobre":
        dica(im, onde, "Organizar este baú", 1490)
        mao(im, onde)
    baus.append(im)
lado_a_lado("bau.png", [i.crop((1062, 0, 1494, 976)) for i in baus], ["Antes", "Depois"], MONTAGEM,
            ["Vale para o baú aberto. No expandido, usa a parte de cima e a de baixo."])

k = 3
faixa = inventario[1].crop((1514, 808, 1910, 940))
perto = Image.new("RGB", (396 * k, 132 * k + 250), (14, 11, 9))
perto.paste(faixa.resize((396 * k, 132 * k), Image.Resampling.LANCZOS), (0, 0))
d = ImageDraw.Draw(perto)
for i, e in enumerate(("normal", "sobre", "apertado")):
    b = botao(e).resize((144, 116), Image.Resampling.LANCZOS)
    x = 396 * k * (2 * i + 1) // 6
    perto.paste(b, (x - 72, 132 * k + 24), b)
    texto(d, (x, 132 * k + 164), {"normal": "Normal", "sobre": "Mouse em cima", "apertado": "Apertado"}[e], letra(24), (255, 220, 120), "mm")
texto(d, (198 * k, perto.height - 26), MONTAGEM, letra(18, False), (160, 146, 120), "mm")
perto.save(AQUI / "de-perto.png")
