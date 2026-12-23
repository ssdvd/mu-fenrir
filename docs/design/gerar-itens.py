"""Gera a imagem de cada item do mercado a partir dos modelos 3D do cliente, na posição em que o jogo os mostra no inventário.

Uso, na raiz do repo: python docs/design/gerar-itens.py <pasta Data do cliente> [grupo-numero ...]
Precisa de numpy e Pillow. Grava publico/site/app/estatico/itens/<grupo>-<numero>.webp e itens.json, com o nome de cada item em português.

Lê os modelos (BMD 10 e 12), as texturas (OZJ e OZT) e as tabelas de aparência (Items/Models, Effects) que o cliente usa. Ficam de fora só
os enfeites animados: brilho de nível, faíscas e fumaça. Uma cor que pulsa no jogo aparece na metade do caminho.
"""
import io
import json
import struct
import sys
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image

DADOS = Path(sys.argv[1])
SAIDA = Path(__file__).resolve().parents[2] / "publico/site/app/estatico/itens"
LADO, FATOR = 160, 3  # desenha maior e reduz, para a borda sair lisa
CHAVE = np.array([0xD1, 0x73, 0x52, 0xF6, 0xD2, 0x9A, 0xCB, 0x27, 0x3E, 0xAF, 0x59, 0x31, 0x37, 0xB3, 0xE7, 0xA2], np.uint8)


# Armaduras do Lutador da Fúria: no inventário o jogo usa outro modelo.
SO_NO_INVENTARIO = {"8-59": "Armor_inventory60.bmd", "8-60": "ArmorMale61_inventory.bmd", "8-61": "ArmorMale62_inventory.bmd", "8-73": "ArmorMale74_inven.bmd"}


def ler(caminho):
    return json.loads((DADOS / caminho).read_text("utf-8-sig"))


@lru_cache(None)
def indice():
    """O cliente não liga para maiúsculas no nome dos arquivos; aqui também não."""
    return {p.relative_to(DADOS).as_posix().lower(): p for p in DADOS.rglob("*") if p.suffix.lower() in (".bmd", ".ozj", ".ozt")}


# ---------- modelo ----------
def matriz(graus):
    x, y, z = np.radians(graus)
    rx = np.array([[1, 0, 0], [0, np.cos(x), -np.sin(x)], [0, np.sin(x), np.cos(x)]])
    ry = np.array([[np.cos(y), 0, np.sin(y)], [0, 1, 0], [-np.sin(y), 0, np.cos(y)]])
    rz = np.array([[np.cos(z), -np.sin(z), 0], [np.sin(z), np.cos(z), 0], [0, 0, 1]])
    return rz @ ry @ rx


@lru_cache(16)
def modelo(arquivo):
    b = indice()[arquivo.lower().removeprefix("data/")].read_bytes()
    assert b[:3] == b"BMD" and b[3] in (10, 12), (arquivo, b[:4])
    if b[3] == 12:
        c = np.frombuffer(b, np.uint8, struct.unpack_from("<i", b, 4)[0], 8)
        antes = np.concatenate([[0x5E], c[:-1] + np.uint8(0x3D)]).astype(np.uint8)
        b, p = ((c ^ np.resize(CHAVE, len(c))) - antes).tobytes(), 0
    else:
        p = 4
    malhas, n_ossos, n_acoes = struct.unpack_from("<3h", b, p + 32)
    p += 38
    pecas = []
    for _ in range(malhas):
        nv, nn, nt, ntri, textura = struct.unpack_from("<5h", b, p)
        p += 10
        v = np.frombuffer(b, np.dtype([("osso", "<i2"), ("_", "<i2"), ("p", "<f4", 3)]), nv, p)
        p += nv * 16
        n = np.frombuffer(b, np.dtype([("osso", "<i2"), ("_", "<i2"), ("n", "<f4", 3), ("v", "<i2"), ("__", "<i2")]), nn, p)
        p += nn * 20
        uv = np.frombuffer(b, "<f4", nt * 2, p).reshape(-1, 2)
        p += nt * 8
        tri = np.frombuffer(b, np.dtype([("lados", "i1"), ("_", "i1"), ("v", "<i2", 4), ("n", "<i2", 4), ("t", "<i2", 4), ("resto", "V38")]), ntri, p)
        p += ntri * 64
        nome = b[p:p + 32].split(b"\0")[0].decode("latin1")
        p += 32
        pecas.append((v, n, uv, tri, textura, nome))
    quadros = []
    for _ in range(n_acoes):
        chaves, preso = struct.unpack_from("<h?", b, p)
        p += 3 + (12 * chaves if preso else 0)
        quadros.append(chaves)
    ossos = []
    for _ in range(n_ossos):
        falso = b[p]
        p += 1
        if falso:
            ossos.append((-1, np.zeros(3), np.zeros(3)))
            continue
        pai = struct.unpack_from("<h", b, p + 32)[0]
        p += 34
        pos = giro = np.zeros(3)
        for a, chaves in enumerate(quadros):
            if a == 0 and chaves:
                pos, giro = np.frombuffer(b, "<f4", 3, p), np.frombuffer(b, "<f4", 3, p + 12 * chaves)
            p += 24 * chaves
        ossos.append((pai, pos, np.degrees(giro)))
    return pecas, ossos


def esqueleto(ossos, rotacao):
    raiz, prontos = matriz(rotacao), []
    for pai, pos, giro in ossos:
        r, t = prontos[pai] if 0 <= pai < len(prontos) else (raiz, np.zeros(3))
        prontos.append((r @ matriz(giro), r @ pos + t))
    return prontos or [(raiz, np.zeros(3))]


# ---------- textura ----------
@lru_cache(64)
def textura(nome, pastas):
    base, _, ext = nome.replace("\\", "/").rpartition(".")
    base = base.rsplit("/", 1)[-1]
    for pasta in pastas:
        for tipo in (("ozt", "ozj") if ext.lower() == "tga" else ("ozj", "ozt")):
            achado = indice().get(f"{pasta}/{base}.{tipo}".lower())
            if achado:
                bruto = achado.read_bytes()
                if tipo == "ozj":
                    im = Image.open(io.BytesIO(bruto[24:])).convert("RGBA")
                else:
                    l, a, bits = struct.unpack_from("<2HB", bruto, 16)
                    canais = bits // 8
                    px = np.frombuffer(bruto, np.uint8, l * a * canais, 22).reshape(a, l, canais)[::-1]
                    im = Image.fromarray(np.dstack([px[..., 2::-1], px[..., 3] if canais == 4 else np.full((a, l), 255, np.uint8)]).astype(np.uint8), "RGBA")
                return np.asarray(im, np.float32) / 255
    raise FileNotFoundError(f"{nome} em {pastas}")


def roteiro(nome):
    """As letras depois do _ no nome da textura: R soma luz, H esconde, N nunca soma luz."""
    if "_" not in nome:
        return ""
    letras, i, saida = nome[nome.index("_"):].split(".")[0][:5], 1, ""
    while i < len(letras):
        if letras[i] == "D" and letras[i + 1:i + 2] in ("C", "T"):
            i += 2
            continue
        if letras[i] not in "RHSN":
            return ""
        saida += letras[i]
        i += 1
    return saida


# ---------- aparência ----------
def valor(x, padrao=0.0):
    """Um número da tabela; o que se move no jogo fica no meio do caminho."""
    if x is None:
        return padrao
    if isinstance(x, dict):
        return (x["from"] + x["to"]) / 2 if "from" in x and "to" in x else padrao
    return float(x)


def do_item(x, valores):
    """Troca {"eachItem": chave} pelo valor que o item define."""
    return valores.get(x["eachItem"], x.get("default")) if isinstance(x, dict) and "eachItem" in x else x


def cor(luz):
    if luz is None:
        return np.ones(3)
    if isinstance(luz, dict):
        return cor(luz["tint"]) if "tint" in luz else np.full(3, valor(luz.get("brightness"), 1.0))
    return np.array([valor(c, 1.0) for c in luz])


def vale(quando, escondida):
    if not quando:
        return True
    if "buff" in quando or quando.get("place", "inventory") not in ("inventory", "inventoryAndGround"):
        return False
    if "level" in quando and not quando["level"][0] <= 0 <= quando["level"][1]:
        return False
    return "hiddenMesh" not in quando or quando["hiddenMesh"] == escondida


def camadas(item, pecas, estilos, efeitos):
    """O que desenhar, em ordem: (malha, textura ou None, cor, soma luz?, reflexo?)."""
    brilho, forca, escondida = -1, 1.0, -1
    efeito = efeitos.get(item.get("effect"), {})
    for v in efeito.get("valuesBefore", []):
        if vale(v.get("onlyWhen"), escondida):
            brilho = do_item(v.get("glowMesh", brilho), item.get("effectValues", {}))
            forca = valor(do_item(v.get("glowStrength"), item.get("effectValues", {})), forca)
            escondida = v.get("hiddenMesh", escondida)
    sem_brilho = item.get("noneBlendMeshes", [])

    def malha(i, tex, luz, soma, reflexo, brilho, forca):
        _, _, _, _, indice_textura, nome = pecas[i]
        letras = roteiro(nome)
        if "H" in letras:
            return None
        acesa = "N" not in letras and i not in sem_brilho and (brilho == "all" or brilho == indice_textura or brilho == -2)
        return i, tex, luz * (min(forca, 1.2) if acesa else 1), soma or acesa or "R" in letras, reflexo

    estilo = estilos.get(item.get("renderStyle"))
    if not estilo or estilo["name"] == "helperNpcPlate":
        return [m for i in range(len(pecas)) if i != escondida and (m := malha(i, None, np.ones(3), False, False, brilho, forca))]
    valores, saida = item.get("renderStyleValues", {}), []
    for c in estilo["layers"]:
        if c.get("where") or c["kind"] == "flatColor" or c.get("blend") == "darken" or not vale(c.get("onlyWhen"), escondida):
            continue
        quais = do_item(c.get("meshes"), valores)
        todas = [i for i in range(len(pecas)) if i != escondida]
        if quais is None:
            quais = todas
        elif quais in ("none", "allEvenHidden"):
            quais = [] if quais == "none" else range(len(pecas))
        elif isinstance(quais, dict):
            quais = [i for i in todas if i not in quais["allBut"]]
        b = do_item(c.get("glowMesh", brilho), valores)
        for i in quais:
            if i < len(pecas):
                m = malha(i, do_item(c.get("texture"), valores), cor(do_item(c.get("light"), valores)), c.get("blend") == "glow",
                          c["kind"] == "reflection", -1 if b == "none" else b, valor(do_item(c.get("glowStrength"), valores), forca))
                if m:
                    # "opacity" 0 a 1 só escurece o que soma luz.
                    saida.append(m)
    return saida


# ---------- desenho ----------
def desenhar(item, estilos, efeitos, jogador):
    pecas, ossos = modelo(item["file"])
    rotacao = item.get("inventory", {}).get("rotation", [270, -10, 0])
    base = esqueleto(modelo("Data/Player/player.bmd")[1] if jogador else ossos, rotacao)
    r, t = np.array([m[0] for m in base]), np.array([m[1] for m in base])
    pastas = tuple(item["textureFolders"]) if item.get("textureFolders") else (item["file"].split("/")[1],)
    ordem = camadas(item, pecas, estilos, efeitos)
    if not ordem:
        return None

    pontos, normais = {}, {}
    for i in {o[0] for o in ordem}:
        v, n = pecas[i][0], pecas[i][1]
        ov, on = (np.where((x["osso"] >= 0) & (x["osso"] < len(r)), x["osso"], 0) for x in (v, n))
        pontos[i] = np.einsum("nij,nj->ni", r[ov], v["p"]) + t[ov]
        normais[i] = np.einsum("nij,nj->ni", r[on], n["n"])
    usados = np.concatenate([pontos[i][pecas[i][3]["v"][:, :3].ravel()] for i in pontos if len(pecas[i][3])])
    menor, maior = usados.min(0), usados.max(0)
    lado = LADO * FATOR
    escala = (lado - 4 * FATOR) / max((maior - menor)[:2].max(), 1e-6)
    centro = (menor + maior) / 2

    cor_final, alfa = np.zeros((lado, lado, 3), np.float32), np.zeros((lado, lado), np.float32)
    fundo = np.full((lado, lado), -np.inf, np.float32)
    luz_somada = np.zeros((lado, lado, 3), np.float32)
    for soma in (False, True):  # primeiro o que cobre, depois o que só acende
        for i, tex, luz, acesa, reflexo in ordem:
            if acesa != soma:
                continue
            if tex:
                pasta, _, nome = tex.rpartition("/")
                imagem = textura(nome, (pasta,))
            else:
                try:
                    imagem = textura("Chrome01.jpg", ("Effect",)) if reflexo else textura(pecas[i][5], pastas)
                except FileNotFoundError:  # peça escondida de propósito: o cliente também não acha a textura
                    continue
            alt, larg = imagem.shape[:2]
            tri, uv, n = pecas[i][3], pecas[i][2], normais[i]
            tela = (pontos[i] - centro) * [escala, -escala, escala] + [lado / 2, lado / 2, 0]
            sombra = np.clip(.8 + .3 * n[:, 2] + .12 * n[:, 1] - .08 * n[:, 0], .5, 1.12)
            for f in tri:
                for a, b, c in ((0, 1, 2), (0, 2, 3))[: 2 if f["lados"] == 4 else 1]:
                    p = tela[f["v"][[a, b, c]]]
                    x0, y0 = np.maximum(np.floor(p[:, :2].min(0)).astype(int), 0)
                    x1, y1 = np.minimum(np.ceil(p[:, :2].max(0)).astype(int) + 1, lado)
                    d = (p[1, 0] - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[2, 0] - p[0, 0]) * (p[1, 1] - p[0, 1])
                    if x0 >= x1 or y0 >= y1 or abs(d) < 1e-9:
                        continue
                    gx, gy = np.arange(x0, x1) + .5, (np.arange(y0, y1) + .5)[:, None]
                    w1 = ((gx - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[2, 0] - p[0, 0]) * (gy - p[0, 1])) / d
                    w2 = ((p[1, 0] - p[0, 0]) * (gy - p[0, 1]) - (gx - p[0, 0]) * (p[1, 1] - p[0, 1])) / d
                    w0 = 1 - w1 - w2
                    dentro = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
                    z = w0 * p[0, 2] + w1 * p[1, 2] + w2 * p[2, 2]
                    corte = fundo[y0:y1, x0:x1]
                    dentro &= z >= corte - (1e-2 * escala if soma or tex else 0)
                    if not dentro.any():
                        continue
                    nn = n[f["n"][[a, b, c]]]
                    cantos = np.stack([nn[:, 2] * .5 + .2, nn[:, 1] * .5 + .5], 1) if reflexo else uv[f["t"][[a, b, c]]]
                    u = (w0 * cantos[0, 0] + w1 * cantos[1, 0] + w2 * cantos[2, 0])[dentro]
                    v = (w0 * cantos[0, 1] + w1 * cantos[1, 1] + w2 * cantos[2, 1])[dentro]
                    amostra = imagem[np.floor((v % 1) * alt).astype(int) % alt, np.floor((u % 1) * larg).astype(int) % larg]
                    ys, xs = np.nonzero(dentro)
                    ys, xs = ys + y0, xs + x0
                    s = sombra[f["n"][[a, b, c]]]
                    tom = (w0 * s[0] + w1 * s[1] + w2 * s[2])[dentro][:, None]
                    if soma:
                        luz_somada[ys, xs] += amostra[:, :3] * amostra[:, 3:] * luz
                    else:
                        opaco = amostra[:, 3] > .25
                        ys, xs = ys[opaco], xs[opaco]
                        cor_final[ys, xs] = amostra[opaco, :3] * luz * tom[opaco]
                        alfa[ys, xs] = 1
                        fundo[ys, xs] = z[dentro][opaco]
    # A luz somada fora do corpo vira transparência: sobre o fundo escuro do site dá o mesmo resultado que no jogo.
    total = np.clip(cor_final + luz_somada, 0, 1)
    cobre = np.maximum(alfa, np.clip(luz_somada, 0, 1).max(2))
    if cobre.max() < .1:
        return None
    # Item quase preto some no fundo do site: clareia só o bastante para aparecer.
    claro = np.percentile(total.max(2)[cobre > .5], 95) if (cobre > .5).any() else 1
    total = np.clip(total * max(1, .55 / max(claro, .1)), 0, 1)
    pre = (np.dstack([total, cobre]) * 255).astype(np.uint8)
    # Reduz com a cor já multiplicada pela transparência, senão a borda escurece.
    menor = np.asarray(Image.fromarray(pre, "RGBA").reduce(FATOR), np.float32)
    a = np.maximum(menor[..., 3:], 1)
    return Image.fromarray(np.dstack([np.clip(menor[..., :3] * 255 / a, 0, 255), menor[..., 3]]).astype(np.uint8), "RGBA")


def fazer(tarefa):
    chave, item, jogador = tarefa
    estilos = {x["name"]: x for x in ler("Effects/RenderStyles.json")["looks"]}
    efeitos = {x["name"]: x for x in ler("Effects/Effects.json")["looks"]}
    try:
        im = desenhar(item, estilos, efeitos, jogador)
    except Exception as erro:  # um item estranho não derruba os outros; aparece no resumo
        return chave, f"{type(erro).__name__}: {erro}"
    if im is None:
        return chave, "nada para desenhar"
    im.save(SAIDA / f"{chave}.webp", quality=82, method=6)
    return chave, None


def main():
    pedidos = set(sys.argv[2:])
    comuns = {m["name"]: m for m in ler("Items/Models/SharedModels.json")["models"]}
    tarefas, nomes = [], {}
    for arquivo in sorted((DADOS / "Items/Models").glob("Group*.json")):
        grupo = ler(f"Items/Models/{arquivo.name}")
        itens = {i["number"]: i for i in ler(f"Items/{arquivo.name}")["items"]}
        for m in grupo["models"]:
            chave = f"{grupo['group']}-{m['number']}"
            if m["number"] in itens and (not pedidos or chave in pedidos):
                nome = itens[m["number"]].get("name")  # alguns só têm nome por nível; o site usa o do banco
                nome = nome.get("pt") or nome["en"] if isinstance(nome, dict) else nome
                if nome:
                    nomes[chave] = nome
                item = {**comuns.get(m.get("model"), {}), **m}
                if chave in SO_NO_INVENTARIO:
                    item |= {"file": "Data/Player/" + SO_NO_INVENTARIO[chave], "textureFolders": ["Player"], "renderStyle": None}
                tarefas.append((chave, item, 7 <= grupo["group"] <= 11))
    SAIDA.mkdir(parents=True, exist_ok=True)
    with Pool(4) as p:
        falhas = {c: e for c, e in p.imap_unordered(fazer, tarefas, 8) if e}
    if not pedidos:
        (SAIDA / "itens.json").write_text(json.dumps({c: n for c, n in nomes.items() if c not in falhas}, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"{len(tarefas) - len(falhas)} imagens")
    for c, e in sorted(falhas.items()):
        print("sem imagem:", c, nomes.get(c, ""), e)


if __name__ == "__main__":
    main()
