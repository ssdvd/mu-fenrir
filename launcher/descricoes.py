"""Descrição das habilidades normais e dos talentos de mestre na dica do jogo.

Os textos ficam em textos/descricoes.json e valem para o que está em textos/servidor-habilidades.json (extrair-habilidades.py).
O jogo não tem campo de descrição: a tela da dica (tooltip.rml) escolhe o texto pelo nome da habilidade, que vem na 1ª linha
(mestre) ou na 2ª (normal). As outras dicas não casam com nenhum nome e ficam como sempre foram.
"""
import json
import re
from pathlib import Path

TEXTOS = Path(__file__).parent / "textos"
LIMITE = 300  # letras; mais que isso a dica não cabe na janela de 1280x720 junto com os efeitos calculados pelo jogo
MELHORADA = " Melhorada pela árvore de mestre."


def ler(nome: str):
    return json.loads((TEXTOS / f"{nome}.json").read_text(encoding="utf-8"))


def calcular(formula: str, nivel: int) -> float:
    """Só as contas que o OpenMU usa: números, level, parênteses, + - * / ^ e if(level < n; a; b)."""
    if m := re.fullmatch(r"if\(level < (\d+); ([\d.]+); ([\d.]+)\)", formula):
        return float(m[2] if nivel < int(m[1]) else m[3])
    assert re.fullmatch(r"[\d.\s+\-*/^()]*", formula.replace("level", "")), formula
    return float(eval(formula.replace("^", "**").replace("level", str(nivel)), {"__builtins__": {}}))


def numero(v: float, porcento: bool) -> str:
    """Pontos: o servidor corta as casas. Porcentagem: arredonda. Nos valores pequenos as casas importam."""
    texto = f"{round(v) if porcento else int(v + 1e-6)}" if v >= 20 else f"{v:.1f}" if v >= 1 else f"{v:.2f}"
    return (texto.rstrip("0").rstrip(".") if "." in texto else texto).replace(".", ",")


def tabela(h: dict, d: dict, maximo: int) -> str:
    if not d.get("tabela"):
        return ""
    niveis = (1, maximo // 2, maximo)
    formula = h["exibido"] if d.get("exibido") else h["valor"]
    valores = [d["tabela"].format(numero((calcular(formula, n) - d.get("menos", 0)) * d.get("vezes", 1), "%" in d["tabela"])) for n in niveis]
    return "Nível " + "   ".join(f"{n}: {v}" for n, v in zip(niveis, valores))


class Descricoes:
    """nomes: nome final de cada habilidade. mestre e normais: nome -> (descrição, valores por nível)."""

    def __init__(self, maximos: dict[int, int], itens: set[str]):
        self.servidor = {h["numero"]: h for h in ler("servidor-habilidades")}
        textos, self.nomes = ler("descricoes"), {int(k): v for k, v in ler("habilidades").items()}
        normais, mestre = ({int(k): v for k, v in textos[g].items()} for g in ("normais", "mestre"))
        # 58 é o começo da Nova: o jogo não mostra, só o servidor usa.
        faltam = [n for n, h in self.servidor.items() if n != 58 and n not in (mestre if "valor" in h else normais)]
        assert not faltam, f"habilidades sem descrição: {faltam}"
        sobram = [n for n in {**normais, **mestre} if n not in self.servidor]
        assert not sobram, f"descrições de habilidades que o servidor não tem: {sobram}"

        for n in self.servidor:  # a arma Lança e a habilidade Lança: o mesmo espaço invisível, para a dica do item não mudar
            if self.nomes.get(n) in itens:
                self.nomes[n] += " "
        self.mestre, self.normais = {}, {}
        for n, h in self.servidor.items():
            if "valor" not in h:
                continue
            assert n in maximos, f"talento {n} não está na árvore do cliente"
            valor = (self.texto(n, mestre[n]["texto"]), tabela(h, mestre[n], maximos[n]))
            # Talentos com o mesmo nome e conteúdo diferente: um espaço no fim do nome, que não aparece, separa os dois.
            while self.mestre.get(self.nomes[n], valor) != valor:
                self.nomes[n] += " "
            self.mestre[self.nomes[n]] = valor
        for n, h in self.servidor.items():
            if n == 58 or "valor" in h and "substitui" not in h:
                continue
            if "valor" in h:  # talento que troca uma habilidade: na barra ele aparece como habilidade normal
                base = n
                while "substitui" in self.servidor[base]:
                    if "ativa" in mestre[base]:
                        break
                    base = self.servidor[base]["substitui"]
                texto = mestre[base]["ativa"] if base in mestre else normais[base] + MELHORADA
            else:
                texto = normais[n]
            valor = (self.texto(n, texto), "")
            assert self.normais.setdefault(self.nomes[n], valor) == valor, f"nome repetido com descrição diferente: {self.nomes[n]}"

    @staticmethod
    def texto(n: int, t: str) -> str:
        assert 0 < len(t) <= LIMITE, f"descrição {n} com {len(t)} letras (limite {LIMITE})"
        assert not re.search(r"[—–'\"\\<>&{}\n]", t) and t == t.strip() and t.endswith("."), f"descrição {n} com caractere que a tela não aceita: {t}"
        return t

    def conferir_dicas(self, dicas: dict[str, list[str]], arvore: dict[int, list[int]]) -> None:
        """As linhas curtas (master.json) têm de combinar com a unidade do valor e com os requisitos da árvore do cliente."""
        for n, h in self.servidor.items():
            if "valor" not in h:
                continue
            d = dicas[str(n)] + [""] * 7
            if "%0.2f%%" in d[1]:
                assert calcular(h["exibido"], h["nivel_maximo"]) > 1.2, f"talento {n}: o jogo mostra fração, não porcentagem: {d[1]}"
            for linha, requisito in zip(d[5:7], arvore[n]):
                assert self.nomes[requisito].strip() in linha, f"talento {n}: falta o requisito {self.nomes[requisito]!r} em {linha!r}"

    def telas(self) -> list[tuple[str, str]]:
        """Trocas no tooltip.rml original. O ternário só avalia o lado escolhido, então a lista curta não é lida fora do limite."""
        def por_nome(linha: str, textos: dict, parte: int) -> str:
            grupos = {}
            for nome, valor in textos.items():
                if valor[parte]:
                    grupos.setdefault(valor[parte], []).append(f"{linha}.text == '{nome}'")
            return "".join(f"{' || '.join(c)} ? '{t}' : " for t, c in grupos.items()) + "''"

        def escolher(mestre: str, normal: str, senao: str) -> str:
            return (f"lines.size < 3 ? {senao} : (lines[0].color_yellow && lines[0].bold) ? ({mestre}) : "
                    f"(lines[0].is_half_spacer && lines[1].color_blue && lines[1].bold) ? ({normal}) : {senao}")

        e = lambda x: x.replace("&", "&amp;").replace("<", "&lt;")  # noqa: E731
        algum = lambda linha, textos: " || ".join(f"{linha}.text == '{nome}'" for nome in textos)  # noqa: E731
        habilidade = e(escolher(algum("lines[0]", self.mestre), algum("lines[1]", self.normais), "1 == 0"))
        texto, valores = (e(escolher(por_nome("lines[0]", self.mestre, p), por_nome("lines[1]", self.normais, p), "''")) for p in (0, 1))
        fim = '>{{line.text}}</div>'
        return [
            ('<link type="text/rcss" href="tooltip.rcss"/>', '<link type="text/rcss" href="tooltip.rcss"/><link type="text/rcss" href="dica_habilidade.rcss"/>'),
            ('data-class-tt-button-hint="button_hint"', f'data-class-tt-button-hint="button_hint" data-class-habilidade="{habilidade}"'),
            ("data-style-min-width=\"fixed_width_px + 'px'\"", f"data-style-min-width=\"(({habilidade}) ? text_px * 22 : fixed_width_px) + 'px'\""),
            (fim, fim + f"""<div class="dh-texto" data-style-font-size="text_px + 'px'">{{{{{texto}}}}}</div>"""
                        f"""<div class="dh-valores" data-style-font-size="text_px + 'px'">{{{{{valores}}}}}</div>"""),
        ]
