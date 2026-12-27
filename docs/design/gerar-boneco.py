"""O boneco de treino de Lorencia: poste de madeira, corpo de estopa cheio de palha, elmo velho, escudo com alvo e espada de pau.

Desenho nosso, feito por este programa, sem arte da Webzen. Uso: python docs/design/gerar-boneco.py
Grava o modelo (BMD versão 10, sem cifra) e a textura (OZJ) em launcher/pacote/Data/Monster. Quem liga o modelo ao monstro 700 é o BONECO, em
launcher/gerar-pacote.py; os bonecos nascem pelo publico/backup/arenas.sql.
"""
import io
import math
import struct
from itertools import pairwise
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SAIDA = Path(__file__).resolve().parents[2] / "launcher/pacote/Data/Monster"
NOME = "fenrir_boneco"
LADO = 512
# Pedaços da textura: x, y, largura e altura.
MADEIRA, ESTOPA, PALHA, FERRO = (0, 0, 128, 256), (128, 0, 256, 256), (384, 0, 128, 256), (0, 256, 128, 128)
CORDA, ROSTO, ALVO, COURO = (0, 384, 128, 128), (128, 256, 128, 128), (256, 256, 256, 256), (128, 384, 128, 128)
RAIZ, TRONCO = 0, 1
EIXO = 22  # altura em que o tronco balança


# ---------------------------------------------------------------- textura
def ruido(alt, larg, *escalas, semente=0):
    """Ruído suave: soma de grades sorteadas, cada uma esticada até o tamanho pedido. Escala é (altura, largura) da mancha, em pontos."""
    r, soma = np.random.default_rng(semente), np.zeros((alt, larg))
    for i, (a, b) in enumerate(escalas):
        g = r.random((max(2, alt // a + 1), max(2, larg // b + 1))) * 255
        soma += np.asarray(Image.fromarray(g.astype("uint8")).resize((larg, alt), Image.BICUBIC), float) / 255 / (i + 1)
    return soma / sum(1 / (i + 1) for i in range(len(escalas)))


def pintar(tom, cor, forca=1.0):
    return np.clip(np.array(cor)[None, None] * (1 + forca * (tom[..., None] - .5)), 0, 255)


def textura() -> Image.Image:
    folha = Image.new("RGB", (LADO, LADO))

    def por(onde, dados):
        im = dados if isinstance(dados, Image.Image) else Image.fromarray(dados.astype("uint8"))
        folha.paste(im, onde[:2])

    x, y, w, h = MADEIRA
    veio = ruido(h, w, (128, 5), (64, 2), (16, 16), semente=1)
    por(MADEIRA, pintar(veio, (104, 74, 46), 1.5))
    d = ImageDraw.Draw(folha)
    for i, (px, py, t) in enumerate(((20, 40, 30), (70, 120, 46), (100, 30, 26), (44, 200, 34), (96, 190, 28))):  # rachaduras
        d.line([(px, py), (px + 2, py + t // 2), (px - 1, py + t)], fill=(42, 28, 17), width=2)

    def trama(alt, larg, cor, semente):
        yy, xx = np.mgrid[:alt, :larg]
        fio = .5 + .07 * np.sign(np.sin(xx * math.pi / 2 + .5)) * np.sign(np.sin(yy * math.pi / 2 + .5)) + .05 * np.sin(yy * math.pi / 2)
        return pintar(fio * .55 + ruido(alt, larg, (64, 64), (20, 20), (2, 2), semente=semente) * .65 - .1, cor, 1.25)

    x, y, w, h = ESTOPA
    por(ESTOPA, trama(h, w, (134, 106, 70), 2))
    d = ImageDraw.Draw(folha)
    for cx, cy, a in ((40, 60, 30), (150, 110, 42), (215, 45, 26), (90, 190, 34), (200, 200, 30)):  # cortes, com a palha aparecendo e a costura
        d.polygon([(x + cx - a, cy), (x + cx, cy - 7), (x + cx + a, cy + 3), (x + cx, cy + 8)], fill=(196, 158, 78), outline=(66, 48, 28))
        for k in range(-a + 8, a - 4, 9):
            d.line([(x + cx + k, cy - 8), (x + cx + k + 4, cy + 10)], fill=(52, 38, 24), width=2)

    x, y, w, h = PALHA
    r, im = np.random.default_rng(3), Image.new("RGB", (w, h), (96, 70, 28))
    d = ImageDraw.Draw(im)
    for _ in range(900):
        px, t, tom = r.integers(-4, w + 4), r.integers(40, 160), r.random()
        py = r.integers(-60, h)
        d.line([(px, py), (px + r.integers(-7, 8), py + t)], fill=tuple(int(c * (.6 + .55 * tom)) for c in (190, 150, 74)), width=int(r.integers(1, 3)))
    por(PALHA, im)

    x, y, w, h = FERRO
    ferrugem = ruido(h, w, (32, 32), (9, 9), (3, 3), semente=4)
    aco = pintar(ruido(h, w, (40, 3), (12, 12), semente=5), (104, 106, 110), 1.0)
    m = np.clip((ferrugem - .5) * 5, 0, 1)[..., None]
    por(FERRO, aco * (1 - m) + pintar(ferrugem, (112, 66, 36), .8) * m)

    x, y, w, h = CORDA
    yy, xx = np.mgrid[:h, :w]
    por(CORDA, pintar(.5 + .45 * np.sin((xx + yy * 1.0) * math.pi / 8) + .2 * (ruido(h, w, (3, 3), semente=6) - .5), (138, 108, 66), 1.1))
    por(COURO, pintar(ruido(h, w, (30, 30), (6, 6), (2, 2), semente=7), (74, 46, 28), 1.3))

    x, y, w, h = ROSTO
    por(ROSTO, trama(h, w, (152, 122, 82), 8))
    d = ImageDraw.Draw(folha)
    for ox in (40, 88):  # olhos de X e boca costurada
        d.line([(x + ox - 9, y + 46), (x + ox + 9, y + 64)], fill=(34, 24, 16), width=7)
        d.line([(x + ox + 9, y + 46), (x + ox - 9, y + 64)], fill=(34, 24, 16), width=7)
    d.line([(x + 34, y + 92), (x + 50, y + 97), (x + 78, y + 97), (x + 94, y + 90)], fill=(34, 24, 16), width=4)
    for k in range(38, 94, 9):
        d.line([(x + k, y + 87), (x + k + 1, y + 103)], fill=(34, 24, 16), width=3)

    x, y, w, h = ALVO
    tabuas = pintar(ruido(h, w, (200, 6), (60, 3), (20, 20), semente=9), (122, 88, 54), 1.3)
    for k in range(0, w, 43):
        tabuas[:, k:k + 3] *= .35
    im = Image.fromarray(tabuas.astype("uint8"))
    tinta, molde = Image.new("RGB", (w, h), (128, 26, 20)), Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(molde)
    for raio, valor in ((92, 225), (70, 0), (50, 225), (28, 0), (14, 235)):
        d.ellipse([128 - raio, 128 - raio, 128 + raio, 128 + raio], fill=valor)
    gasto = np.asarray(molde, float) * np.clip(ruido(h, w, (24, 24), (5, 5), (2, 2), semente=10) * 2.6 - .55, 0, 1)
    im = Image.composite(tinta, im, Image.fromarray(gasto.astype("uint8")).filter(ImageFilter.GaussianBlur(.6)))
    d = ImageDraw.Draw(im)
    for a, b in (((60, 80), (120, 150)), ((150, 60), (190, 130)), ((90, 180), (160, 160)), ((170, 170), (205, 200))):  # marcas de espada
        d.line([a, b], fill=(48, 32, 20), width=4)
        d.line([(a[0] + 2, a[1] - 2), (b[0] + 2, b[1] - 2)], fill=(176, 140, 92), width=1)
    por(ALVO, im)
    return folha


# ---------------------------------------------------------------- modelo
class Malha:
    def __init__(self):
        self.vertices, self.uvs, self.triangulos = [], [], []

    def ponto(self, osso, p, onde, u, v):
        x, y, w, h = onde
        self.vertices.append((osso, p))
        # Um ponto e meio para dentro, para um pedaço da textura não puxar a cor do vizinho.
        self.uvs.append(((x + 1.5 + u * (w - 3)) / LADO, (y + 1.5 + v * (h - 3)) / LADO))
        return len(self.vertices) - 1

    def tubo(self, osso, aneis, onde, lados=10, voltas=1.0, fechar=True):
        """Aneis: (centro, eixo a, eixo b), do começo para o fim. a x b aponta para o fim."""
        linhas = []
        for i, (c, a, b) in enumerate(aneis):
            linha = []
            for k in range(lados + 1):
                ang = 2 * math.pi * k / lados
                p = [c[j] + a[j] * math.cos(ang) + b[j] * math.sin(ang) for j in range(3)]
                u = k / lados * voltas
                linha.append(self.ponto(osso, p, onde, u if u <= 1 else 2 - u, i / (len(aneis) - 1)))
            linhas.append(linha)
        for de, ate in pairwise(linhas):
            for k in range(lados):
                self.triangulos += [(de[k], de[k + 1], ate[k + 1]), (de[k], ate[k + 1], ate[k])]
        if fechar:
            for (c, a, b), sinal in ((aneis[0], -1), (aneis[-1], 1)):
                self.disco(osso, c, a, [sinal * t for t in b], onde, lados)

    def disco(self, osso, c, a, b, onde, lados):
        meio = self.ponto(osso, c, onde, .5, .5)
        roda = [self.ponto(osso, [c[j] + a[j] * math.cos(t) + b[j] * math.sin(t) for j in range(3)], onde, .5 + .5 * math.cos(t), .5 - .5 * math.sin(t))
                for t in (2 * math.pi * k / lados for k in range(lados))]
        self.triangulos += [(meio, roda[k], roda[(k + 1) % lados]) for k in range(lados)]

    def torno(self, osso, perfil, onde, lados=12, achatar=1.0, **mais):
        """Perfil: (altura, raio), de baixo para cima, em volta do poste."""
        self.tubo(osso, [((0, 0, z), (r, 0, 0), (0, r * achatar, 0)) for z, r in perfil], onde, lados, **mais)

    def viga(self, osso, de, ate, largura, altura, onde):
        """Uma peça de quatro lados entre dois pontos, com quinas."""
        d = np.subtract(ate, de).astype(float)
        d /= np.linalg.norm(d)
        cima = np.array((0, 0, 1.0)) if abs(d[2]) < .9 else np.array((0, 1.0, 0))
        a = np.cross(cima, d)
        a /= np.linalg.norm(a)
        b = np.cross(d, a)
        q = [[np.array(c) + a * largura / 2 * i + b * altura / 2 * j for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for c in (de, ate)]
        faces = [(q[0][k], q[0][(k + 1) % 4], q[1][(k + 1) % 4], q[1][k]) for k in range(4)] + [tuple(reversed(q[0])), tuple(q[1])]
        for n, f in enumerate(faces):
            larg = .35 if n < 4 else .3
            i = [self.ponto(osso, list(p), onde, u + .13 * n, v) for p, (u, v) in zip(f, ((0, 0), (larg, 0), (larg, 1), (0, 1)))]
            self.triangulos += [(i[0], i[1], i[2]), (i[0], i[2], i[3])]

    def tufo(self, osso, centro, direcao, raio, abertura, comprimento, fios, semente):
        """Palha saindo: lascas finas em volta de um eixo, vistas dos dois lados."""
        r, d = np.random.default_rng(semente), np.array(direcao, float)
        d /= np.linalg.norm(d)
        a = np.cross(d, (0, 0, 1.0) if abs(d[2]) < .9 else (0, 1.0, 0))
        a /= np.linalg.norm(a)
        b = np.cross(d, a)
        for k in range(fios):
            t = 2 * math.pi * (k + r.random() * .6) / fios
            fora, lado = a * math.cos(t) + b * math.sin(t), -a * math.sin(t) + b * math.cos(t)
            base, ponta = np.array(centro) + fora * raio, np.array(centro) + fora * (raio + abertura * (.6 + .8 * r.random())) + d * comprimento * (.65 + .6 * r.random())
            largo, u = 2 * math.pi * raio / fios * .85, r.random() * .7
            i = [self.ponto(osso, list(p), PALHA, uu, vv) for p, uu, vv in ((base - lado * largo, u, .1), (base + lado * largo, u + .25, .1), (ponta, u + .12, .95))]
            self.triangulos += [(i[0], i[1], i[2]), (i[0], i[2], i[1])]


def modelo() -> Malha:
    m = Malha()
    # Pé: duas vigas cruzadas, com escoras e uma cinta de ferro.
    m.viga(RAIZ, (-46, 0, 6), (46, 0, 6), 13, 12, MADEIRA)
    m.viga(RAIZ, (0, -46, 6.5), (0, 46, 6.5), 13, 12, MADEIRA)
    for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        m.viga(RAIZ, (x * 34, y * 34, 11), (x * 5, y * 5, 44), 7, 6, MADEIRA)
    m.torno(RAIZ, ((8, 8.5), (30, 8)), MADEIRA, 8)
    m.torno(TRONCO, ((22, 7.5), (74, 7)), MADEIRA, 8)
    m.torno(TRONCO, ((38, 9.4), (45, 9.4)), FERRO, 8)
    # Corpo de estopa, amarrado na cintura, com palha embaixo e no pescoço.
    m.torno(TRONCO, ((62, 13), (67, 21), (78, 24), (88, 19.5), (92, 19), (99, 24), (112, 28), (124, 26), (131, 17), (135, 10)), ESTOPA, 14, .82)
    m.torno(TRONCO, ((86, 20.4), (88.5, 22), (92, 22), (94.5, 20.6)), CORDA, 14, .84, fechar=False)
    m.tufo(TRONCO, (0, 0, 68), (0, 0, -1), 14, 9, 24, 22, 1)
    m.tufo(TRONCO, (0, 0, 131), (0, 0, 1), 12, 8, 9, 14, 2)
    # Braços: a travessa, as mangas de estopa e a palha nos punhos.
    m.viga(TRONCO, (-62, 0, 118), (62, 0, 118), 8, 8, MADEIRA)
    for s in (-1, 1):
        aneis = [(s * 20, 13), (s * 30, 12.5), (s * 41, 10.5), (s * 49, 10)]
        m.tubo(TRONCO, [((x, 0, 118), (0, r, 0), (0, 0, s * r)) for x, r in aneis], ESTOPA, 10, .6)
        m.tubo(TRONCO, [((s * x, 0, 118), (0, r, 0), (0, 0, s * r)) for x, r in ((44, 11.4), (47.5, 11.4))], CORDA, 10)
        m.tufo(TRONCO, (s * 49, 0, 118), (s, 0, 0), 8, 6, 15, 14, 3 + s)
    # Cabeça: saco de estopa com o rosto na frente, e um elmo velho.
    cabeca = [(134, 9), (139, 14.5), (147, 17), (156, 16.5), (164, 12), (168, 5)]
    m.torno(TRONCO, cabeca, ESTOPA, 14, .95)
    m.torno(TRONCO, ((133.5, 11), (137.5, 11.4)), CORDA, 12, .95, fechar=False)
    face = []
    for z, r in cabeca[1:-1]:  # o rosto cobre a frente do saco, um nada para fora
        face.append([m.ponto(TRONCO, [(r + .7) * math.sin(t), -(r + .7) * .95 * math.cos(t), z], ROSTO, .5 + t / 2.1, 1 - (z - 139) / 25) for t in np.linspace(-1.05, 1.05, 7)])
    for de, ate in pairwise(face):
        for k in range(6):
            m.triangulos += [(de[k], de[k + 1], ate[k + 1]), (de[k], ate[k + 1], ate[k])]
    m.torno(TRONCO, ((160.5, 18.2), (162, 18.4), (163.5, 17), (168, 15.5), (173, 11), (176, 4.5), (182, 1)), FERRO, 14)
    # Peitoral de tábua com o alvo.
    m.tubo(TRONCO, [((0, -22, 108), (15, 0, 0), (0, 0, 15)), ((0, -26.5, 108.5), (15, 0, 0), (0, 0, 15))], MADEIRA, 14, fechar=False)
    m.disco(TRONCO, (0, -26.5, 108.5), (15, 0, 0), (0, 0, 15), ALVO, 14)
    # Escudo na mão esquerda, com aro e bossa de ferro, e espada de pau na direita.
    m.tubo(TRONCO, [((60, -9, 112), (24, 0, 0), (0, 0, 24)), ((60, -13, 112), (24, 0, 0), (0, 0, 24))], FERRO, 18)
    m.disco(TRONCO, (60, -13.4, 112), (22, 0, 0), (0, 0, 22), ALVO, 18)
    m.tubo(TRONCO, [((60, -13.5, 112), (6, 0, 0), (0, 0, 6)), ((60, -17, 112), (4.5, 0, 0), (0, 0, 4.5)), ((60, -19, 112), (1, 0, 0), (0, 0, 1))], FERRO, 10)
    m.viga(TRONCO, (-60, -7, 96), (-60, -7, 124), 5, 5, COURO)
    m.viga(TRONCO, (-74, -7, 124), (-46, -7, 124), 6, 6, MADEIRA)
    m.viga(TRONCO, (-60, -7, 126), (-60, -7, 186), 10, 4, MADEIRA)
    return m


def movimentos():
    """Por animação do jogo, a inclinação do tronco em cada quadro (graus, para a frente e para o lado). Parado, ele range um pouco; no golpe, balança."""
    parado = [(1.2 * math.sin(2 * math.pi * k / 12), .8 * math.cos(2 * math.pi * k / 12)) for k in range(12)]
    golpe = [(a * math.exp(-k / 3.2), b * math.exp(-k / 3.2)) for k, (a, b) in enumerate((0, 0) if k == 0 else (-17 * math.cos((k - 1) * 1.25), 7 * math.sin((k - 1) * 1.25)) for k in range(10))]
    # parado, parado, andar, ataque, ataque, golpe, morte
    return [parado, parado, parado, parado, parado, golpe, golpe]


def bmd(m: Malha) -> bytes:
    pos = np.array([p for _, p in m.vertices])
    normais, soma = np.zeros_like(pos), {}
    for t in m.triangulos:
        n = np.cross(pos[t[1]] - pos[t[0]], pos[t[2]] - pos[t[0]])
        for i in t:
            normais[i] += n
    normais /= np.maximum(np.linalg.norm(normais, axis=1), 1e-6)[:, None]
    for i, p in enumerate(pos):  # a emenda do tubo: o mesmo lugar com normais parecidas vira uma normal só
        soma.setdefault(tuple(p.round(2)), []).append(i)
    lisas = normais.copy()
    for grupo in soma.values():
        for i in grupo:
            n = sum(normais[j] for j in grupo if normais[i] @ normais[j] > .6)
            lisas[i] = n / max(np.linalg.norm(n), 1e-6) if np.any(n) else (0, 0, 1)
    # Lascas de palha têm os dois lados no mesmo lugar e a soma dá zero: a luz vem de cima.
    lisas[np.linalg.norm(lisas, axis=1) < .5] = (0, 0, 1)
    d = bytearray(b"BMD\x0a" + f"{NOME}.smd".encode().ljust(32, b"\0"))
    acoes = movimentos()
    q = len(pos)
    d += struct.pack("<3h", 1, 2, len(acoes)) + struct.pack("<5h", q, q, q, len(m.triangulos), 0)
    for (osso, p) in m.vertices:
        d += struct.pack("<h2x3f", osso, p[0], p[1], p[2] - (EIXO if osso == TRONCO else 0))
    for i, (osso, _) in enumerate(m.vertices):
        d += struct.pack("<h2x3fh2x", osso, *lisas[i], i)
    for uv in m.uvs:
        d += struct.pack("<2f", *uv)
    for t in m.triangulos:
        d += struct.pack("<bx", 3) + struct.pack("<4h", *t, 0) * 3 + bytes(64 - 26)
    d += f"{NOME}.jpg".encode().ljust(32, b"\0")
    for a in acoes:
        d += struct.pack("<h?", len(a), False)
    for nome, pai, z in (("Pe", -1, 0), ("Tronco", 0, EIXO)):
        d += b"\0" + nome.encode().ljust(32, b"\0") + struct.pack("<h", pai)
        for a in acoes:
            d += b"".join(struct.pack("<3f", 0, 0, z) for _ in a)
            d += b"".join(struct.pack("<3f", *((math.radians(x), math.radians(y), 0) if pai == 0 else (0, 0, 0))) for x, y in a)
    return bytes(d)


if __name__ == "__main__":
    SAIDA.mkdir(parents=True, exist_ok=True)
    m = modelo()
    (SAIDA / f"{NOME}.bmd").write_bytes(bmd(m))
    jpg = io.BytesIO()
    textura().save(jpg, "JPEG", quality=92, subsampling=0)
    (SAIDA / f"{NOME}.OZJ").write_bytes(jpg.getvalue()[:24] + jpg.getvalue())
    print(len(m.vertices), "pontos,", len(m.triangulos), "triângulos,", sum(f.stat().st_size for f in SAIDA.glob(NOME + "*")), "bytes")
