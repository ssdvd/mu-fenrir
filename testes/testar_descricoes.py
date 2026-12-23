"""Testa a descrição das habilidades sem abrir o jogo: textos completos e a tela da dica avaliada com as regras do RmlUi.

Uso: python testes/testar_descricoes.py
"""
import html
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "launcher"))
import descricoes  # noqa: E402

PEDACO = re.compile(r"\s*('[^']*'|[\w.\[\]]+|&&|\|\||==|<|[?:()])")


class Conta:
    """Como o DataExpression do RmlUi: && e || avaliam os dois lados, o ternário só o escolhido, e índice fora da lista é erro."""

    def __init__(self, texto: str, linhas: list[dict]):
        self.p, self.i, self.linhas = [], 0, linhas
        fim = 0
        while fim < len(texto.rstrip()):
            m = PEDACO.match(texto, fim)
            assert m, f"a tela não entende: {texto[fim:fim + 40]!r}"
            self.p.append(m[1])
            fim = m.end()
        self.valor = self.expressao(True)
        assert self.i == len(self.p), self.p[self.i:self.i + 5]

    def olhar(self):
        return self.p[self.i] if self.i < len(self.p) else ""

    def pegar(self, esperado=None):
        x = self.olhar()
        assert esperado in (None, x), (esperado, x)
        self.i += 1
        return x

    def expressao(self, vale):
        # Laço no lugar da recursão depois do ":", que passa de cem níveis.
        achado, resultado = False, None
        while True:
            agora = vale and not achado
            v = self.comparar(agora)
            while self.olhar() in ("&&", "||"):
                o, d = self.pegar(), self.comparar(agora)
                v = (v and d) if o == "&&" else (v or d)
            if self.olhar() != "?":
                return resultado if achado else v
            self.pegar("?")
            sim = self.expressao(agora and bool(v))
            if agora and v:
                achado, resultado = True, sim
            self.pegar(":")

    def comparar(self, vale):
        v = self.fator(vale)
        if self.olhar() in ("==", "<"):
            o, d = self.pegar(), self.fator(vale)
            return vale and (v == d if o == "==" else v < d)
        return v

    def fator(self, vale):
        x = self.pegar()
        if x == "(":
            v = self.expressao(vale)
            self.pegar(")")
            return v
        if x[0] == "'":
            return x[1:-1]
        if x.isdigit():
            return int(x)
        if x == "lines.size":
            return len(self.linhas)
        m = re.fullmatch(r"lines\[(\d)\]\.(\w+)", x)
        assert m, x
        if vale:
            assert int(m[1]) < len(self.linhas), f"leu a linha {m[1]} de uma dica com {len(self.linhas)}"
            return self.linhas[int(m[1])].get(m[2], False)
        return None


def linha(texto="", **marcas):
    return {"text": texto, **marcas}


def dica_normal(nome, cor="color_blue"):
    return [linha(is_half_spacer=True), linha(nome, bold=True, **{cor: True}), linha(is_half_spacer=True), linha("Mana: 10")]


def dica_mestre(nome):
    return [linha(nome, bold=True, color_yellow=True), linha("Grau 1, nível 0/20"), linha("Dano +5")]


servidor = descricoes.ler("servidor-habilidades")
d = descricoes.Descricoes({h["numero"]: h["nivel_maximo"] for h in servidor if "valor" in h}, {"Lança"})
trocas = d.telas()
habilidade = html.unescape(re.search(r'data-class-habilidade="([^"]*)"', trocas[1][1])[1])
texto, valores = (html.unescape(x) for x in re.findall(r"\{\{([^{}]*)\}\}</div>", trocas[3][1])[1:])


def ver(linhas):
    return tuple(Conta(x, linhas).valor for x in (habilidade, texto, valores))


falhas = 0


def conferir(nome, ok, detalhe=""):
    global falhas
    falhas += not ok
    print("ok " if ok else "FALHA ", nome, "" if ok else detalhe, flush=True)


errados = [n for n, v in d.normais.items() if ver(dica_normal(n)) != (True, v[0], "")]
conferir(f"as {len(d.normais)} dicas da barra mostram a descrição certa", not errados, errados)
errados = [n for n, v in d.mestre.items() if ver(dica_mestre(n)) != (True, *v)]
conferir(f"as {len(d.mestre)} dicas da árvore de mestre mostram a descrição certa", not errados, errados)
for nome, linhas in {
    "botão": [linha("Fechar (C)")], "botão com nome de habilidade": [linha("Defesa")], "dica com duas linhas": [linha("Veneno"), linha("x")],
    "item azul": dica_normal("Espada Curta"), "arma Lança": dica_normal("Lança"), "item branco": dica_normal("Veneno", "color_white"), "dica vazia": [],
}.items():
    resposta = ver(linhas)
    conferir(f"não muda: {nome}", resposta == (False, "", ""), resposta)
nomes = [d.nomes[h["numero"]] for h in servidor if h["numero"] != 58]
conferir("nomes cabem no arquivo do jogo (31 bytes)", all(len(n.encode()) < 32 for n in nomes), [n for n in nomes if len(n.encode()) > 31])
dicas = descricoes.ler("master")
conferir("todo talento de mestre tem a dica curta", all(str(h["numero"]) in dicas for h in servidor if "valor" in h))

# Os três talentos corrigidos na parte 8 do preparo.sql, no nível 1 e no 20.
por_numero = {h["numero"]: h for h in servidor}
conferir("Reforço: Inferno alcança 4 casas", all(por_numero[n]["alcance"] == 4 for n in (381, 486)))
for nome, numeros, esperado in (("HP e mana por monstro morto", (359, 362, 606, 608), (0.023, 0.173)), ("SD por monstro morto", (358, 605), (0.109, 0.820)),
                                ("Menos Desgaste (3)", (312, 590), (1.12, 1.90))):
    achado = {n: tuple(descricoes.calcular(por_numero[n]["valor"], nivel) for nivel in (1, 20)) for n in numeros}
    conferir(f"{nome}: de {esperado[0]} a {esperado[1]}", all(abs(a - e) < 0.002 for v in achado.values() for a, e in zip(v, esperado)), achado)
sys.exit(bool(falhas))
