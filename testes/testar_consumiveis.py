"""Testa a descrição dos itens de consumir, das montarias e dos mascotes sem abrir o jogo: textos completos, números iguais aos do servidor e a dica montada como o jogo monta.

Uso: python testes/testar_consumiveis.py [pasta com os arquivos originais do cliente]. Sem a pasta, pula a parte que lê Data/Items.
"""
import html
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
    esperados = [f"{round(v * 100)}%" if v <= 1 else f"+{round(v)} " for v in valores] + ([{"50": "em metade dos monstros, uma segunda chance de soltar item"}[a_mais]] if a_mais != "0" else [])
    conferir(f"números do item {grupo}-{numero} iguais aos do servidor", all(e.lower() in texto.lower() for e in esperados), (esperados, texto))

# Poções: 10, 20 e 30% e o extra de nível baixo são do OpenMU 0.10.1 (RecoverConsumeHandlerPlugIn).
for base, vida in ((1, "vida"), (4, "mana")):
    for i in range(3):
        texto = junto[f"14-{base + i}"]
        conferir(f"poção 14-{base + i}", f"{10 * (i + 1)}% da {vida} máxima" in texto and texto.count(str(50 * (i + 2))) == 2, texto)

cura = re.search(r'\'"TotalRecoverPercentage": (\d+),\'\)\n  where "TypeId" = \'58518298', (RAIZ / "publico/backup/preparo.sql").read_text(encoding="utf-8"))
conferir("a Maçã cura o que o preparo.sql manda", cura and f"Recupera {cura[1]}% da vida máxima" in junto["14-0"], junto["14-0"])

# Montarias e mascotes: os valores são do OpenMU 0.10.1 (VersionSeasonSix/Items/Pets.cs, MovementSpeedConstants.cs e AttackableExtensions.cs). Andando, a velocidade é 12.
corre = lambda v: f"{round((v / 12 - 1) * 100)}%"  # noqa: E731
for item, esperados in {
    "13-0": ("20%", "+50 de vida máxima"), "13-1": ("30%",), "13-2": (corre(15), "Dez"), "13-3": ("Icarus", "15%", "10%", "30%", corre(15)),
    "13-37": ("Icarus", corre(17), corre(19), "10%", "Joia da Bênção"), "13-64": ("+40%", "+10 de velocidade"), "13-65": ("30%", "+50 de vida máxima"),
    "13-67": ("Zen",), "13-80": ("+50% de experiência", "+50 de defesa", "Recolhe"), "13-106": ("+50% de zen", "+50 de defesa", "Recolhe"),
    "13-123": ("+20%", "+10 de velocidade", "+30% de experiência", "+60%", "Recolhe"),
}.items():
    conferir(f"números da montaria ou mascote {item}", all(e in junto[item] for e in esperados), junto[item])
com_prazo = {f"13-{n}" for n in re.findall(r"\[(\d+)\] = \"(?:Dem|Esp|Mas)", (RAIZ / "publico/jogo/trava/Prazos.cs").read_text(encoding="utf-8"))}
conferir("mascote com prazo diz as 24 horas, e só os outros somem com o dano", len(com_prazo) == 5 and all(("24 horas" in junto[i], "some quando" in junto[i]) == (i in com_prazo, i not in com_prazo and i != "13-37")
         for i in (f"13-{n}" for n in (0, 1, 2, 3, 37, 64, 65, 67, 80, 106, 123))), com_prazo)


def classes(linha):
    """Classes que a tela dá à linha. Como o BuildLines do MuMain (LegacyTextListTooltip.cpp): a linha vazia vira espaço e perde a cor e o negrito."""
    texto = linha["text"]["pt"] if isinstance(linha["text"], dict) else linha["text"]
    if texto in ("", " "):
        return {"tt-line", "tt-half-spacer" if not texto else "tt-full-spacer"}
    return {"tt-line", "tt-" + linha.get("color", "white").lower()} | ({"bold"} if linha.get("bold") else set())


vazia, titulo, corpo = {"text": ""}, {"text": "Item", "bold": True}, consumiveis.linha("Texto.")
marca = html.unescape(re.search(r'data-class-consumir="([^"]*)"', consumiveis.telas()[0][1])[1])
pede = re.fullmatch(r"lines\.size < 3 \? 1 == 0 : lines\[1\]\.color_(\w+)", marca)
liga = lambda linhas: f"tt-{pede[1]}" in classes(linhas[1])  # noqa: E731
conferir("a tela reconhece a marca depois de o jogo montar as linhas", pede and liga([vazia, consumiveis.MARCA, titulo]), marca)
conferir("a tela não muda a dica dos outros itens", pede and not liga([vazia, titulo, vazia]) and not liga([titulo, vazia, corpo]), marca)
rcss = re.sub(r"/\*.*?\*/", "", (RAIZ / "launcher/pacote/Data/Interface/RmlUi/themes/fenrir/dica_habilidade.rcss").read_text(encoding="utf-8"), flags=re.S)
regras = [(set(re.findall(r"\.([\w-]+)", s.split(".consumir", 1)[1])), corpo_) for seletores, corpo_ in re.findall(r"([^{}]+)\{([^}]*)\}", rcss)
          for s in seletores.split(",") if ".consumir" in s]


def estilo(linha):
    """O que o rcss dá à linha: vale a regra com mais classes e, no empate, a última."""
    saida = {}
    for _, corpo_ in sorted((r for r in regras if r[0] and r[0] <= classes(linha)), key=lambda r: len(r[0])):
        saida |= dict(re.findall(r"([\w-]+):\s*([^;]+);", corpo_))
    return saida


conferir("a marca não ocupa espaço nem aparece", estilo(consumiveis.MARCA).get("height") == "0px" and "border-top" not in estilo(consumiveis.MARCA), estilo(consumiveis.MARCA))
conferir("o traço aparece", "border-top" in estilo(consumiveis.TRACO) and estilo(consumiveis.TRACO)["height"] == "0px", estilo(consumiveis.TRACO))
conferir("o texto fica claro e à esquerda", estilo(corpo) == {"color": "#dccba6", "text-align": "left"}, estilo(corpo))
for cor in ("white", "yellow"):
    conferir(f"o título que o jogo pinta de {cor} fica dourado e no centro", estilo({**titulo, "color": cor}) == {"color": "#e8b04a", "text-align": "center"}, estilo({**titulo, "color": cor}))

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


CODIGO = {"13-4", "13-5"}  # a dica do Cavalo Negro e a do Corvo Negro são do Main.exe (GIPetManager.cpp) e já mostram os bônus
sem = [k for k, i in itens.items() if "@life" in [x["text"] for x in i.get("description", [])] and k not in textos and k not in CODIGO]
conferir("toda montaria e todo mascote tem descrição e ainda mostra a vida", not sem and all("@life" in [x["text"] for x in itens[k]["description"]] for k in ("13-2", "13-106")), sem)
errados = [k for k in textos if set(itens[k]["tooltipLayoutChanges"]["hide"]) - ids(itens[k].get("tooltipLayout", "default"))]
conferir("só esconde linhas que o molde do item tem (o jogo recusa o arquivo se não tiver)", not errados, errados)
errados = []
for k in textos:
    for nivel in range(16):
        esperado = [t for f, t in textos[k] if f is None or f[0] <= nivel <= f[1]]
        linhas = [x for x in itens[k]["description"] if x.get("after") and aparece(x, nivel)]
        marcas = [m for m in itens[k]["tooltipLayoutChanges"]["add"][-1]["lines"] if aparece(m, nivel)]
        certo = [consumiveis.EM_BRANCO] + esperado if esperado else []
        if [x["text"]["pt"] for x in linhas] != certo or len(marcas) != bool(esperado):
            errados.append((k, nivel))
conferir(f"os {len(textos)} itens mostram um traço e o texto certo em cada nível", not errados, errados[:5])
sys.exit(falhas > 0)
