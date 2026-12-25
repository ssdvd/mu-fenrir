"""Testa a descrição dos itens de consumir sem abrir o jogo: textos completos, números iguais aos do servidor e a dica montada como o jogo monta.

Uso: python testes/testar_consumiveis.py [pasta com os arquivos originais do cliente]. Sem a pasta, pula a parte que lê Data/Items.
"""
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "launcher"))
import consumiveis  # noqa: E402

falhas = 0


def conferir(nome, ok, detalhe=""):
    global falhas
    falhas += not ok
    print("ok " if ok else "FALHA ", nome, "" if ok else detalhe, flush=True)


textos = consumiveis.textos()
junto = {k: " ".join(t for _, t in v) for k, v in textos.items()}

# Joias: as chances saem do Joias.cs.
joias = dict((a, int(b)) for a, b in re.findall(r"(\w+) = (\d+)[,;]", (RAIZ / "publico/jogo/trava/Joias.cs").read_text(encoding="utf-8").split("public static T")[0]))
for item, nome in (("14-14", "Alma"), ("14-16", "Vida"), ("14-42", "Harmonia")):
    conferir(f"chance da Joia da {nome} igual à do servidor", f"Chance de {joias[nome]}%, ou {joias[nome + 'DoVip']}% com VIP" in junto[item], junto[item])
conferir("sorte da Joia da Alma igual à do servidor", f"Item com sorte soma {joias['Sorte']}%" in junto["14-14"], junto["14-14"])

# Selos, auras e pergaminhos da loja: o efeito no Loja.cs tem de aparecer no texto.
codigo = (RAIZ / "publico/jogo/trava/Loja.cs").read_text(encoding="utf-8")
efeitos = re.findall(r"\[\((\d+), (\d+)\)\] = new\(\d+, \d+, (\d+)(.*)\),\n", codigo)
conferir("o Loja.cs tem os 16 efeitos", len(efeitos) == 16, len(efeitos))
for grupo, numero, a_mais, ganhos in efeitos:
    texto = junto[f"{grupo}-{numero}"].replace(".", "")
    valores = [float(v) for v in re.findall(r"Fixo\(Stats\.\w+, ([\d.]+)f?\)", ganhos)]
    esperados = [f"{round(v * 100)}%" if v <= 1 else f"+{round(v)} " for v in valores] + ([f"{a_mais}% de chance de um item"] if a_mais != "0" else [])
    conferir(f"números do item {grupo}-{numero} iguais aos do servidor", all(e in texto for e in esperados), (esperados, texto))

# Poções: 10, 20 e 30% e o extra de nível baixo são do OpenMU 0.10.1 (RecoverConsumeHandlerPlugIn).
for base, vida in ((1, "vida"), (4, "mana")):
    for i in range(3):
        texto = junto[f"14-{base + i}"]
        conferir(f"poção 14-{base + i}", f"{10 * (i + 1)}% da {vida} máxima" in texto and texto.count(str(50 * (i + 2))) == 2, texto)

cura = re.search(r'\'"TotalRecoverPercentage": (\d+),\'\)\n  where "TypeId" = \'58518298', (RAIZ / "publico/backup/preparo.sql").read_text(encoding="utf-8"))
conferir("a Maçã cura o que o preparo.sql manda", cura and f"Recupera {cura[1]}% da vida máxima" in junto["14-0"], junto["14-0"])

conferir("toda habilidade ensinada tem nome e descrição", all(len(textos[i]) == 2 for i in consumiveis.ler("consumiveis")["ensina"]))

pasta = Path(sys.argv[1]) if len(sys.argv) > 1 else None
if not pasta:
    print("sem a pasta do cliente: Data/Items não foi conferido")
    sys.exit(falhas > 0)


def aparece(linha, nivel):
    a, b = linha.get("levels", (0, 15))
    return a <= nivel <= b


arquivos = {g: json.loads(consumiveis.descrever(g, (pasta / f"Data/Items/{n}.json").read_bytes()).decode("utf-8-sig")) for g, n in consumiveis.ARQUIVOS.items()}
itens = {f"{g}-{i['number']}": i for g, a in arquivos.items() for i in a["items"]}
layouts = {x["name"]: x for x in json.loads((pasta / "Data/Items/Tooltips/Tooltip.json").read_text(encoding="utf-8-sig"))["layouts"]}


def ids(nome):
    x = layouts[nome]
    return {i.get("id") for i in x["lines"]} - {None} if "lines" in x else ids(x["base"]) - set(x["hide"])


errados = [k for k in textos if set(itens[k]["tooltipLayoutChanges"]["hide"]) - ids(itens[k].get("tooltipLayout", "default"))]
conferir("só esconde linhas que o molde do item tem (o jogo recusa o arquivo se não tiver)", not errados, errados)
errados = []
for k in textos:
    for nivel in range(16):
        esperado = [t for f, t in textos[k] if f is None or f[0] <= nivel <= f[1]]
        linhas = [x for x in itens[k]["description"] if x.get("after") and aparece(x, nivel)]
        marcas = [m for m in itens[k]["tooltipLayoutChanges"]["add"][-1]["lines"] if aparece(m, nivel)]
        certo = [""] + esperado if esperado else []
        if [x["text"] and x["text"]["pt"] for x in linhas] != certo or len(marcas) != bool(esperado):
            errados.append((k, nivel))
conferir(f"os {len(textos)} itens mostram um traço e o texto certo em cada nível", not errados, errados[:5])
sys.exit(falhas > 0)
