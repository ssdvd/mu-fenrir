"""Mede, com a letra do jogo, se o tempo cabe dentro do ícone de efeito. Uso: testar_tempo_no_icone.py [medidas.json]  (Windows)

Refaz a conta da biblioteca de telas do jogo (RmlUi): letra em pixels inteiros, avanço inteiro por letra e linha centrada na altura.
O que conta é a tinta de cada letra mais o contorno, com folga de pelo menos 1 pixel até cada borda do ícone de 20 x 28.
Com medidas.json, compara a conta com as posições que a própria biblioteca deu.
"""
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

CSS = (Path(__file__).parent.parent / "launcher/pacote/Data/Interface/RmlUi/themes/fenrir/tempo_dos_efeitos.rcss").read_text(encoding="utf-8")
LARGURA, ALTURA, FOLGA, MAXIMO = 20, 28, 1, (2**31 - 1) // 1000  # o maior efeito que o OpenMU aceita: 24 dias e 20 horas
RESOLUCOES = [(640, 480), (800, 600), (1024, 768), (1280, 720), (1366, 768), (1600, 900), (1920, 1080), (2560, 1440)]


def regra(seletor):
    achadas = [m[2] for m in re.finditer(r"([^{}]*)\{([^}]*)\}", re.sub(r"/\*.*?\*/", "", CSS, flags=re.S))
               if seletor in [s.strip() for s in m[1].split(",")]]
    return dict(re.findall(r"([a-z-]+):\s*([^;]+);", " ".join(achadas)))


def estilo(classe):
    r = regra(".buff-tempo b") | regra(".buff-tempo b." + classe)
    assert (r["width"], r["left"]) == ("20dp", "0dp") and r["text-align"] == "center"
    conta = re.fullmatch(r"calc\(([\d.]+)dp - ([\d.]+)px\)|([\d.]+)dp", r["font-size"])
    corpo = (float(conta[1] or conta[3]), float(conta[2] or 0))  # em dp e quantos pixels tirar
    return *(float(r[k].removesuffix("dp")) for k in ("top", "line-height")), corpo, int(re.search(r"outline\((\d+)px", r["font-effect"])[1])


def partes(segundos):
    h, m, s = segundos // 3600, segundos // 60 % 60, segundos % 60
    return ("nh", [f"{h}h", f"{m:02}:{s:02}"]) if h else ("n%d" % len(f"{m}:{s:02}"), [f"{m}:{s:02}"])


@lru_cache(None)
def letra(tamanho):
    f = ImageFont.truetype("C:/Windows/Fonts/palab.ttf", tamanho, layout_engine=ImageFont.Layout.BASIC)
    return f, *f.getmetrics(), {c: (round(f.getlength(c)), f.getbbox(c, anchor="ls")) for c in "0123456789:h"}


def tamanho(corpo, escala):
    return int(corpo[0] * escala - corpo[1] + 1e-4)


def medir(segundos, escala):
    """Posição de cada linha e a folga em pixels até as bordas: esquerda, topo, direita e base."""
    classe, linhas = partes(segundos)
    topo, entrelinha, corpo, contorno = ESTILOS[classe]
    _, sobe, desce, tinta = letra(tamanho(corpo, escala))
    folga, posicoes = [1e9] * 4, []
    for n, linha in enumerate(linhas):
        x = (LARGURA * escala - sum(tinta[c][0] for c in linha)) / 2
        y = (topo + entrelinha * n) * escala + sobe + (entrelinha * escala - sobe - desce) / 2
        posicoes.append((linha, x, y))
        for c in linha:
            avanco, (a, b, c2, d) = tinta[c]
            borda = (x + a - contorno, y + b - contorno, LARGURA * escala - (x + c2 + contorno), ALTURA * escala - (y + d + contorno))
            folga = [min(p) for p in zip(folga, borda)]
            x += avanco
    return posicoes, folga


ESTILOS = {c: estilo(c) for c in ("n4", "n5", "nh")}
if __name__ == "__main__":
    tempos = sorted({1, 8, 52, 59, 60, 187, 599, 600, 760, 3599, 3600, 3930, 35999, 86399, MAXIMO, *range(1, 3700), *range(3600, 100 * 3600, 3533), *range(100 * 3600, MAXIMO, 7211)})
    ruins = {}
    for largura, altura in RESOLUCOES:
        escala = min(2, max(1, min(largura / 640, altura / 480)))  # o jogo para em 2; telas com ampliação do Windows passam disso
        pior, qual = [1e9] * 4, [0] * 4
        for t in tempos:
            for i, f in enumerate(medir(t, escala)[1]):
                if f < pior[i]:
                    pior[i], qual[i] = f, t
        letras = "/".join(str(tamanho(ESTILOS[c][2], escala)) for c in ESTILOS)
        print(f"{largura}x{altura} (escala {escala:.2f}, letra {letras} px): menor folga esquerda {pior[0]:.1f}, topo {pior[1]:.1f}, direita {pior[2]:.1f}, base {pior[3]:.1f}")
        if min(pior) < FOLGA:
            ruins[f"{largura}x{altura}"] = [(round(f, 1), partes(t)[1]) for f, t in zip(pior, qual)]
    # E todas as escalas no meio do caminho: a janela pode ter qualquer tamanho.
    for escala in (e / 100 for e in range(100, 351)):
        for t in (1, 599, 760, 2640, 3599, 3600, 3930, 35999, 86399, 14400 + 2640, 444 * 3600 + 2640, MAXIMO):
            if min(medir(t, escala)[1]) < FOLGA:
                ruins.setdefault("escala %.2f" % escala, []).append((round(min(medir(t, escala)[1]), 1), partes(t)[1]))
    if len(sys.argv) > 1:
        maior = 0
        for m in json.loads(Path(sys.argv[1]).read_text()):
            conta = medir(m["segundos"], m["escala"])[0]
            assert [p[0] for p in conta] == [p[0] for p in m["linhas"]], (conta, m)
            maior = max(maior, *(abs(a - b) for x, y in zip(conta, m["linhas"]) for a, b in zip(x[1:], y[1:])))
        print(f"diferença máxima para a posição dada pela biblioteca do jogo: {maior:.2f} px")
        assert maior <= 1
    assert not ruins, "sai do ícone ou encosta na borda:\n" + "\n".join(f"  {k}: {v}" for k, v in list(ruins.items())[:12]) + f"\n  ({len(ruins)} casos)"
    print("ok todo tempo cabe no ícone, com folga, em qualquer tamanho de janela")
