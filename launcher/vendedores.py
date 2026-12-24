"""Lojas dos NPCs: um arquivo só (textos/vendedores.json) vira o cidades.sql e a prévia das janelas.

Uso: python launcher/vendedores.py [previa <arquivo.png>]    refaz publico/backup/cidades.sql e, se pedido, desenha as lojas.

A janela tem 8 colunas e 15 linhas. Cada item ocupa largura x altura; aqui se escolhe a casa de cada um de forma que nenhuma casa vazia
fique antes do último item. Os sete vendedores de classe não existem no OpenMU nem no cliente: os números 590 a 596 estavam livres, e a
aparência deles entra no Monsters.json (npcs_novos() em gerar-pacote.py).
"""
import json
import sys
from pathlib import Path

AQUI = Path(__file__).parent
SQL = AQUI.parent / "publico/backup/cidades.sql"
LARGURA, ALTURA = 8, 15
# Aparência: classe, passo da evolução, armas, set e o que troca nele.
APARENCIA = {
    590: ("darkKnight", 1, [(0, 11), (6, 13)], 1, {}), 591: ("darkWizard", 1, [(5, 5)], 3, {}), 592: ("fairyElf", 1, [(4, 15), (4, 5)], 14, {}),
    593: ("magicGladiator", 0, [(0, 31)], 15, {"helm": {"part": "MODEL_BODY_HELM+15"}}), 594: ("darkLord", 0, [(2, 10), (6, 7)], 26, {}),
    595: ("summoner", 1, [(5, 16)], 40, {}), 596: ("rageFighter", 0, [(0, 32), (0, 32)], 59, {"gloves": None}),
}
# Onde cada um fica, na ordem 590 a 596, e para que lado olha (2 = y menor, 3 = para a câmera, 4 = x maior).
LUGARES = {
    0: ("Lorencia", [(114, 131), (114, 121), (114, 119), (114, 133), (114, 135), (114, 117), (114, 137)], 4),
    2: ("Devias", [(204, 23), (207, 30), (209, 30), (204, 21), (204, 19), (211, 30), (204, 17)], 0),
    3: ("Noria", [(183, 104), (193, 113), (193, 115), (184, 106), (185, 108), (193, 117), (187, 110)], 4),
    51: ("Elvenland", [(39, 225), (39, 215), (39, 217), (40, 223), (40, 221), (39, 213), (38, 227)], 4),
}


def ler() -> dict:
    return json.loads((AQUI / "textos/vendedores.json").read_text(encoding="utf-8"))


def encaixar(itens: list[str], tamanhos: dict, grade: list[list[int]]) -> list[tuple[int, str]] | None:
    """Preenche sempre a primeira casa livre com o primeiro item da lista que caiba, voltando atrás quando sobra buraco."""
    saida, passos = [], 0

    def tentar(resto: list[str], casa: int) -> bool:
        nonlocal passos
        passos += 1
        if passos > 400_000:
            return False
        if not resto:
            return True
        while casa < LARGURA * ALTURA and grade[casa // LARGURA][casa % LARGURA]:
            casa += 1
        linha, coluna = divmod(casa, LARGURA)
        vistos = set()
        for i, item in enumerate(resto):
            larg, alt, _ = tamanhos[item.split("+")[0]]
            if (larg, alt) in vistos or coluna + larg > LARGURA or linha + alt > ALTURA:
                continue
            vistos.add((larg, alt))
            casas = [(linha + y, coluna + x) for y in range(alt) for x in range(larg)]
            if any(grade[y][x] for y, x in casas):
                continue
            for y, x in casas:
                grade[y][x] = 1
            saida.append((casa, item))
            if tentar(resto[:i] + resto[i + 1:], casa + 1):
                return True
            saida.pop()
            for y, x in casas:
                grade[y][x] = 0
        return False
    return saida if tentar(list(itens), 0) else None


def montar() -> dict[int, list[tuple[int, str]]]:
    dados, prontas = ler(), {}
    tamanhos = dados["tamanhos"]
    for c in dados["classes"]:
        grade = [[0] * LARGURA for _ in range(ALTURA)]
        casas = encaixar(c.get("antes", []), tamanhos, grade)
        topo = max((casa // LARGURA + tamanhos[i.split("+")[0]][1] for casa, i in casas), default=0)
        for n, coluna in enumerate(c["colunas"]):
            linha, x = topo, 2 * n
            for item in coluna:
                larg, alt, _ = tamanhos[item.split("+")[0]]
                if x + larg > 2 * n + 2:
                    linha, x = linha + anterior, 2 * n
                casas.append((linha * LARGURA + x, item))
                for y in range(alt):
                    for dx in range(larg):
                        assert not grade[linha + y][x + dx], (c["npc"], item)
                        grade[linha + y][x + dx] = 1
                x, anterior = x + larg, alt
        resto = encaixar(c.get("depois", []), tamanhos, grade)
        assert resto is not None, f"a loja {c['npc']} não fecha sem buraco"
        prontas[c["npc"]] = casas + resto
    for loja in dados["lojas"]:
        for ordem in (loja["itens"], sorted(loja["itens"], key=lambda i: -tamanhos[i.split("+")[0]][1])):
            casas = encaixar(ordem, tamanhos, [[0] * LARGURA for _ in range(ALTURA)])
            if casas:
                break
        assert casas, f"a loja {loja['npc']} não fecha sem buraco"
        prontas[loja["npc"]] = casas
    for npc, casas in prontas.items():
        conferir(npc, casas, tamanhos)
    return prontas


def conferir(npc: int, casas: list[tuple[int, str]], tamanhos: dict) -> None:
    ocupadas = set()
    for casa, item in casas:
        larg, alt, _ = tamanhos[item.split("+")[0]]
        assert casa % LARGURA + larg <= LARGURA and casa // LARGURA + alt <= ALTURA, (npc, item, "sai da janela")
        novas = {casa + x + LARGURA * y for y in range(alt) for x in range(larg)}
        assert not novas & ocupadas, (npc, item, "em cima de outro")
        ocupadas |= novas
    ultimo = max(casa for casa, _ in casas)
    assert all(c in ocupadas for c in range(ultimo)), (npc, "casa vazia no meio")


def partes(item: str) -> tuple[int, int, int, int | None]:
    codigo, _, resto = item.partition("+")
    grupo, numero = map(int, codigo.split("-"))
    nivel, _, pilha = resto.partition("x")
    pocao = grupo == 14 and numero <= 8
    return grupo, numero, int(nivel), int(pilha) if pilha else 255 if pocao else None


def sql() -> str:
    dados, prontas = ler(), montar()
    novos = {c["npc"]: c for c in dados["classes"]}
    nulo = lambda v: "null" if v is None else str(v)  # noqa: E731
    linhas = [f"({npc}, {casa}, {', '.join(map(nulo, partes(item)))})" for npc, casas in sorted(prontas.items()) for casa, item in sorted(casas)]
    texto = (AQUI / "vendedores.modelo.sql").read_text(encoding="utf-8")
    lugares = [f"({npc}, {mapa}, {x}, {y}, {lado or (2 if y == 30 else 4)})" for mapa, (_, pontos, lado) in LUGARES.items() for npc, (x, y) in zip(novos, pontos)]
    acrescentar = [f"({loja['npc']}, {', '.join(map(nulo, partes(i)))})" for loja in dados["lojas"] for i in loja.get("novos", [])]
    por_linha = lambda t, n: ",\n".join("  " + ", ".join(t[i:i + n]) for i in range(0, len(t), n))  # noqa: E731
    for marca, valor in {"@VENDEDORES@": por_linha([f"({n}, '{c['nome']}')" for n, c in novos.items()], 3), "@LUGARES@": por_linha(lugares, 7),
                         "@NOVOS@": por_linha(acrescentar, 8), "@CASAS@": por_linha(linhas, 8)}.items():
        assert texto.count(marca) == 1, marca
        texto = texto.replace(marca, valor)
    return texto


def monstros() -> str:
    """As entradas dos sete no Monsters.json do cliente, no formato do arquivo."""
    saida = ""
    for c in ler()["classes"]:
        classe, passo, armas, conjunto, trocas = APARENCIA[c["npc"]]
        roupa = {"weapons": [{"group": g, "number": n} for g, n in armas]}
        for i, parte in enumerate(("helm", "armor", "pants", "gloves", "boots")):
            peca = trocas.get(parte, {"group": 7 + i, "number": conjunto})
            if peca:
                roupa[parte] = peca
        entrada = {"name": {"en": c["en"], "pt": c["nome"]}, "kind": "npc", "model": "player", "scale": 1, "repairShop": True, "class": classe, "classStep": passo,
                   "equipment": roupa, "numbers": [{"number": c["npc"], "maps": list(LUGARES)}]}
        saida += "    " + json.dumps(entrada, ensure_ascii=False) + ",\n"
    return saida


def previa(destino: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont
    itens, z = AQUI.parent / "publico/site/app/estatico/itens", 30
    dados, prontas = ler(), montar()
    nomes = {c["npc"]: c["nome"] for c in dados["classes"]} | {x["npc"]: x["quem"] for x in dados["lojas"]}
    letra, miuda, quadros = ImageFont.truetype("C:/Windows/Fonts/palab.ttf", 16), ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 10), []
    for npc, casas in prontas.items():
        im = Image.new("RGB", (LARGURA * z + 16, ALTURA * z + 44), "#15110d")
        p = ImageDraw.Draw(im)
        p.text((im.width / 2, 16), nomes[npc], fill="#ffdc78", font=letra, anchor="mm")
        for c in range(LARGURA * ALTURA):
            x, y = 8 + c % LARGURA * z, 34 + c // LARGURA * z
            p.rectangle((x, y, x + z - 1, y + z - 1), outline="#4a4238", fill="#0c0b0a")
        for casa, item in casas:
            larg, alt, _ = dados["tamanhos"][item.split("+")[0]]
            x, y = 8 + casa % LARGURA * z, 34 + casa // LARGURA * z
            p.rectangle((x, y, x + larg * z - 1, y + alt * z - 1), outline="#5d7470", fill="#1c2c2b")
            arquivo = itens / f"{item.split('+')[0]}.webp"
            if arquivo.exists():
                d = Image.open(arquivo).convert("RGBA")
                d.thumbnail((larg * z - 4, alt * z - 4))
                im.paste(d, (x + (larg * z - d.width) // 2, y + (alt * z - d.height) // 2), d)
            nivel = partes(item)[2]
            if nivel:
                p.text((x + larg * z - 3, y + 2), f"+{nivel}", fill="#ffffff", font=miuda, anchor="ra")
        quadros.append(im)
    por_linha = 7
    folha = Image.new("RGB", (quadros[0].width * por_linha, quadros[0].height * -(-len(quadros) // por_linha)), "#000000")
    for n, im in enumerate(quadros):
        folha.paste(im, (n % por_linha * im.width, n // por_linha * im.height))
    folha.save(destino)


if __name__ == "__main__":
    SQL.write_text(sql(), encoding="utf-8", newline="\n")
    print(f"{SQL.name}: {len(montar())} lojas sem casa vazia no meio")
    if sys.argv[1:2] == ["previa"]:
        previa(Path(sys.argv[2]))
