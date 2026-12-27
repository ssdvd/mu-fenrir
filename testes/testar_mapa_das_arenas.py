"""Confere, sem abrir o jogo, o mapa de Lorencia com as arenas. Uso: testar_mapa_das_arenas.py <pasta Data/World1 do cliente original>

O cliente recusa o mapa se o tamanho ou o começo mudarem, e a emenda da cifra só pode mexer em bytes que não aparecem.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "launcher"))
import arenas  # noqa: E402
import derivar  # noqa: E402

PASTA = Path(sys.argv[1])


def mudar(nome, funcao):
    antes = (PASTA / nome).read_bytes()
    passos, depois = derivar.receita(nome, nome, antes, funcao(antes))
    nossos = sum(len(p) for p in passos["passos"] if isinstance(p, str))
    print(f"{nome}: {nossos} letras de receita")
    assert nossos < 5000, "a receita levou pedaço do arquivo original"
    return antes, depois


ilha = arenas.ilhas() | set(arenas.PONTE)
cantos = arenas.cantos(ilha)

a, d = mudar("EncTerrain1.map", arenas.piso)
assert arenas.cifrar(arenas.abrir(a)) == a and len(a) == len(d)
a, d = arenas.abrir(a)[2:], arenas.abrir(d)[2:]
em = lambda dados, camada, x, y: dados[camada * 65536 + y * 256 + x]  # noqa: E731
assert a[:65536] == d[:65536], "a primeira camada mudou"
for y in range(255):
    for x in range(255):
        alfas = [em(d, 2, x + i, y + j) for i in (0, 1) for j in (0, 1)]
        if (x, y) in ilha:
            assert min(alfas) >= 170 and em(d, 1, x, y) in (arenas.chao(x), arenas.BORDA), (x, y)
        elif em(a, 1, x, y) != em(d, 1, x, y):
            assert max(alfas) == 0 or em(d, 1, x, y) == arenas.BORDA, f"piso estranho à vista em {x}, {y}"
        if em(a, 2, x, y) != em(d, 2, x, y):
            assert (x, y) in cantos or em(d, 2, x, y) < 90 and (x + 1, y) in cantos, f"mistura de piso mudou longe da ilha, em {x}, {y}"

a, d = mudar("TerrainHeight.OZB", arenas.relevo)
assert {(i % 256, i // 256) for i in range(65536) if a[i - 65536] != d[i - 65536]} <= cantos and all(d[y * 256 + x - 65536] == arenas.ALTURA for x, y in cantos)

a, d = (arenas.abrir(x) for x in mudar("EncTerrain1.obj", arenas.objetos))
ler = lambda dados: [struct.unpack_from("<h7f", dados, 4 + 30 * i) for i in range(struct.unpack_from("<h", dados, 2)[0])]  # noqa: E731
antigos, novos = ler(a), ler(d)
assert len(d) == 4 + 30 * len(novos)
mudados = [i for i, o in enumerate(antigos) if o[0] != novos[i][0] or max(abs(x - y) for x, y in zip(o[1:], novos[i][1:])) > 0.3]
assert [antigos[i][0] for i in mudados] == [80, 51, 78, 77], f"mudou objeto que não devia: {[antigos[i] for i in mudados]}"
assert sum(a != b for a, b in zip(antigos, novos)) <= len(mudados) + 4, "a emenda mexeu em objeto demais"
assert [(o[0], round(o[1]), round(o[2])) for o in novos[len(antigos):]] == [(p[0], round(p[1] * 100), round(p[2] * 100)) for p in arenas.pecas()]
presos = {(int(p[1]), int(p[2])) for p in arenas.pecas() if p[0] not in (arenas.MURETA, arenas.PONTA, arenas.GRADE)}
assert not presos & arenas.casas_livres(), "dá para andar por cima de estátua, bandeira ou fogueira"
print("ok mapa das arenas")
