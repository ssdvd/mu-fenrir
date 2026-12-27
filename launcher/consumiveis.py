"""O que faz cada item de consumir, montaria e mascote, na dica do jogo.

Os textos ficam em textos/consumiveis.json: por item (grupo-número) uma lista de linhas, ou uma lista por faixa de nível. Os da loja vêm do
loja.json (com o que está em "a-mais", que não cabe lá), e os orbes e pergaminhos de habilidade, do descricoes.json. O jogo já lê a descrição de cada item em Data/Items, então nada disto
passa pelo Main.exe. Uma linha roxa em branco logo no começo da dica marca o item para a tela (tooltip.rml), que põe o visual das habilidades.
Linha vazia de verdade não serve: o jogo joga fora a cor dela (LegacyTextListTooltip.cpp, BuildLines). Por isso a marca e o traço têm um espaço que não quebra.
"""
import json
import re
from pathlib import Path

TEXTOS = Path(__file__).parent / "textos"
LIMITE = 340  # letras por item; é o tamanho da maior descrição de habilidade com o nome dela na frente
ARQUIVOS = {12: "Group12_Wing", 13: "Group13_Helper", 14: "Group14_Potion", 15: "Group15_Etc"}
# Linhas originais que continuam: quantidade, vida do mascote, partes que faltam e o que não pode ser feito com o item.
FICAM = ("@numberOfItems", "@life", "@cannotBeSold", "@cannotStoreInVault", "@cannotBeTraded", "@remainingTimeShown", "@whenYouRightClick")
SEM_LINHA_DE_CLASSE = ("noClassLines", "noClassOrDurabilityLines")
EM_BRANCO = "\u00a0"
MARCA = {"text": {"en": EM_BRANCO, "pt": EM_BRANCO}, "color": "redPurple"}
TRACO = {"text": {"en": EM_BRANCO, "pt": EM_BRANCO}, "color": "violet"}


def ler(nome: str):
    return json.loads((TEXTOS / f"{nome}.json").read_text(encoding="utf-8"))


def prazo(opcoes: list) -> str:
    dias = [str(o[1]) for o in opcoes if len(o) > 1 and o[1]]
    if not dias:
        return ""
    if dias == ["1"]:
        return "Dura 24 horas corridas a partir do uso, dentro ou fora do jogo."
    lista = dias[0] if len(dias) == 1 else ", ".join(dias[:-1]) + " ou " + dias[-1]
    return f"Dura {lista} dias corridos, conforme o que você comprou."


def textos() -> dict[str, list[tuple[tuple[int, int] | None, str]]]:
    """Item -> linhas, cada uma com a faixa de níveis em que aparece (None: todos)."""
    fonte, saida = ler("consumiveis"), {}
    for item, valor in fonte["itens"].items():
        faixas = {None: valor} if isinstance(valor, list) else {(int(k.split("-")[0]), int(k.split("-")[-1])): v for k, v in valor.items()}
        saida[item] = [(faixa, fonte["partes"].get(t, t)) for faixa, linhas in faixas.items() for t in linhas]

    loja = {"-".join(map(str, i["item"])): i for i in reversed(ler("loja")["itens"].values())}  # o kit usa o desenho de um item avulso, que vem antes
    for item in fonte["da-loja"]:
        linhas = loja[item]["texto"].split("#") + [prazo(loja[item]["opcoes"])] + [fonte["partes"].get(t, t) for t in fonte["a-mais"].get(item, [])]
        assert item not in saida, item
        saida[item] = [(None, t) for t in linhas if t]

    nomes, habilidades = ler("habilidades"), ler("descricoes")["normais"]
    for item, n in fonte["ensina"].items():
        assert item not in saida, item
        saida[item] = [(None, f"Ensina a habilidade {nomes[str(n)]}."), (None, habilidades[str(n)])]
    # O nível do Orbe da Invocação diz qual monstro ele ensina a chamar.
    saida["12-11"] = [((nivel, nivel), t) for nivel in range(7) for t in (f"Ensina a habilidade {nomes[str(30 + nivel)]}.", habilidades[str(30 + nivel)])]

    for item, linhas in saida.items():
        for faixa, t in linhas:
            junto = sum(len(x) for f, x in linhas if f in (None, faixa))
            assert junto <= LIMITE, f"descrição do item {item} com {junto} letras (limite {LIMITE})"
            assert not re.search(r"[—–\"\\<>\n#@]", t) and t == t.strip() and t.endswith("."), f"descrição do item {item}: {t}"
            assert not re.search(r"[{}]", t.replace("{stat}", "")), f"descrição do item {item}: {t}"
    return saida


def nos_niveis(linha: dict, faixa: tuple[int, int] | None) -> dict:
    return {**linha, **({"levels": list(faixa)} if faixa else {})}


def linha(texto: str) -> dict:
    # O "en" é obrigatório no formato do jogo, e o MU Fenrir só tem português.
    return {"text": {"en": texto, "pt": texto}, "color": "yellow"}


def descrever(grupo: int, dados: bytes) -> bytes:
    """Troca a descrição dos itens de um arquivo de Data/Items, sem mudar a quantidade de linhas (derivar.linhas_trocadas pede isso)."""
    texto, base = dados.decode("utf-8-sig"), json.loads(dados.decode("utf-8-sig"))
    originais = {i["number"]: i for i in base["items"]}
    for item, linhas in textos().items():
        g, numero = map(int, item.split("-"))
        if g != grupo:
            continue
        original = originais[numero]
        faixas = list(dict.fromkeys(faixa for faixa, _ in linhas))
        # Um traço por dica: se há linhas para todo nível, elas já o trazem.
        tracos = [None] if None in faixas else [f for f in faixas if not any(o != f and o[0] <= f[0] and f[1] <= o[1] for o in faixas)]
        # Fica também o que é só de um nível que não descrevemos.
        fora = lambda x: None not in faixas and "levels" in x and all(x["levels"][1] < a or x["levels"][0] > b for a, b in faixas)  # noqa: E731, B023
        novas = [x for x in original.get("description", []) if x["text"] in FICAM or fora(x)]
        novas += [{**nos_niveis(x, f), "after": "options"} for x, f in [(TRACO, f) for f in tracos] + [(linha(t), f) for f, t in linhas]]
        # Sem as linhas vazias do fim. Os itens de habilidade mostram a classe, então a que vem antes dela fica.
        mudancas = json.loads(json.dumps(original.get("tooltipLayoutChanges", {})))
        esconder = ["blankAfterOptions"]
        if original.get("tooltipLayout") not in SEM_LINHA_DE_CLASSE and "classRequirements" not in original:
            esconder.append("classLinesBlank")
        mudancas["hide"] = list(dict.fromkeys(mudancas.get("hide", []) + esconder))
        marcas = [nos_niveis(MARCA, f) for f in tracos]
        mudancas["add"] = mudancas.get("add", []) + [{"after": "firstRow", "lines": marcas}]

        inicio = re.search(rf'^      "number": {numero},$', texto, re.M)
        assert inicio, (item, "o arquivo do cliente mudou")
        fim = re.compile(r"^    \}", re.M).search(texto, inicio.end()).start()
        corpo = texto[inicio.end():fim]
        for chave in ("description", "tooltipLayoutChanges"):
            corpo, vezes = re.subn(rf'^      "{chave}": (?:[\[{{]\n.*?^      [\]}}]|.*[\]}}]),$', lambda m: "\n" * m[0].count("\n"), corpo, count=1, flags=re.M | re.S)
            assert vezes == (chave in original), (item, chave)
        novo = json.dumps({"description": novas, "tooltipLayoutChanges": mudancas}, ensure_ascii=False)[1:-1]
        texto = f"{texto[:inicio.end()]} {novo},{corpo}{texto[fim:]}"

    depois = {i["number"]: i for i in json.loads(texto)["items"]}
    mexe = ("description", "tooltipLayoutChanges")
    assert all({k: v for k, v in i.items() if k not in mexe} == {k: v for k, v in depois[n].items() if k not in mexe} for n, i in originais.items())
    return (b"\xef\xbb\xbf" if dados.startswith(b"\xef\xbb\xbf") else b"") + texto.encode()


def telas() -> list[tuple[str, str]]:
    """Trocas no tooltip.rml, depois das de descricoes.telas(). A lista curta não é lida fora do limite: o ternário só avalia o lado escolhido."""
    marca = "lines.size &lt; 3 ? 1 == 0 : lines[1].color_redpurple"
    return [('data-class-tt-button-hint="button_hint"', f'data-class-tt-button-hint="button_hint" data-class-consumir="{marca}"')]
