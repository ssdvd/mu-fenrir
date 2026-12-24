"""Guia do jogo (tecla F1): monta a janela no tema, com as páginas de textos/ajuda.json e as tabelas de ajuda-dados.json.

Uso: python launcher/ajuda.py [previa <captura do jogo> <pasta de saída> [página...]]   (precisa de Pillow e da letra Palatino, do Windows)
Sem nada, só confere. O gerar-pacote.py chama arquivos().

Nada é calculado no jogo: cada linha de texto é medida aqui e sai na posição certa. Se uma página não couber, o gerador para.
O menu e as listas são abas do próprio RmlUi (<tabset>), que trocam de página sem código. Medidas na tela de 640x480 do cliente.

Nos textos: *dourado*, <ve>verde</ve>, <az>azul</az>, <am>amarelo</am>, <ro>roxo</ro>, <an>ancient</an> e <i 14-13> para o desenho de um item.
"""
import html
import json
import re
import struct
import sys
from functools import lru_cache
from pathlib import Path

AQUI = Path(__file__).parent
ITENS = AQUI.parent / "publico/site/app/estatico/itens"
MAPAS = AQUI.parent / "docs/design/ajuda/mapas"
TEMA = "Data/Interface/RmlUi/themes/fenrir"
X, Y, L, A = 46, 9, 548, 414  # a janela
MENU, SUB, PAGINA, LARGA, DIREITA = 14, 141, 254, 150, 528  # onde começa cada coluna, e o fim da página
TOPO, FIM = 36, 393
CORES = {"n": "#e4dccb", "w": "#ffffff", "d": "#ffdc78", "l": "#a8987c", "o": "#f0a850", "c": "#c9a56a", "ve": "#33e07a", "az": "#80b3ff", "am": "#ffe14d", "ro": "#cf7bff", "an": "#3fd8c8"}
CELULA, POR_LINHA = 100, 10  # folha de desenhos dos itens
POR_FOLHA = 1024 // CELULA * POR_LINHA  # o jogo não abre imagem maior que 1024x1024
dados = json.loads((AQUI / "ajuda-dados.json").read_text(encoding="utf-8"))
monstros = {int(n): m for n, m in dados["monstros"].items()}
mapas = {int(n): m for n, m in dados["mapas"].items()}
JOIAS = (("12-15", 12), ("14-13", 25), ("14-14", 30), ("14-16", 72), ("14-22", 72))  # joia e nível mínimo do monstro (publico/backup/fases.json)


def joias(nivel: int) -> str:
    return " ".join(f"<i {n}>" for n, minimo in JOIAS if nivel >= minimo)


def milhar(n: int) -> str:
    return f"{n:,}".replace(",", ".")


# ---------------------------------------------------------------- texto
@lru_cache(None)
def letra(negrito: bool):
    from PIL import ImageFont
    return ImageFont.truetype(f"C:/Windows/Fonts/{'palab' if negrito else 'pala'}.ttf", 200)


@lru_cache(None)
def largura(texto: str, tamanho: float, negrito: bool = False) -> float:
    return letra(negrito).getlength(texto) * tamanho / 200


def pedacos(texto: str, cor: str) -> list[tuple[str, str]]:
    """Divide em (cor, palavra ou espaço). Desenho de item é ("i", número)."""
    saida, atual = [], cor
    for t in re.findall(r"<i [\d-]+>|</?\w+>|\*|[^\S\xa0]+|(?:[^\s*<]|\xa0)+", texto):
        if t == "*":
            atual = "d" if atual != "d" else cor
        elif t.startswith("<i "):
            saida.append(("i", t[3:-1]))
        elif t.startswith("</"):
            atual = cor
        elif t.startswith("<"):
            atual = t[1:-1]
            assert atual in CORES, t
        else:
            saida.append((atual, " " if t.isspace() else t))
    return saida


def medir(ps, tam: float, neg: bool) -> float:
    return sum(tam + .6 if c == "i" else largura(t, tam, neg) for c, t in ps)


def quebrar(texto: str, larg: float, tam: float, cor: str = "n", neg: bool = False) -> list[list]:
    linhas, linha = [], []
    palavras, palavra = [], []
    for p in pedacos(texto, cor) + [("", " ")]:  # uma palavra pode ter mais de uma cor
        if p[1] == " ":
            palavras.append(palavra)
            palavra = []
        else:
            palavra.append(p)
    for palavra in palavras:
        nova = linha + ([(palavra[0][0] if palavra and palavra[0][0] != "i" else cor, " ")] if linha and palavra else []) + palavra
        if linha and medir(nova, tam, neg) > larg * .985:
            linhas.append(linha)
            nova = palavra
        linha = nova
    return linhas + [linha]


# ---------------------------------------------------------------- desenho: cada página é uma lista de peças prontas
class Tela:
    def __init__(self, nome: str, x0: float, x1: float):
        self.nome, self.x0, self.x1, self.y, self.pecas = nome, x0, x1, TOPO, []

    def linha(self, x, y, tam, ps, neg=False, alinhar=0.0):
        """alinhar: 0 à esquerda de x, 0.5 no meio, 1 à direita."""
        x -= medir(ps, tam, neg) * alinhar
        texto, inicio = [], x
        for c, t in ps:
            if c == "i":
                if texto:
                    self.pecas.append(("t", inicio, y, tam, texto, neg))
                self.item(t, x + .3, y + tam * .1, tam)
                x += tam + .6
                texto, inicio = [], x
            else:
                texto.append((c, t))
                x += largura(t, tam, neg)
        if any(t.strip() for _, t in texto):
            self.pecas.append(("t", inicio, y, tam, texto, neg))
        if x > self.x1 + 1.5:
            FALHAS.append(f"{self.nome}: passou da direita em {''.join(t for _, t in ps)}")

    def item(self, n, x, y, lado):
        self.pecas.append(("i", x, y, lado, n))

    def caixa(self, x, y, l, a, classe):
        self.pecas.append(("c", x, y, l, a, classe))

    def texto(self, t, x=None, larg=None, tam=9.4, passo=11.8, cor="n", neg=False):
        x = self.x0 if x is None else x
        for ps in quebrar(t, larg or self.x1 - x, tam, cor, neg):
            self.linha(x, self.y, tam, ps, neg)
            self.y += passo

    # Blocos do ajuda.json.
    def titulo(self, t, leve=""):
        self.linha(self.x0, self.y - 1, 15, [("d", t)], True)
        self.y += 17
        if leve:
            self.texto(leve, cor="l")
        self.y += 5

    def h(self, t):
        self.linha(self.x0, self.y, 10, [("o", t)], True)
        self.caixa(self.x0, self.y + 13, self.x1 - self.x0, .6, "fio")
        self.y += 16

    def p(self, t):
        self.texto(t)
        self.y += 3

    def esp(self, n):
        self.y += n

    def passos(self, lista):
        for i, t in enumerate(lista, 1):
            self.caixa(self.x0, self.y, 12, 12, "bola")
            self.linha(self.x0 + 6, self.y + 1, 8.4, [("d", str(i))], True, .5)
            self.texto(t, self.x0 + 17, tam=9.2, passo=11.4)
            self.y += 3
        self.y += 3

    def tabela(self, colunas, linhas, passo=2.6, numeros=False, vao=7):
        """colunas: títulos; os que começam com > são centrados. Uma célula pode ser só um desenho: <i 14-13>."""
        centro = [c.startswith(">") for c in colunas]
        colunas = [c.lstrip(">") for c in colunas]
        grande = [all(re.fullmatch(r"<i [\d-]+>", r[k]) for r in linhas) for k in range(len(colunas))]
        so_numero = [numeros and k == 0 for k in range(len(colunas))]
        natural = [15 if so_numero[k] else 21 if grande[k] else max([largura(colunas[k], 8.6)] + [medir(pedacos(r[k], "n"), 9.4, False) for r in linhas]) + 2 for k in range(len(colunas))]
        livre = self.x1 - self.x0 - vao * (len(colunas) - 1)
        teto = max(natural)
        while sum(min(n, teto) for n in natural) > livre:
            teto -= 1
            assert teto > 45, (self.nome, "colunas demais", colunas)
        larg = [min(n, teto) for n in natural]
        folga = (livre - sum(larg)) / max(1, len(colunas) - (1 if grande[0] or so_numero[0] else 0))
        larg = [n if grande[k] or so_numero[k] else n + folga for k, n in enumerate(larg)]
        xs = [self.x0 + sum(larg[:k]) + vao * k for k in range(len(larg))]
        if any(colunas):
            for k, c in enumerate(colunas):
                if c:
                    self.linha(xs[k] + (larg[k] / 2 if centro[k] else 0), self.y, 8.6, [("l", c)], False, .5 if centro[k] else 0)
            self.y += 12
        for r in linhas:
            self.caixa(self.x0, self.y, self.x1 - self.x0, .5, "risco")
            celulas = [None if grande[k] else quebrar(c, larg[k], 9.4, "w" if k == next(j for j in range(len(r)) if not grande[j] and not so_numero[j]) else "c" if k == len(r) - 1 and k > 1 and not centro[k] else "n") for k, c in enumerate(r)]
            alto = max(max(len(c) for c in celulas if c) * 11.6, 15 if any(grande) else 0)
            for k, c in enumerate(celulas):
                if grande[k]:
                    self.item(r[k][3:-1], xs[k], self.y + passo / 2 + (alto - 15) / 2, 16)
                    continue
                y = self.y + passo / 2 + (alto - len(c) * 11.6) / 2
                if so_numero[k]:
                    self.caixa(xs[k], y, 11, 11, "bola")
                    self.linha(xs[k] + 5.5, y + 1, 7.8, [("d", r[k])], True, .5)
                    continue
                for ps in c:
                    self.linha(xs[k] + (larg[k] / 2 if centro[k] else 0), y, 9.4, ps, False, .5 if centro[k] else 0)
                    y += 11.6
            self.y += alto + passo
        self.y += 6

    def aviso(self, item, t):
        """Faixa no pé da página."""
        ps = quebrar(t, self.x1 - self.x0 - 30, 9.4)
        alto = 8 + 11.8 * len(ps)
        self.fim = FIM - alto
        self.caixa(self.x0, self.fim, self.x1 - self.x0, alto, "aviso")
        self.item(item, self.x0 + 6, self.fim + (alto - 15) / 2, 15)
        for i, linha in enumerate(ps):
            self.linha(self.x0 + 27, self.fim + 4 + 11.8 * i, 9.4, linha)

    def itens(self, lista, legenda=""):
        """Fileira de peças em quadros, como o set de cada classe."""
        lado = min(46, (self.x1 - self.x0 - 3.6 * (len(lista) - 1)) / len(lista))
        for i, n in enumerate(lista):
            x = self.x0 + i * (lado + 3.6)
            self.caixa(x, self.y, lado, lado + 4, "quadro")
            self.item(n, x + 2, self.y + 4, lado - 4)
        self.y += lado + 7
        if legenda:
            self.texto(legenda, tam=8.8, cor="l")
        self.y += 4

    def etapas(self, lista):
        """Caixas ligadas por setas: [[nome, quando], ...]."""
        n = len(lista)
        larg = (self.x1 - self.x0 - 12 * (n - 1)) / n
        for i, (nome, quando) in enumerate(lista):
            x = self.x0 + i * (larg + 12)
            self.caixa(x, self.y, larg, 28, "etapa")
            tam = min(8.8, 8.8 * (larg - 3) / largura(nome, 8.8))
            self.linha(x + larg / 2, self.y + 2, tam, [("d", nome)], False, .5)
            self.linha(x + larg / 2, self.y + 14, 8.4, [("l", quando)], False, .5)
            if i < n - 1:
                self.linha(x + larg + 6, self.y + 4, 15, [("o", "›")], False, .5)
        self.y += 35

    def numeros(self, pares):
        x = self.x0
        for nome, v in pares:
            self.linha(x, self.y - 1.5, 12, [("d", str(v))], True)
            x += largura(str(v), 12, True) + 4
            self.linha(x, self.y, 9.4, [("n", nome)])
            x += largura(nome, 9.4) + 12
        self.y += 15

    def mapa(self, n, lado=""):
        """O mapa com os spots numerados, e ao lado o que precisa para entrar."""
        y0, tam = self.y, 150
        self.pecas.append(("m", self.x0, y0, tam, n))
        x0, self.x0 = self.x0, self.x0 + tam + 9
        entradas = {}
        for nome, zen, nivel, m in dados["viagens"]:
            if m == n:
                entradas.setdefault((nivel, zen), nome)
        niveis = sorted(entradas)
        self.h("Para entrar")
        for nivel in sorted({a for a, _ in niveis}):
            zens = [z for a, z in niveis if a == nivel]
            self.texto(f"*Nível {nivel}* {milhar(min(zens))}" + (f" a {milhar(max(zens))}" if len(zens) > 1 else "") + " Zen", tam=9)
        self.y += 5
        if lado:
            self.texto(lado, tam=9)
            self.y += 5
        aqui = [m["nivel"] for m in monstros.values() if n in m["mapas"]]
        self.h("Monstros")
        self.p(f"Nível {min(aqui)} ao {max(aqui)}")
        self.h("Joias que caem")
        for i, (j, _) in enumerate([j for j in JOIAS if max(aqui) >= j[1]]):
            self.item(j, self.x0 + i * 20, self.y, 17)
        if self.y + 17 > y0 + tam + 2:
            FALHAS.append(f"{self.nome}: o texto ao lado do mapa passou {self.y + 15 - y0 - tam:.0f}")
        self.x0, self.y = x0, y0 + tam + 7

    def spots(self, n, de=1, ate=99):
        lista = [(i, s) for i, s in enumerate(spots_do(n), 1) if de <= i <= ate]
        self.tabela(["", "Monstro", ">Nível", ">Vida", ">Posição"], [[str(i), monstros[s[1]]["nome"], str(monstros[s[1]]["nivel"]), milhar(monstros[s[1]]["vida"]), f"{s[2]}, {s[3]}"] for i, s in lista], 2.4, True)

    def spots_por_lugar(self, n, coluna):
        """Uma linha por chegada do menu de mover, ou por andar: os monstros, o nível e a posição do spot mais fraco. No mapa, um ponto por spot."""
        lugares = {}
        for s in spots_do(n):
            lugares.setdefault(s[5], []).append((s, monstros[s[1]]))
        self.tabela([coluna, "Monstros", ">Nível", ">Comece em"], [
            [f"*{k}*", ", ".join(dict.fromkeys(m["nome"] for _, m in x)), " a ".join(dict.fromkeys((str(x[0][1]["nivel"]), str(x[-1][1]["nivel"])))), f"{x[0][0][2]}, {x[0][0][3]}"]
            for k, x in sorted(lugares.items())], 1.6)

    def spots_em_duas(self, n, de, ate):
        """Muitos spots: duas colunas, sem a vida."""
        lista = [(i, s) for i, s in enumerate(spots_do(n), 1) if de <= i <= ate]
        meio, y0, x0, x1, pe = (len(lista) + 1) // 2, self.y, self.x0, self.x1, 0
        for k, parte in enumerate((lista[:meio], lista[meio:])):
            self.x0, self.x1, self.y = (x0, x0 + (x1 - x0) / 2 - 4, y0) if k == 0 else (x0 + (x1 - x0) / 2 + 4, x1, y0)
            self.tabela(["", "Monstro", ">Nível"], [[str(i), monstros[s[1]]["nome"], str(monstros[s[1]]["nivel"])] for i, s in parte], 1.6, True, 2.5)
            pe = max(pe, self.y)
        self.x0, self.x1, self.y = x0, x1, pe

    def monstros(self, de, ate):
        comuns = {v[3] for v in dados["viagens"]} | {31}
        lista = sorted((m["nivel"], m["nome"], m["vida"], sorted({mapas[x] for x in m["mapas"] if x in comuns})) for m in monstros.values() if de <= m["nivel"] <= ate and comuns & set(m["mapas"]))
        todas = de >= 72  # todos deixam as cinco joias: a coluna não diria nada
        self.tabela(["Monstro", ">Nível", ">Vida", "Onde"] + ([] if todas else ["Joias"]), [[n, str(nv), milhar(v), f"<c>{', '.join(o)}</c>"] + ([] if todas else [joias(nv) or "<l>nenhuma</l>"]) for nv, n, v, o in lista], 1.5)


    def sets(self, classe):
        self.p(", ".join(f"{nome.replace(' ', chr(160))}{chr(160)}*{nivel}*" for nome, nivel in dados["sets"][str(classe)]) + ".")

    def duas(self, esquerda, direita):
        y0, x0, x1, pe = self.y, self.x0, self.x1, 0
        for k, blocos in enumerate((esquerda, direita)):
            self.x0, self.x1, self.y = (x0, x0 + (x1 - x0) / 2 - 7, y0) if k == 0 else (x0 + (x1 - x0) / 2 + 7, x1, y0)
            for nome, *partes in blocos:
                getattr(self, nome)(*partes)
            pe = max(pe, self.y)
        self.x0, self.x1, self.y = x0, x1, pe


def spots_do(n: int) -> list:
    """Na ordem do nível; na Arena, primeiro os de dentro dos cercados; em mapa com várias chegadas, uma de cada vez."""
    return sorted((s for s in dados["spots"] if s[0] == n), key=lambda s: (-s[4] if n == 6 else s[5], monstros[s[1]]["nivel"], s[2]))


# ---------------------------------------------------------------- páginas
FALHAS: list[str] = []  # todas de uma vez, para corrigir o texto


def montar(nome: str, blocos: list, larga: bool) -> list:
    t = Tela(nome, LARGA if larga else PAGINA, DIREITA)
    t.fim = FIM
    for nome_do_bloco, *partes in blocos:
        getattr(t, nome_do_bloco)(*partes)
    if t.y > t.fim + 6:
        FALHAS.append(f"{nome}: passou {t.y - t.fim:.0f} do pé da página")
    return t.pecas


@lru_cache(None)
def guia() -> list:
    """[(grupo, [(categoria, desenho, [(aba, detalhe, peças)])])]. Categoria de uma página só não tem lista de abas."""
    saida = []
    for grupo in json.loads((AQUI / "textos/ajuda.json").read_text(encoding="utf-8")):
        categorias = []
        for c in grupo["categorias"]:
            if "blocos" in c:
                abas = [("", "", montar(c["nome"], c["blocos"], True))]
            else:
                abas = [(a["nome"], str(a.get("detalhe", "")), montar(f"{c['nome']} > {a['nome']}", a["blocos"], False)) for a in c["abas"]]
                assert len(abas) <= 20, c["nome"]
                for a, d, _ in abas:
                    if largura(a, 9.4) + largura(d, 8.6) > 93:
                        FALHAS.append(f"nome de aba comprido: {a}")
            categorias.append((c["nome"], c["item"], abas))
        saida.append((grupo["grupo"], categorias))
    assert not FALHAS, "Não coube:\n" + "\n".join(FALHAS)
    return saida


@lru_cache(None)
def itens_usados() -> list[str]:
    usados = {i for _, cs in guia() for _, i, _ in cs} | {p[4] for _, cs in guia() for _, _, abas in cs for _, _, ps in abas for p in ps if p[0] == "i"}
    usados = sorted(usados, key=lambda n: tuple(map(int, n.split("-"))))
    assert len(usados) <= POR_LINHA * 20
    return usados


n_ = lambda v: f"{v:.2f}".rstrip("0").rstrip(".")  # noqa: E731
classe_do_tamanho = lambda t: "t" + n_(round(t, 1)).replace(".", "_")  # noqa: E731


def escrever(pecas: list) -> str:
    saida = []
    for tipo, x, y, *r in pecas:
        onde = f"left:{n_(x)}px;top:{n_(y)}px"
        if tipo == "t":
            tam, ps, neg = r
            juntos = []
            for c, t in ps:
                if juntos and (juntos[-1][0] == c or not t.strip()):
                    juntos[-1][1] += t
                else:
                    juntos.append([c, t])
            base = juntos[0][0]
            corpo = "".join(html.escape(t, False) if c == base else f'<span class="{c}">{html.escape(t, False)}</span>' for c, t in juntos)
            saida.append(f'<span class="sharp-text {classe_do_tamanho(tam)} {base}{" neg" if neg else ""}" style="{onde}">{corpo}</span>')
        elif tipo == "i":
            saida.append(f'<div class="ic i{r[1]}" style="{onde};width:{n_(r[0])}px;height:{n_(r[0])}px"></div>')
        elif tipo == "m":
            saida.append(f'<div class="mapa m{r[1]}" style="{onde};width:{r[0]}px;height:{r[0]}px"></div>')
        else:
            saida.append(f'<div class="{r[2]}" style="{onde};width:{n_(r[0])}px;height:{n_(r[1])}px"></div>')
    return "".join(saida)


def tela() -> str:
    """O documento: um <tabset> com o menu e, dentro de cada categoria que tem lista, outro."""
    abas, paginas, y = [], [], 33.0
    for grupo, categorias in guia():
        meio, y = y, y + 14.5
        for i, (nome, item, telas) in enumerate(categorias):
            cabeca = ""
            if i == 0:  # o nome do grupo vai junto da primeira aba dele, mas não recebe o clique
                cabeca = f'<div class="grupo" style="top:{n_(meio - y)}px"><div class="fio-e"></div><div class="fio-d"></div>{escrever([("t", 58 - largura(grupo, 9.4, True) / 2, 1, 9.4, [("o", grupo)], True)])}</div>'
            abas.append(f'<tab class="op" style="left:{MENU}px;top:{n_(y)}px">{cabeca}<div class="ic i{item}"></div><span class="sharp-text t10 nome">{nome}</span></tab>')
            y += 16.6
            if len(telas) == 1 and not telas[0][0]:
                paginas.append(f"<panel>{escrever(telas[0][2])}</panel>")
                continue
            dentro = "".join(f'<tab class="s" style="left:{SUB}px;top:{37 + 17 * k}px"><span class="sharp-text t9_4 nome">{a}</span>' + (f'<span class="sharp-text sharp-right t8_6 det">{d}</span>' if d else "") + "</tab>" for k, (a, d, _) in enumerate(telas))
            paginas.append(f'<panel><tabset class="dentro">{dentro}{"".join(f"<panel>{escrever(ps)}</panel>" for _, _, ps in telas)}</tabset></panel>')
    assert y <= 394, y
    quadro = "".join(f'<div class="q q-{n}"></div>' for n in ("te", "t", "td", "e", "d", "pe", "p", "pd"))
    return f"""<rml>
<head>
	<title>Ajuda</title>
	<link type="text/rcss" href="base.rcss"/>
	<link type="text/rcss" href="help_window.rcss"/>
</head>
<!-- Gerado por launcher/ajuda.py. O X (id fechar) é lido pelo Main.exe alterado: launcher/codigo/ajuda.c. -->
<body data-model="help_window">
<div id="panel" class="stage"><div id="janela"><div class="f f1"></div><div class="f f2"></div><div class="f f3"></div><div class="escuro"></div>{quadro}<span class="sharp-text t12 d neg" style="left:{n_(L / 2 - largura("Guia do MU Fenrir", 12, True) / 2)}px;top:9px">Guia do MU Fenrir</span>
<div class="divisa"></div><tabset>{"".join(abas)}
{chr(10).join(paginas)}</tabset>
<span class="sharp-text t8_4 l" style="left:{n_(L / 2 - largura("F1 abre e fecha", 8.4) / 2)}px;top:398px">F1 abre e fecha</span><div id="fechar"></div></div></div>
</body>
</rml>
"""


def estilo() -> str:
    todas = [p for _, cs in guia() for _, _, abas in cs for _, _, ps in abas for p in ps]
    tamanhos = sorted({round(p[3], 1) for p in todas if p[0] == "t"} | {8.4, 8.6, 9.4, 10, 12})
    sprites = "".join(f"""@spritesheet guia-itens-{f} {{ src: "../../../guia_itens_{f}.tga";
{"".join(f"{chr(9)}i{n}: {k % POR_LINHA * CELULA}px {k // POR_LINHA * CELULA}px {CELULA}px {CELULA}px;{chr(10)}" for k, n in enumerate(itens_usados()[i:i + POR_FOLHA]))}}}
""" for f, i in enumerate(range(0, len(itens_usados()), POR_FOLHA), 1))
    usados = sorted({p[4] for p in todas if p[0] == "m"})
    return f"""/* Gerado por launcher/ajuda.py. Medidas na tela de 640x480; o texto (.sharp-text) é desenhado no tamanho final. */
{sprites}{"".join(f'@spritesheet guia-mapa-{n} {{ src: "../../../guia_mapa_{n}.jpg"; mapa-{n}: 0px 0px 512px 512px; }}{chr(10)}' for n in usados)}@spritesheet guia-fundo {{ src: "../../../newui_msgbox_back.jpg"; guia-fundo: 0px 0px 190px 429px; }}
@spritesheet guia-topo {{ src: "../../../newui_item_back01.tga"; guia-te: 0px 0px 63px 64px; guia-t: 75px 0px 25px 64px; guia-td: 127px 0px 63px 64px; }}
@spritesheet guia-esq {{ src: "../../../newui_item_back02-L.tga"; guia-e: 0px 0px 21px 320px; }}
@spritesheet guia-dir {{ src: "../../../newui_item_back02-R.tga"; guia-d: 0px 0px 21px 320px; }}
@spritesheet guia-pe {{ src: "../../../newui_item_back03.tga"; guia-pe: 0px 0px 50px 45px; guia-p: 75px 0px 25px 45px; guia-pd: 140px 0px 50px 45px; }}

#panel {{ pointer-events: none; font-family: "token(font-body)"; }}
#janela {{ position: absolute; left: {X}px; top: {Y}px; width: {L}px; height: {A}px; pointer-events: auto; }}
.f {{ position: absolute; top: 0; width: 182.8px; height: {A}px; decorator: image(guia-fundo); }}
.f1 {{ left: 0; }} .f2 {{ left: 182.6px; transform: scaleX(-1); }} .f3 {{ left: 365.2px; }}
.escuro {{ position: absolute; left: 8px; top: 28px; right: 8px; bottom: 10px; background-color: #00000070; }}
.q {{ position: absolute; pointer-events: none; }}
.q-te {{ left: 0; top: 0; width: 63px; height: 64px; decorator: image(guia-te); }}
.q-t {{ left: 63px; right: 63px; top: 0; height: 64px; decorator: image(guia-t); }}
.q-td {{ right: 0; top: 0; width: 63px; height: 64px; decorator: image(guia-td); }}
.q-e {{ left: 0; top: 64px; bottom: 45px; width: 21px; decorator: image(guia-e); }}
.q-d {{ right: 0; top: 64px; bottom: 45px; width: 21px; decorator: image(guia-d); }}
.q-pe {{ left: 0; bottom: 0; width: 50px; height: 45px; decorator: image(guia-pe); }}
.q-p {{ left: 50px; right: 50px; bottom: 0; height: 45px; decorator: image(guia-p); }}
.q-pd {{ right: 0; bottom: 0; width: 50px; height: 45px; decorator: image(guia-pd); }}
#fechar {{ position: absolute; right: 3px; top: 1px; width: 26px; height: 26px; pointer-events: auto; cursor: pointer; border-radius: 13px; }}
#fechar:hover {{ background-color: #ffb06030; }}

.sharp-text {{ display: block; position: absolute; white-space: nowrap; line-height: 1.2em; pointer-events: none; }}
.neg {{ font-weight: bold; }}
{"".join(f".{c} {{ color: {v}; }}{chr(10)}" for c, v in CORES.items())}{"".join(f".{classe_do_tamanho(t)} {{ font-size: calc({n_(t)}px * var(--root-scale)); }}{chr(10)}" for t in tamanhos)}
tabset, tabset tabs, tabset panels {{ display: block; position: absolute; left: 0; top: 0; width: 0; height: 0; }}
panel {{ display: block; position: absolute; left: 0; top: 0; width: 0; height: 0; }}
tab {{ display: block; position: absolute; box-sizing: border-box; pointer-events: auto; cursor: pointer; border-left: 1.6px #00000000; click-sound: select; }}
tab .nome {{ color: {CORES["n"]}; }}
tab:hover {{ decorator: linear-gradient(90deg, #f07a2838, #f07a2800); }}
tab:selected {{ border-left-color: #f07a28; decorator: linear-gradient(90deg, #f07a2868, #f07a2800); }}
tab:hover .nome, tab:selected .nome {{ color: #ffffff; }}
.op {{ width: 116px; height: 16.6px; }}
.op .nome {{ left: 24px; top: 2.2px; }}
.op > .ic {{ left: 5px; top: 1.3px; width: 14px; height: 14px; }}
.grupo {{ position: absolute; left: -1.6px; width: 116px; height: 14px; pointer-events: none; }}
.fio-e, .fio-d {{ position: absolute; top: 7px; width: 26px; height: 0.7px; }}
.fio-e {{ left: 0; decorator: linear-gradient(90deg, #c8823000, #c88230); }}
.fio-d {{ right: 0; decorator: linear-gradient(90deg, #c88230, #c8823000); }}
.s {{ width: 106px; height: 17px; border-bottom: 0.5px #c8823022; }}
.s .nome {{ left: 8px; top: 2.4px; }}
.det {{ right: 5px; top: 3px; color: {CORES["l"]}; }}
.s:selected .det {{ color: #ffb060; }}
.divisa {{ position: absolute; left: 136px; top: 36px; width: 0.7px; height: 354px; decorator: linear-gradient(180deg, #c8823000, #c88230 12%, #c88230 88%, #c8823000); }}

.ic, .mapa, .fio, .risco, .bola, .aviso, .quadro, .etapa {{ position: absolute; box-sizing: border-box; pointer-events: none; }}
.fio {{ background-color: #c8823055; }}
.risco {{ background-color: #c8823022; }}
.bola {{ border: 0.8px #c88230; border-radius: 6px; background-color: #160c06; }}
.aviso {{ border-left: 1.6px #f07a28; decorator: linear-gradient(90deg, #3a1d0c, #1a100a00); }}
.quadro {{ border: 0.7px #5e4a2c; background-color: #150e08; }}
.etapa {{ border: 0.7px #8a6a3a; background-color: #00000080; }}
.mapa {{ border: 0.8px #8a6a3a; background-color: #080605; }}
{"".join(f".m{n} {{ decorator: image(mapa-{n}); }}{chr(10)}" for n in usados)}{"".join(f".i{n} {{ decorator: image(i{n}); }}{chr(10)}" for n in itens_usados())}"""


# ---------------------------------------------------------------- imagens
def folha():
    from PIL import Image
    f = Image.new("RGBA", (CELULA * POR_LINHA, CELULA * -(-len(itens_usados()) // POR_LINHA)))
    for k, n in enumerate(itens_usados()):
        im = Image.open(ITENS / f"{n}.webp").convert("RGBA")
        im = im.crop(im.getbbox())
        im.thumbnail((CELULA - 4, CELULA - 4), Image.LANCZOS)
        f.paste(im, (k % POR_LINHA * CELULA + (CELULA - im.width) // 2, k // POR_LINHA * CELULA + (CELULA - im.height) // 2))
    return f


def tga(im) -> bytes:
    from PIL import Image
    assert max(im.size) <= 1024, f"o jogo não abre imagem maior que 1024x1024: {im.size}"
    b = struct.pack("<3B5x4H2B", 0, 0, 2, 0, 0, *im.size, 32, 8)
    return b[:4] + b + im.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes("raw", "BGRA")


def arquivos() -> dict[str, bytes]:
    saida = {f"{TEMA}/help_window.rml": tela().encode(), f"{TEMA}/help_window.rcss": estilo().encode()}
    inteira, altura = folha(), POR_FOLHA // POR_LINHA * CELULA
    for f, y in enumerate(range(0, inteira.height, altura), 1):
        saida[f"Data/Interface/guia_itens_{f}.OZT"] = tga(inteira.crop((0, y, inteira.width, min(y + altura, inteira.height))))
    for n in sorted({p[4] for _, cs in guia() for _, _, abas in cs for _, _, ps in abas for p in ps if p[0] == "m"}):
        jpg = (MAPAS / f"{n}.jpg").read_bytes()
        saida[f"Data/Interface/guia_mapa_{n}.OZJ"] = jpg[:24] + jpg  # o jogo pula os 24 primeiros
    return saida


# ---------------------------------------------------------------- prévia no Chrome, com as mesmas peças
def previa(captura: Path, pasta: Path, so: list[str]) -> None:
    import base64
    import io
    import subprocess
    import tempfile
    from concurrent.futures import ThreadPoolExecutor
    from PIL import Image

    def url(im, tipo="PNG"):
        m = io.BytesIO()
        im.save(m, tipo, quality=88)
        return f"data:image/{tipo.lower()};base64," + base64.b64encode(m.getvalue()).decode()

    def peca(nome, *c):
        b = (AQUI / "pacote/Data/TexturePacks/fenrir/Interface" / nome).read_bytes()
        im = Image.open(io.BytesIO(b[24:] if nome.endswith("J") else b[4:])).convert("RGBA")
        return url(im.crop([v * 2 for v in (c[0], c[1], c[0] + c[2], c[1] + c[3])]))

    fundo = Image.open(captura).convert("RGB")
    e, f = fundo.width / 640, folha()
    cel = lambda n: itens_usados().index(n)  # noqa: E731
    css = estilo().split("#panel", 1)[1]
    css = re.sub(r"decorator: linear-gradient", "background-image: linear-gradient", css)
    css = re.sub(r"calc\(([\d.]+)px \* var\(--root-scale\)\)", r"\1px", css).replace("tab:selected", "tab.on").replace(".s:selected", ".s.on")
    css = re.sub(r"(border(?:-left|-bottom)?: [\d.]+px) #", r"\1 solid #", css)
    for nome, im in {"guia-fundo": peca("newui_msgbox_back.OZJ", 0, 0, 190, 429), "guia-te": peca("newui_item_back01.OZT", 0, 0, 63, 64), "guia-t": peca("newui_item_back01.OZT", 75, 0, 25, 64),
                     "guia-td": peca("newui_item_back01.OZT", 127, 0, 63, 64), "guia-e": peca("newui_item_back02-L.OZT", 0, 0, 21, 320), "guia-d": peca("newui_item_back02-R.OZT", 0, 0, 21, 320),
                     "guia-pe": peca("newui_item_back03.OZT", 0, 0, 50, 45), "guia-p": peca("newui_item_back03.OZT", 75, 0, 25, 45), "guia-pd": peca("newui_item_back03.OZT", 140, 0, 50, 45)}.items():
        css = css.replace(f"decorator: image({nome})", f"background: url({im}) 0 0/100% 100%")

    def pagina(categoria, aba):
        doc = tela().split("<body", 1)[1].split(">", 1)[1].split("</body>")[0]
        escolhida = next(i for i, c in enumerate([c[0] for _, cs in guia() for c in cs]) if c == categoria)
        abas = next(c[2] for _, cs in guia() for c in cs if c[0] == categoria)
        k = next(i for i, a in enumerate(abas) if a[0] == aba)
        menu = "".join((m.replace('class="op"', 'class="op on"') if i == escolhida else m) for i, m in enumerate(re.findall(r'<tab class="op".*?</tab>', doc, re.S)))
        lista = ""
        if aba:
            com_lista = [c[0] for _, cs in guia() for c in cs if c[2][0][0]]
            bloco = re.findall(r'<tabset class="dentro">(.*?)</tabset>', doc, re.S)[com_lista.index(categoria)]
            lista = "".join((m.replace('class="s"', 'class="s on"') if i == k else m) for i, m in enumerate(re.findall(r'<tab class="s".*?</tab>', bloco, re.S)))
        inicio, resto = doc.split("<tabset>", 1)
        return inicio + menu + lista + escrever(abas[k][2]) + resto.rsplit("</tabset>", 1)[1]

    def foto(caso):
        categoria, aba = caso
        doc = pagina(categoria, aba)
        usados = set(re.findall(r'class="ic i([\d-]+)"', doc))
        extra = "".join(f".i{n}{{background:url({url(f.crop((cel(n) % 10 * CELULA, cel(n) // 10 * CELULA, cel(n) % 10 * CELULA + CELULA, cel(n) // 10 * CELULA + CELULA)))}) 0 0/100% 100%}}" for n in usados)
        extra += "".join(f".m{n}{{background:url({url(Image.open(MAPAS / f'{n}.jpg'), 'JPEG')}) 0 0/100% 100%}}" for n in set(re.findall(r'class="mapa m(\d+)"', doc)))
        texto = f"""<!doctype html><meta charset=utf-8><style>body{{margin:0;width:{fundo.width}px;height:{fundo.height}px;overflow:hidden;background:url({url(fundo, "JPEG")})}}
#z{{zoom:{e};position:absolute;left:0;top:0;font-family:'Palatino Linotype'}} #panel{css}{extra} #panel{{font-family:'Palatino Linotype'!important}}</style><div id=z>{doc}</div>"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            pag, png = Path(tmp) / "a.html", Path(tmp) / "a.png"
            pag.write_text(texto, encoding="utf-8")
            subprocess.run(["C:/Program Files/Google/Chrome/Application/chrome.exe", "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tmp}/perfil", f"--screenshot={png}",
                            f"--window-size={fundo.width},{fundo.height}", pag.as_uri()], check=True, timeout=50, capture_output=True)
            Image.open(png).convert("RGB").save(pasta / (re.sub(r"[^\w+-]+", "-", f"{categoria}-{aba}".lower()).strip("-") + ".jpg"), quality=90)

    pasta.mkdir(parents=True, exist_ok=True)
    casos = [(c[0], a[0]) for _, cs in guia() for c in cs for a in c[2] if not so or c[0] in so or f"{c[0]}/{a[0]}" in so]
    with ThreadPoolExecutor(3) as fila:  # três por vez, para não pesar no PC
        list(fila.map(foto, casos))
    print(len(casos), "telas em", pasta)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:2] == ["previa"]:
        previa(Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4:])
    else:
        print(sum(len(c[2]) for _, cs in guia() for c in cs), "páginas,", len(itens_usados()), "desenhos,", len(tela()), "bytes de tela")
