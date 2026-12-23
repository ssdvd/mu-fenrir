"""Desenha, vistas de cima, as imagens de mapa (TAB e minimapa) dos mapas que não têm uma no cliente.

Uso: python docs/design/gerar-mapas.py <pasta Data do cliente> docs/design/mapas [números de mundo]   (precisa de numpy e Pillow)

Lê o chão, a luz, o relevo, as áreas livres e os objetos 3D de cada mapa e desenha tudo de cima, no mesmo enquadramento
das imagens originais: a linha é a posição X do jogo e a coluna é a posição Y.
"""
import io
import json
import re
import struct
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

MUNDOS = [7, 10, 12, 19, 25, 31, 40, 41, 43, 47, 59, 63, 65, 66, 67, 68, 69, 70, 71, 72, 73, 80]
CASA = 8  # pixels por casa do mapa enquanto desenha: 2048 no total
LADO = 256 * CASA
CHAVE = bytes((0xD1, 0x73, 0x52, 0xF6, 0xD2, 0x9A, 0xCB, 0x27, 0x3E, 0xAF, 0x59, 0x31, 0x37, 0xB3, 0xE7, 0xA2))
PARADO, SEM_CHAO = 4, 8  # bits do .att
# Lugares por onde o jogador passa (portais, NPCs e monstros do servidor): só a área ligada a eles aparece no mapa.
PONTOS = json.loads(Path(__file__).with_name("pontos-mapas.json").read_text())


def abrir_cifrado(dados: bytes) -> bytes:
    d = np.frombuffer(dados, np.uint8)
    chave = np.concatenate(([0x5E], (d[:-1].astype(int) + 0x3D) & 255))
    return ((d ^ np.resize(np.frombuffer(CHAVE, np.uint8), len(d))).astype(int) - chave & 255).astype(np.uint8).tobytes()


class Mundo:
    def __init__(self, data: Path, n: int):
        self.n, self.pasta, self.objetos = n, data / f"World{n}", data / f"Object{n}"
        self.arquivos = {f.name.lower(): f for p in (self.pasta, self.objetos) if p.exists() for f in p.iterdir()}

    def ler(self, nome: str) -> bytes:
        return self.arquivos[nome.lower()].read_bytes()

    @lru_cache(None)
    def imagem(self, nome: str) -> np.ndarray | None:
        """Textura em RGBA. O jogo guarda .jpg como .OZJ (24 bytes na frente) e .tga como .OZT (4 bytes na frente)."""
        base = nome.lower().rsplit(".", 1)[0]
        for fim in ((".ozt", ".ozj") if nome.lower().endswith("tga") else (".ozj", ".ozt")):
            if base + fim in self.arquivos:
                d = self.ler(base + fim)
                if fim == ".ozj":
                    im = Image.open(io.BytesIO(d[24:])).convert("RGBA")
                else:
                    w, h = struct.unpack_from("<HH", d, 16)
                    n = d[20] // 8
                    im = Image.frombytes("RGBA" if n == 4 else "RGB", (w, h), d[22:22 + w * h * n], "raw", "BGRA" if n == 4 else "BGR").convert("RGBA")
                    im = im.transpose(Image.FLIP_TOP_BOTTOM)
                return np.asarray(im)
        return None


def modelo(dados: bytes) -> list[tuple[np.ndarray, np.ndarray, str]]:
    """Malhas do BMD na pose inicial: vértices (triângulos, 3, xyz), coordenadas de textura e nome da textura."""
    d = abrir_cifrado(dados[8:8 + struct.unpack_from("<i", dados, 4)[0]]) if dados[3] == 12 else dados[4:]
    malhas, ossos, acoes = struct.unpack_from("<3h", d, 32)
    p, lidas = 38, []
    for _ in range(malhas):
        nv, nn, nt, ntri, _ = struct.unpack_from("<5h", d, p)
        p += 10
        v = np.frombuffer(d, np.dtype([("osso", "<i2"), ("_", "V2"), ("p", "<f4", 3)]), nv, p)
        p += nv * 16 + nn * 20
        uv = np.frombuffer(d, "<f4", nt * 2, p).reshape(-1, 2)
        p += nt * 8
        t = np.frombuffer(d, np.dtype({"names": ["lados", "v", "t"], "formats": ["i1", ("<i2", 4), ("<i2", 4)], "offsets": [0, 2, 18], "itemsize": 64}), ntri, p)
        p += ntri * 64
        nome = d[p:p + 32].split(b"\0")[0].decode("latin-1")
        p += 32
        lidas.append((v, uv, t, nome))
    chaves = []
    for _ in range(acoes):
        n, = struct.unpack_from("<h", d, p)
        trava = d[p + 2]
        p += 3 + (12 * n if trava and n > 0 else 0)
        chaves.append(n)
    matrizes = []
    for _ in range(ossos):
        vazio, p = d[p], p + 1
        m = np.eye(4)
        if not vazio:
            pai, = struct.unpack_from("<h", d, p + 32)
            p += 34
            for i, n in enumerate(chaves):
                if i == 0 and n > 0:
                    m[:3, 3] = struct.unpack_from("<3f", d, p)
                    m[:3, :3] = girar(struct.unpack_from("<3f", d, p + 12 * n))
                p += 24 * n
            if 0 <= pai < len(matrizes):
                m = matrizes[pai] @ m
        matrizes.append(m)
    matrizes = np.array(matrizes or [np.eye(4)])
    saida = []
    for v, uv, t, nome in lidas:
        if not len(v) or not len(t) or not len(uv):
            continue
        m = matrizes[np.where((v["osso"] >= 0) & (v["osso"] < len(matrizes)), v["osso"], 0)]
        pts = np.einsum("nij,nj->ni", m[:, :3, :3], v["p"]) + m[:, :3, 3]
        quatro = t[t["lados"] == 4]
        iv = np.concatenate((t["v"][:, :3], quatro["v"][:, [0, 2, 3]]))
        it = np.concatenate((t["t"][:, :3], quatro["t"][:, [0, 2, 3]]))
        saida.append((pts[iv.clip(0, len(pts) - 1)], uv[it.clip(0, len(uv) - 1)], nome))
    return saida


def girar(r) -> np.ndarray:
    (sx, sy, sz), (cx, cy, cz) = np.sin(r), np.cos(r)
    return np.array([[cy * cz, sx * sy * cz - cx * sz, cx * sy * cz + sx * sz], [cy * sz, sx * sy * sz + cx * cz, cx * sy * sz - sx * cz], [-sy, sx * cy, cx * cy]])


def pontos(mundo: Mundo, dados: bytes, passo: float) -> tuple[np.ndarray, np.ndarray] | None:
    """Cobre as faces do modelo com pontos coloridos, um a cada `passo` unidades do jogo."""
    ps, cs = [], []
    for tri, uv, nome in modelo(dados):
        tex = mundo.imagem(nome)
        # "_R" é o sufixo dos brilhos e luzes, que o jogo soma por cima da cena.
        if tex is None or re.search(r"_R\.|light|flare|fire|smoke|shadow|glow|effect", nome, re.I):
            continue
        a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
        maior = np.maximum(np.linalg.norm(b - a, axis=1), np.maximum(np.linalg.norm(c - a, axis=1), np.linalg.norm(c - b, axis=1)))
        normal = np.cross(b - a, c - a)
        normal /= np.linalg.norm(normal, axis=1, keepdims=True) + 1e-9
        luz = 0.55 + 0.45 * np.abs(normal @ np.array([0.45, -0.35, 0.82]))
        for n in (1, 2, 4, 8, 16, 32, 64, 128):
            quais = (np.ceil(maior / passo) <= n) & ((np.ceil(maior / passo) > n / 2) | (n == 1)) if n < 128 else np.ceil(maior / passo) > 64
            if not quais.any():
                continue
            i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1))
            i, j = i[i + j <= n] / n, j[i + j <= n] / n
            pesos = np.stack((1 - i - j, i, j), 1)
            p = np.einsum("kv,tvx->tkx", pesos, tri[quais]).reshape(-1, 3)
            q = np.einsum("kv,tvx->tkx", pesos, uv[quais]).reshape(-1, 2)
            h, w = tex.shape[:2]
            cor = tex[(np.nan_to_num(q[:, 1]) % 1 * h).astype(int) % h, (np.nan_to_num(q[:, 0]) % 1 * w).astype(int) % w]
            vale = cor[:, 3] > 100
            ps.append(p[vale])
            cs.append((cor[:, :3] * np.repeat(luz[quais], len(pesos))[:, None])[vale])
    return (np.concatenate(ps), np.concatenate(cs)) if ps else None


def suave(campo: np.ndarray) -> np.ndarray:
    """Amplia um campo de 256 por 256 para o tamanho do desenho, interpolando a partir do canto de cada casa."""
    eixo = np.arange(LADO) / CASA
    i, f = eixo.astype(int), (eixo % 1)
    j = np.minimum(i + 1, 255)
    f = f.reshape(-1, *[1] * (campo.ndim - 1))
    c = campo[i] * (1 - f) + campo[j] * f
    f = f.reshape(1, -1, *[1] * (campo.ndim - 2))
    return c[:, i] * (1 - f) + c[:, j] * f


def alcancavel(livre: np.ndarray, pontos: list) -> np.ndarray:
    visto, fila = np.zeros_like(livre), []
    for x, y in pontos:
        a, b = slice(max(0, y - 2), y + 3), slice(max(0, x - 2), x + 3)
        fila += [(i + a.start, j + b.start) for i, j in zip(*np.nonzero(livre[a, b]))]
    while fila:
        y, x = fila.pop()
        if 0 <= y < 256 and 0 <= x < 256 and livre[y, x] and not visto[y, x]:
            visto[y, x] = True
            fila += [(y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)]
    if not visto.any():  # mapa sem nada no servidor: fica o maior trecho livre
        soltos, maior = livre.copy(), visto
        while soltos.any():
            y, x = np.argwhere(soltos)[0]
            trecho = np.zeros_like(livre)
            fila = [(y, x)]
            while fila:
                y, x = fila.pop()
                if 0 <= y < 256 and 0 <= x < 256 and soltos[y, x]:
                    soltos[y, x], trecho[y, x] = False, True
                    fila += [(y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)]
            maior = max(maior, trecho, key=np.sum)
        visto = maior
    # Buracos pequenos (arquibancadas, blocos, móveis) fazem parte do lugar.
    resto = ~visto
    while resto.any():
        fila, bloco = [tuple(np.argwhere(resto)[0])], []
        resto[fila[0]] = False
        while fila:
            y, x = fila.pop()
            bloco.append((y, x))
            for i, j in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= i < 256 and 0 <= j < 256 and resto[i, j]:
                    resto[i, j] = False
                    fila.append((i, j))
        if len(bloco) < 260:
            visto[tuple(np.array(bloco).T)] = True
    return visto


def terreno(m: Mundo):
    """Tudo em [y][x], como nos arquivos do jogo."""
    mapa = np.frombuffer(abrir_cifrado(m.ler(f"EncTerrain{m.n}.map")), np.uint8)[2:2 + 3 * 65536].reshape(3, 256, 256)
    att = bytearray(abrir_cifrado(m.ler(f"EncTerrain{m.n}.att")))
    att = np.frombuffer(bytes(b ^ (0xFC, 0xCF, 0xAB)[i % 3] for i, b in enumerate(att)), np.uint8)[4:]
    att = att.reshape(256, 256) if len(att) == 65536 else att.reshape(256, 256, 2)[:, :, 0]
    altura = np.frombuffer(m.ler("TerrainHeight.OZB")[-65536:], np.uint8).reshape(256, 256).astype(float) * 1.5
    luz = next((m.imagem(n) for n in ("TerrainLight.jpg", "TerrainLight1.jpg") if m.imagem(n) is not None), None)
    luz = np.full((256, 256, 3), 200.0) if luz is None else np.asarray(Image.fromarray(luz).convert("RGB").resize((256, 256)), float)
    return mapa, att, altura, luz


PISOS = ["TileGrass01", "TileGrass02", "TileGround01", "TileGround02", "TileGround03", "TileWater01", "TileWood01", "TileRock01", "TileRock02", "TileRock03", "TileRock04", "TileRock05", "TileRock06", "TileRock07"] + [f"ExtTile{i:02}" for i in range(1, 17)]


def desenhar(m: Mundo) -> Image.Image:
    (chao, cima, alfa), att, altura, luz = terreno(m)
    # Fora da área em que se anda, o mapa some em uma borda irregular, como nas imagens originais.
    livre = alcancavel((att & (PARADO | SEM_CHAO)) == 0, PONTOS.get(str(m.n), []))
    livre = Image.fromarray((livre * 255).astype(np.uint8))
    agua = (chao == 5) & (alfa < 255) & (np.asarray(livre.filter(ImageFilter.MaxFilter(21))) > 0)
    livre = Image.fromarray(np.maximum(np.asarray(livre), agua * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))
    vizinhanca = np.asarray(livre.filter(ImageFilter.MaxFilter(25))) > 0  # objetos longe daqui não aparecem
    livre = livre.resize((LADO, LADO), Image.BICUBIC)
    ys, xs = np.mgrid[:LADO, :LADO]

    def piso(camada: np.ndarray) -> np.ndarray:
        cor = np.zeros((LADO, LADO, 3))
        casas = camada[ys // CASA, xs // CASA]
        for t in np.unique(camada):
            tex = m.imagem(PISOS[t] + ".jpg") if t < len(PISOS) else None
            if tex is None and t < len(PISOS):
                tex = m.imagem("Alpha" + PISOS[t] + ".tga")
            if tex is None:
                continue
            h, w = tex.shape[:2]
            # Reduz antes de repetir: cada casa cobre 64 pixels da textura e vira 8 aqui.
            pequena = np.asarray(Image.fromarray(tex).convert("RGB").resize((max(1, w * CASA // 64), max(1, h * CASA // 64)), Image.LANCZOS), float)
            onde = casas == t
            cor[onde] = pequena[ys[onde] % pequena.shape[0], xs[onde] % pequena.shape[1]]
        return cor

    a = suave(alfa / 255.0)[..., None]
    cor = piso(chao) * (1 - a) + piso(np.where(cima == 255, chao, cima)) * a
    dy, dx = np.gradient(altura / 100)
    relevo = np.clip(1 + 0.55 * (dx * 0.7 - dy * 0.7), 0.45, 1.5)
    luz = 70 + luz * 0.73  # as sombras do jogo são escuras demais para um mapa
    cor *= suave(luz / 255.0) * suave(relevo)[..., None] * 1.15
    z = suave(altura)

    if f"encterrain{m.n}.obj" in m.arquivos:
        cor, z = objetos(m, cor, z, luz, vizinhanca)

    perto = np.asarray(livre.filter(ImageFilter.GaussianBlur(CASA * 1.6)), float) / 255
    ruido = np.random.default_rng(m.n).random((LADO // 6 + 1, LADO // 6 + 1)) * 255
    ruido = np.asarray(Image.fromarray(ruido.astype(np.uint8)).resize((LADO, LADO), Image.BICUBIC), float) / 255
    opaco = np.clip((perto + (ruido - 0.5) * 0.22 - 0.10) / 0.08, 0, 1)
    borda = np.clip((perto - 0.08) / 0.5, 0, 1)
    sem_chao = suave(((att & SEM_CHAO) != 0).astype(float))
    cor = acabamento(cor, opaco > 0.5) * (0.12 + 0.88 * borda[..., None])
    final = np.dstack((cor.clip(0, 255), opaco * (1 - np.clip(sem_chao * 1.4 - 0.4, 0, 1)) * 255)).astype(np.uint8)
    return Image.fromarray(final.transpose(1, 0, 2)).resize((1024, 1024), Image.LANCZOS)


def acabamento(cor: np.ndarray, visto: np.ndarray) -> np.ndarray:
    """Tons das imagens originais: cores um pouco lavadas, contraste local e brilho médio parecido em todos os mapas."""
    cinza = cor.mean(2, keepdims=True)
    cor = cinza + (cor - cinza) * 0.7
    borrado = np.asarray(Image.fromarray(cor.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5)), float)
    cor = cor + (cor - borrado) * 0.35
    vistos = cinza[visto[..., None] & (cinza > 4)]
    cor = cor * np.clip(64 / (np.median(vistos) if vistos.size else 64), 0.35, 4)
    return np.where(cor > 150, 150 + (cor - 150) * 0.45, cor)  # segura os brancos


def objetos(m: Mundo, cor: np.ndarray, z: np.ndarray, luz: np.ndarray, vizinhanca: np.ndarray):
    d = abrir_cifrado(m.ler(f"EncTerrain{m.n}.obj"))
    tamanho = (30, 32, 33, 45, 46, 54)[d[0]]
    lista: dict[int, list] = {}
    for i in range(struct.unpack_from("<h", d, 2)[0]):
        tipo, *resto = struct.unpack_from("<h7f", d, 4 + i * tamanho)
        x, y = (int(np.clip(v / 100, 0, 255)) for v in resto[:2])
        if vizinhanca[y, x]:
            lista.setdefault(tipo, []).append(resto)
    escala = CASA / 100
    todos_i, todos_z, todos_c = [], [], []
    for tipo, copias in lista.items():
        arquivo = f"object{tipo + 1:02}.bmd"
        if arquivo not in m.arquivos:
            continue
        nuvem = pontos(m, m.ler(arquivo), 11 / max(1, max(c[6] for c in copias)))
        if nuvem is None:
            continue
        for x, y, alto, rx, ry, rz, e in copias:
            p = nuvem[0] * e @ girar(np.radians((rx, ry, rz))).T + (x, y, alto)
            u, v = (p[:, 0] * escala).astype(int), (p[:, 1] * escala).astype(int)
            dentro = (u >= 0) & (v >= 0) & (u < LADO) & (v < LADO)
            u, v = u[dentro], v[dentro]
            todos_i.append((v * LADO + u).astype(np.int32))
            todos_z.append(p[dentro, 2].astype(np.float32))
            todos_c.append((nuvem[1][dentro] * (0.35 + luz[v // CASA, u // CASA] / 255 * 0.8)).clip(0, 255).astype(np.uint8))
    if not todos_i:
        return cor, z
    i, alto, c = np.concatenate(todos_i), np.concatenate(todos_z), np.concatenate(todos_c)
    acima = alto > z.ravel()[i] - 5
    i, alto, c = i[acima], alto[acima], c[acima]
    ordem = np.argsort(alto, kind="stable")  # o mais alto fica por último e vence
    novo, topo = cor.reshape(-1, 3).copy(), z.ravel().copy()
    novo[i[ordem]] = c[ordem]
    topo[i[ordem]] = alto[ordem]
    topo = topo.reshape(LADO, LADO)
    # Sombra curta do que é alto sobre o que está ao lado.
    sombra = np.clip((np.roll(topo, (5, -5), (0, 1)) - topo) / 260, 0, 0.55)
    return novo.reshape(LADO, LADO, 3) * (1 - sombra[..., None]), topo


if __name__ == "__main__":
    data, saida = Path(sys.argv[1]), Path(sys.argv[2])
    saida.mkdir(parents=True, exist_ok=True)
    for n in map(int, sys.argv[3:] or MUNDOS):
        px = np.asarray(desenhar(Mundo(data, n))).copy()
        px[px[..., 3] < 8] = 0
        px[..., :3] &= 0xFC  # cores em passos de 4 comprimem melhor no pacote
        Image.fromarray(px).save(saida / f"World{n}.png", optimize=True)
        print("World", n, flush=True)
