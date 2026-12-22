"""Desenha a arte original do site (cena, corvo, mata, pedras e marca). Só biblioteca padrão; a semente fixa repete o resultado.

Uso: python docs/design/gerar-arte.py publico/site/app/estatico
"""
import math
import random
import sys
from pathlib import Path

DESTINO = Path(sys.argv[1])
R = random.Random(9)
LARGO, ALTO = 2000, 900


def caminho(pontos, fecha=True):
    n = [(round(x), round(y)) for x, y in pontos]
    s, (px, py) = f"M{n[0][0]} {n[0][1]}l", n[0]
    s += " ".join(f"{x - px} {y - py}" for (px, py), (x, y) in zip(n, n[1:]))
    return s + ("z" if fecha else "")


def aresta(a, b, passos, tremor):
    """Linha quebrada de a até b, com desvio que some nas pontas."""
    out = []
    for i in range(1, passos):
        t = i / passos
        d = tremor * math.sin(math.pi * t) ** .5
        out.append((a[0] + (b[0] - a[0]) * t + R.uniform(-d, d), a[1] + (b[1] - a[1]) * t + R.uniform(-d, d) * .7))
    return out


def montanha(x, y, esq, dir_, base, sombra, luz, neve, neve_sombra):
    topo, pe_e, pe_d = (x, y), (x - esq, base), (x + dir_, base)
    alt = base - y
    lado_e, lado_d = aresta(topo, pe_e, 9, alt * .06), aresta(topo, pe_d, 9, alt * .06)
    espinha = aresta(topo, (x + R.uniform(-.15, .1) * esq, base), 8, alt * .09)
    fim = (x, base)
    s = f'<path fill="{sombra}" d="{caminho([topo, *lado_e, pe_e, fim, *espinha[::-1]])}"/>'
    s += f'<path fill="{luz}" d="{caminho([topo, *lado_d, pe_d, fim, *espinha[::-1]])}"/>'
    # Neve: desce pelas cristas em línguas irregulares, clara do lado do sol.
    for borda, cor, frente in ((lado_d, neve, 1), (lado_e, neve_sombra, -1)):
        k = R.choice((3, 4))
        linguas = []
        a, b = borda[k - 1], espinha[k - 1]
        n = 6
        for i in range(1, n):
            t = i / n
            fundo = alt * (R.uniform(.05, .17) if i % 2 else R.uniform(-.09, -.02))
            linguas.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t + fundo))
        s += f'<path fill="{cor}" d="{caminho([topo, *borda[:k], *linguas, *espinha[:k][::-1]])}"/>'
        # Veios de rocha descendo a encosta.
        d = ""
        for _ in range(5):
            t = R.uniform(.3, .8)
            px, py = x + frente * (dir_ if frente > 0 else esq) * t * R.uniform(.25, .8), y + alt * t
            c = alt * R.uniform(.1, .22)
            d += caminho([(px, py), (px + frente * c * .5, py + c), (px + frente * c * .18, py + c * .72)])
        s += f'<path fill="{cor}" opacity=".45" d="{d}"/>'
    return s


def pinheiro(x, base, h):
    l, n = h * .2, 5
    dir_, esq = [], []
    for i in range(n):
        y = base - h + h * .88 * (i + 1) / n
        w = l * (i + 1.1) / n * R.uniform(.85, 1.15)
        dir_ += [(x + w, y), (x + w * .45, y - h * .035)]
        esq += [(x - w * R.uniform(.9, 1.1), y), (x - w * .45, y - h * .035)]
    return caminho([(x, base - h), *dir_, (x + h * .02, base), (x - h * .02, base), *esq[::-1]])


def cena():
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {LARGO} {ALTO}" preserveAspectRatio="xMidYMax slice">']
    s.append('<defs><linearGradient id="c" x2="0" y2="1"><stop stop-color="#0d1f2b"/><stop offset=".34" stop-color="#1b3f50"/>'
             '<stop offset=".55" stop-color="#4b7480"/><stop offset=".7" stop-color="#d39a6b"/><stop offset=".8" stop-color="#f3d3a2"/></linearGradient>'
             '<radialGradient id="s"><stop offset=".2" stop-color="#ffe9c2" stop-opacity=".75"/><stop offset="1" stop-color="#f0a765" stop-opacity="0"/></radialGradient>'
             '<linearGradient id="b" x2="0" y2="1"><stop stop-color="#e9c79c" stop-opacity="0"/><stop offset="1" stop-color="#e9c79c" stop-opacity=".45"/></linearGradient>'
             '<linearGradient id="n" x2="0" y2="1"><stop stop-color="#cfdfe3"/><stop offset="1" stop-color="#e9f0f1"/></linearGradient></defs>')
    s.append(f'<path fill="url(#c)" d="M0 0h{LARGO}v{ALTO}H0z"/>')
    estrelas = "".join(f"M{R.randrange(LARGO)} {int(R.random() ** 1.7 * 380)}h.1" for _ in range(110))
    s.append(f'<path stroke="#dfe9ea" stroke-width="2.200" stroke-linecap="round" opacity=".55" d="{estrelas}"/>')
    # Nuvens baixas em faixas, riscadas como xilogravura.
    for y, cor, op in ((430, "#2f5868", .55), (480, "#7f8f8c", .5), (525, "#eab884", .5), (560, "#f7dcae", .45)):
        d = ""
        for _ in range(7):
            x, w = R.uniform(-100, LARGO), R.uniform(180, 520)
            yy = y + R.uniform(-22, 22)
            d += f"M{x:.0f} {yy:.0f}q{w * .3:.0f} {-R.uniform(8, 20):.0f} {w * .55:.0f} -3t{w * .45:.0f} 4q{-w * .4:.0f} {R.uniform(5, 13):.0f} {-w:.0f} -1z"
        s.append(f'<path fill="{cor}" opacity="{op}" d="{d}"/>')
    s.append('<circle cx="1390" cy="560" r="430" fill="url(#s)"/>')
    # Cordilheira ao longe, depois a próxima.
    for x, y, e, d in ((90, 470, 260, 300), (520, 500, 260, 260), (840, 450, 300, 260), (1180, 520, 240, 220), (1620, 480, 260, 300), (1930, 440, 280, 200)):
        s.append(montanha(x, y, e, d, 790, "#4a6d7e", "#a08f82", "#f4cf9f", "#7f9dab"))
    for x, y, e, d in ((-20, 430, 330, 380), (640, 560, 330, 330), (330, 500, 320, 300), (1060, 610, 260, 280), (1890, 520, 370, 330), (1560, 600, 250, 270)):
        s.append(montanha(x, y, e, d, 830, "#17323f", "#2a4c5b", "#b9cfd4", "#54798a"))
    s.append(f'<path fill="url(#b)" d="M0 600h{LARGO}v240H0z"/>')
    for cor, base, h0, h1, q in (("#1f4250", 805, 45, 85, 120), ("#12303d", 835, 60, 125, 95)):
        d = ""
        for i in range(q):
            x = LARGO * i / q + R.uniform(-10, 10)
            clareira = .45 if 1150 < x < 1600 else 1
            d += pinheiro(x, base + R.uniform(-4, 8), R.uniform(h0, h1) * clareira)
        s.append(f'<path fill="{cor}" d="{d}M0 {base - 12}h{LARGO}v60H0z"/>')
    s.append('<path fill="url(#n)" d="M0 838q180-34 420-14t520 2 430-22 630 20v76H0z"/>')
    s.append('<path fill="#b4cbd2" d="M0 852q220-22 460 2 200 18 430-4-190 34-430 24-250-14-460-2zM1080 850q240-34 500-12 220 18 420-2v14q-220 16-430 2-240-18-490-2z" opacity=".55"/>')
    s.append("</svg>")
    return "".join(s)


def mata():
    """Faixa de pinheiros que se repete na horizontal, na cor do rodapé."""
    d = "".join(pinheiro(x, 104, R.uniform(38, 92)) for x in range(16, 1200, 19))
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1210 100"><path fill="#0d1f2b" d="{d}M0 92h1210v8H0z"/></svg>'


def pena(x, y, ang, comp, larg, cor, haste="#5f8797", op=.5):
    """Pena: folha com ponta arredondada e haste clara."""
    def p(u, v):
        c, k = math.cos(ang), math.sin(ang)
        return f"{x + u * c - v * k:.0f} {y + u * k + v * c:.0f}"
    folha = f"M{p(0, 0)}C{p(comp * .3, -larg)} {p(comp * .85, -larg * .9)} {p(comp, 0)}C{p(comp * .8, larg)} {p(comp * .3, larg * .9)} {p(0, 0)}z"
    return (f'<path fill="{cor}" stroke="#08151d" stroke-width="1.500" d="{folha}"/>'
            f'<path stroke="{haste}" stroke-width="1.200" opacity="{op}" d="M{p(comp * .15, 0)}L{p(comp * .93, 0)}"/>')


def corvo():
    s = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 520 760" fill="none">']
    s.append('<defs><linearGradient id="p" x2="1" y2=".3"><stop stop-color="#1c3642"/><stop offset=".55" stop-color="#2b4c5a"/><stop offset="1" stop-color="#54747f"/></linearGradient></defs>')
    # Pedra rúnica: bloco inclinado, face lateral ao sol.
    s.append('<path fill="url(#p)" d="M112 418L150 384 236 368 330 378 384 408 402 520 414 660 420 760H78L88 640 96 520z"/>')
    s.append('<path fill="#8d9a95" d="M330 378L384 408 402 520 414 660 420 760H372L366 640 352 500z"/>')
    s.append('<path fill="#6d868d" d="M112 418L150 384 236 368 330 378 340 432 232 416 150 424z"/>')
    s.append('<path fill="#122732" opacity=".55" d="M96 520l22 30-8 70 20 60-14 80H78l10-120zM220 760l10-60 34-22 12 40 40 42z"/>')
    s.append('<path stroke="#0c1c25" stroke-width="3" opacity=".6" d="M150 424l12 34-8 28M340 432l-14 40 10 26M300 760l-12-44 18-36M352 500l20 26M366 640l24-18"/>')
    # Neve no topo da pedra.
    s.append('<path fill="#e9f0f1" d="M106 424L148 380 236 362 332 372 390 408Q378 424 366 412 352 398 340 410 326 426 312 408 290 392 268 404 246 418 226 400 200 392 182 412 168 428 152 416 128 414 106 424z"/>')
    s.append('<path fill="#f8ddb6" d="M236 362L332 372 390 408Q382 418 374 415L326 384z"/>')
    # Faixa com MUNIN em runas do futhark recente, gravada e acesa por dentro.
    s.append('<path stroke="#0c1c25" stroke-width="3" opacity=".7" d="M134 470Q232 446 322 470M128 600Q234 580 340 600"/>')
    runas = [(148, "M0 0V84M-15 2Q-14 36 0 40Q14 36 15 2"), (184, "M0 84V2L22 26V84"), (232, "M0 0V84M-12 32L14 52"), (268, "M0 0V84"), (302, "M0 0V84M-12 32L14 52")]
    for cor, larg, dy in (("#0a1820", 9, 2), ("#f0b13c", 5, 0)):
        for x, d in runas:
            s.append(f'<path stroke="{cor}" stroke-width="{larg}" stroke-linecap="square" transform="translate({x} {488 + dy + abs(x - 230) // 16})" d="{d}"/>')
    # Corvo: cauda, corpo, asa em fileiras de penas, cabeça.
    for i in range(5):
        s.append(pena(352, 300, 1.02 + i * .075, 172 - i * 5, 17, "#0d1e28"))
    s.append('<path fill="#0f222d" d="M22 131C34 104 62 90 104 90C120 66 150 54 180 60C214 66 238 92 262 122C318 170 372 236 398 318L352 344C318 366 262 372 214 356C160 338 120 290 112 226C108 200 104 186 112 170L96 152C74 146 46 142 22 131z"/>')
    s.append('<path fill="#0a1820" d="M214 350l-10 34-22 8h36l10 6 4-46zM262 354l0 30-20 10h36l12 6-6-46z"/>')
    # Peito: escamas de penas.
    for lin in range(6):
        for c in range(4 + (lin > 1)):
            x, y = 122 + lin * 13 + c * 22 + (lin % 2) * 9, 196 + lin * 26 - c * 5
            s.append(pena(x, y, 1.25 - c * .06, 38, 10, ("#152d3a", "#183442", "#122733")[(lin + c) % 3], op=.35))
    # Barba do pescoço, eriçada.
    for i in range(9):
        s.append(pena(106 + i * 12, 150 + (i % 3) * 7, 1.45 - i * .05, 52, 8, ("#10242f", "#1a3644")[i % 2], op=.45))
    # Primárias e secundárias.
    for i in range(8):
        s.append(pena(252 + i * 7, 212 + i * 5, 1.02 - i * .028, 232 - i * 9, 15, ("#0c1b24", "#132a37")[i % 2], "#6d95a5", .7))
    for lin, (n, comp, larg, cores) in enumerate(((8, 104, 14, ("#173240", "#1d3d4d")), (8, 78, 13, ("#1a3745", "#224656")), (7, 54, 12, ("#1f4150", "#285061")))):
        for i in range(n):
            t = i / (n - 1)
            x = 196 + t * 116 - lin * 6 + (1 - t) * lin * 6
            y = 232 - lin * 26 + t * 44 - math.sin(t * math.pi) * 14
            s.append(pena(x, y, 1.18 - t * .3, comp, larg, cores[i % 2], "#7fa6b4", .55))
    # Manto: penas curtas do ombro até a cauda.
    for lin in range(3):
        for i in range(9):
            t = i / 8
            s.append(pena(222 + t * 118 - lin * 17, 120 + t * 132 + lin * 17, .98 - t * .06, 50, 10, ("#112632", "#16303d", "#1a3745")[(lin + i) % 3], "#6d95a5", .4))
    # Dorso ao sol.
    s.append('<path stroke="#f0b98a" stroke-width="4" stroke-linecap="round" d="M184 61C216 67 240 94 263 123C316 169 366 232 392 308"/>')
    # Cabeça.
    s.append('<path fill="#132a36" d="M104 90C120 66 150 54 180 60C212 66 236 90 254 116C236 150 190 168 150 164C126 162 110 158 98 150z"/>')
    for i in range(12):
        a = i / 11
        s.append(pena(126 + a * 96, 84 + math.sin(a * 5) * 12 + a * 16, .55 + a * .3, 34, 6, ("#17323f", "#1d3c4b")[i % 2], op=.4))
    # Bico em duas partes, com brilho.
    s.append('<path fill="#24414e" d="M20 133C30 104 62 88 108 90L112 126C84 122 50 124 20 133z"/>')
    s.append('<path fill="#0a1820" d="M36 134C62 126 88 124 114 128L106 152C82 150 58 144 36 134z"/>')
    s.append('<path stroke="#a9c6cf" stroke-width="3" stroke-linecap="round" d="M34 115C50 100 74 95 98 97"/>')
    s.append('<path fill="#0f222d" d="M74 94C92 86 112 86 126 92L112 108C98 106 84 104 74 94z"/>')
    s.append('<circle cx="138" cy="103" r="12" fill="#08151d"/><circle cx="138" cy="103" r="8" fill="#f0b13c"/><circle cx="136" cy="103" r="4" fill="#08151d"/><circle cx="134" cy="100" r="1.800" fill="#fff"/>')
    s.append('<path fill="#dde9ec" d="M40 760Q60 716 110 722 150 690 214 716 268 700 316 724 372 700 420 726 470 730 486 760z"/>')
    s.append('<path fill="#f7dfba" d="M316 724Q372 700 420 726 470 730 486 760H400Q380 734 316 724z"/>')
    s.append("</svg>")
    return "".join(s)


def runa_gravada(x, y, d, cor):
    return (f'<path stroke="#0a1820" stroke-width="10" transform="translate({x} {y + 2})" d="{d}"/>'
            f'<path stroke="{cor}" stroke-width="5" transform="translate({x} {y})" d="{d}"/>')


U, TH, I, N, RR = "M0 60V2L18 20V60", "M0 0V60M0 14L16 27 0 40", "M0 0V60", "M0 0V60M-10 22L10 37", "M0 60V0L16 13 2 28 17 60"


def pedra(contorno, face, simbolo, nome, cor):
    """Pedra de um servidor: símbolo em cima, nome em runas do futhark recente embaixo."""
    s = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 400" fill="none">'
         '<defs><linearGradient id="p" x2="1" y2=".4"><stop stop-color="#17303c"/><stop offset="1" stop-color="#3a5d6b"/></linearGradient></defs>']
    s.append('<path fill="#b4cbd2" d="M10 384Q150 350 290 384 150 408 10 384z"/>')
    s.append(f'<path fill="url(#p)" d="{contorno}"/><path fill="#6f8c95" d="{face}"/>')
    s.append('<path stroke="#0c1c25" stroke-width="3" opacity=".55" d="M58 262Q142 246 226 262M56 352Q142 338 228 352M70 120l14 22-6 20M222 180l-12 18"/>')
    s.append(simbolo)
    for x, d in nome:
        s.append(runa_gravada(x, 276, d, cor))
    s.append('<path fill="#f4f8f8" d="M22 388Q34 360 70 368 104 350 146 366 190 352 222 368 262 360 280 388 150 402 22 388z"/>')
    s.append("</svg>")
    return "".join(s)


def odin():
    # O olho que Odin manteve: amêndoa, íris e nove riscos, um por noite na árvore.
    raios = "".join(f"M{142 + 62 * math.cos(a):.0f} {150 + 62 * math.sin(a):.0f}L{142 + 80 * math.cos(a):.0f} {150 + 80 * math.sin(a):.0f}"
                    for a in (math.pi + .22 + i * (math.pi - .44) / 8 for i in range(9)))
    olho = "M84 158Q142 100 200 158 142 206 84 158zM142 134a21 21 0 1 0 .1 0"
    simb = (f'<path stroke="#0a1820" stroke-width="11" transform="translate(0 2)" d="{olho}{raios}"/>'
            f'<path stroke="#f0b13c" stroke-width="5" d="{olho}{raios}"/><circle cx="142" cy="155" r="7" fill="#f0b13c"/>')
    return pedra("M48 384L40 180 62 84 128 36 206 52 236 130 240 384z", "M206 52L250 92 264 200 262 384H240L236 130z", simb,
                 ((78, U), (122, TH), (164, I), (200, N)), "#f0b13c")


def thor():
    # Martelo em forma de pingente, com o raio gravado na cabeça.
    m = "M142 84L156 98V122H190L206 142 196 176H88L78 142 94 122H128V98zM142 176V220L134 232 142 242 150 232 142 220"
    raio = "M148 126L126 152H139L133 173 157 144H144z"
    simb = (f'<path stroke="#0a1820" stroke-width="11" transform="translate(0 2)" d="{m}"/>'
            f'<path stroke="#7fd0ee" stroke-width="5" d="{m}"/><path fill="#7fd0ee" d="{raio}"/>')
    return pedra("M44 384L52 210 44 110 96 52 170 40 226 84 238 200 242 384z", "M170 40L226 60 258 120 266 260 264 384H242L238 200 226 84z", simb,
                 ((92, TH), (134, U), (182, RR)), "#7fd0ee")


# Cabeça do corvo sobre o sol: marca e ícone da aba.
MARCA = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><circle cx="32" cy="32" r="31" fill="#f0b13c"/>'
         '<path fill="#10222e" d="M4 34C9 24 17 20 26 20C31 12 41 9 49 14C57 19 62 28 63 38A31 31 0 0 1 34 63C33 55 29 49 24 45L27 42 19 41C13 39 8 37 4 34z"/>'
         '<path fill="#f0b13c" d="M8 34C15 32 22 32 29 33C22 36 14 36 8 34z"/><circle cx="36" cy="25" r="3.600" fill="#f0b13c"/></svg>')

for nome, svg in (("cena.svg", cena()), ("corvo.svg", corvo()), ("mata.svg", mata()), ("odin.svg", odin()), ("thor.svg", thor()), ("favicon.svg", MARCA)):
    (DESTINO / nome).write_text(svg + "\n", encoding="utf-8", newline="\n")
    print(nome, len(svg))
