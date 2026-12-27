"""Arenas de Lorencia: três ilhas no fosso. A azul, de duelo, e a dourada ficam uma de cada lado da ponte sul; na dourada se entra andando,
por um portão na muralha, de dentro da cidade. A de treino, com os bonecos, tem chão de terra e a entrada na ponte norte.

Muda três arquivos do cliente: o relevo (sobe o chão), o piso e os objetos. Quem libera o passo é o servidor
(publico/jogo/trava/ArenasDeX1.cs), com as mesmas casas de casas_livres(). Os arquivos do mapa têm uma cifra em que cada byte depende
do anterior cifrado; aqui cada trecho termina com um byte que não se vê, escolhido para a cifra voltar a bater com a original.
Assim só saem os trechos nossos, e o resto continua vindo do arquivo que o jogador já tem.
"""
import struct

CHAVE = bytes((0xD1, 0x73, 0x52, 0xF6, 0xD2, 0x9A, 0xCB, 0x27, 0x3E, 0xAF, 0x59, 0x31, 0x37, 0xB3, 0xE7, 0xA2))
LADO = 10  # casas
ARENAS = {"azul": (158, 112), "dourada": (158, 133), "treino": (138, 152)}  # menor X e menor Y de cada uma
PASSAGEM = [(x, y) for x in range(154, 158) for y in range(133, 137)]  # do pátio da cidade, pela muralha, até a dourada
PASSAGEM += [(x, y) for x in (136, 137) for y in range(154, 158)]  # da ponte norte até a de treino
PONTE = [(x, y) for x, y in PASSAGEM if x in (157, 137)]  # a parte delas que era fosso; o resto já é chão da cidade ou da ponte
ALTURA = 110  # a mesma da ponte
PEDRA, BORDA, TERRA = 9, 3, 2  # TileRock03, TileGround02 e TileGround01
MURETA, PONTA, FOGUEIRA, ANJO, GRADE, TAMBOR, LAMPIAO, BANDEIRA = 83, 84, 52, 42, 75, 58, 90, {"azul": 95, "dourada": 72}


def ilhas() -> set[tuple[int, int]]:
    """As casas das três, sem as passagens."""
    return {(x, y) for x0, y0 in ARENAS.values() for x in range(x0, x0 + LADO) for y in range(y0, y0 + LADO)}


def chao(x: int) -> int:
    """O piso do miolo: terra na de treino, pedra nas outras."""
    return TERRA if x < ARENAS["treino"][0] + LADO else PEDRA


def cantos(casas) -> set[tuple[int, int]]:
    """Os pontos do relevo que seguram essas casas."""
    return {(x + i, y + j) for x, y in casas for i in (0, 1) for j in (0, 1)}


def abrir(cifrado: bytes) -> bytearray:
    k, saida = 0x5E, bytearray()
    for i, c in enumerate(cifrado):
        saida.append((c ^ CHAVE[i % 16]) - k & 255)
        k = c + 0x3D & 255
    return saida


def cifrar(aberto: bytes, inicio: int = 0, anterior: int = 0x21) -> bytes:
    """anterior: o byte cifrado logo antes de `inicio` (0x21 dá a chave do começo do arquivo)."""
    saida = bytearray()
    for i, p in enumerate(aberto, inicio):
        anterior = (p + (anterior + 0x3D & 255) & 255) ^ CHAVE[i % 16]
        saida.append(anterior)
    return bytes(saida)


def emenda(cifrado: bytes, inicio: int, novo: list[int], sobra: range, folga: range = range(1)) -> tuple[int, int, bytes]:
    """Troca `novo` a partir de `inicio` e mais um byte, que tem de cair em `sobra`. `folga` são os valores que o primeiro aceita."""
    fim = inicio + len(novo)
    for primeiro in folga if len(folga) > 1 else (novo[0],):
        trecho = cifrar(bytes([primeiro, *novo[1:]]), inicio, cifrado[inicio - 1])
        ultimo = (cifrado[fim] ^ CHAVE[fim % 16]) - (trecho[-1] + 0x3D) & 255
        if ultimo in sobra:
            return inicio, len(novo) + 1, trecho + cifrado[fim:fim + 1]
    raise SystemExit(f"arenas: não achei emenda para a posição {inicio}")


def linhas(pontos) -> list[tuple[int, int, int]]:
    """(y, menor X, maior X) de cada linha. Cada linha de ilha é um trecho só."""
    por_y = {}
    for x, y in pontos:
        por_y.setdefault(y, set()).add(x)
    assert all(len(xs) == max(xs) - min(xs) + 1 for xs in por_y.values())
    return [(y, min(xs), max(xs)) for y, xs in sorted(por_y.items())]


def piso(cifrado: bytes) -> list[tuple[int, int, bytes]]:
    """Segunda camada de piso e quanto ela cobre a primeira, que continua a água do fosso."""
    trocas, aberto = [], abrir(cifrado)
    camada, mistura = 2 + 65536, 2 + 131072
    ilha = ilhas()
    pedra = ilha | set(PONTE)
    miolo = {(x, y) for x, y in ilha if all((x + i, y + j) in ilha for i in (-1, 0, 1) for j in (-1, 0, 1))}
    volta = {(x + i, y + j) for x, y in pedra for i in (-1, 0, 1) for j in (-1, 0, 1)}
    for y, x0, x1 in linhas(volta):
        linha = [chao(x) if (x, y) in miolo else BORDA for x in range(x0, x1 + 1)]
        # O byte da emenda cai na primeira casa em que esta camada não aparece.
        x = x1 + 1
        while any(aberto[mistura + (y + j) * 256 + x + i] for i in (0, 1) for j in (0, 1)):
            linha.append(aberto[camada + y * 256 + x])
            x += 1
        trocas.append(emenda(cifrado, camada + y * 256 + x0, linha, range(256)))
    for y, x0, x1 in linhas(cantos(pedra)):
        # A casa antes e a borda do fim variam um pouco: ficam no declive e debaixo da mureta.
        trocas.append(emenda(cifrado, mistura + y * 256 + x0 - 1, [0] + [255] * (x1 - x0), range(170, 256), range(90)))
    return sorted(trocas)


def relevo(bmp: bytes) -> list[tuple[int, int, bytes]]:
    base = len(bmp) - 65536
    return [(base + y * 256 + x0, x1 - x0 + 1, bytes([ALTURA]) * (x1 - x0 + 1)) for y, x0, x1 in linhas(cantos(ilhas() | set(PONTE)))]


def pecas() -> list[tuple]:
    """(tipo, x, y, altura em casas, giro, tamanho) de cada objeto."""
    lista = []
    for nome, (x0, y0) in ARENAS.items():
        x1, y1 = x0 + LADO, y0 + LADO
        for i in range(1, LADO, 2):
            lista += [(MURETA, x0 + i, y0 + .13, 1.65, 0, 1), (MURETA, x0 + i, y1 - .13, 1.65, 180, 1), (MURETA, x1 - .13, y0 + i, 1.65, 90, 1)]
        lista += [(PONTA, x0 + .13, y + .5, 1.65, 270, 1) for y in range(y0, y1) if (x0 - 1, y) not in PASSAGEM]
        perto, longe = (y1 - .5, y0 + .5) if nome == "azul" else (y0 + .5, y1 - .5)
        for x in (x0 + .5, x1 - .5):
            if nome == "treino":
                lista += [(LAMPIAO, x, perto, 1.65, 0, 1), (TAMBOR, x, longe, 1.65, 0, 1)]
                continue
            lista += [(BANDEIRA[nome], x, perto, 1.65, 90, 1 if nome == "azul" else 1.8), (ANJO, x, longe, 1.65, 0 if nome == "azul" else 180, 1)]
        if nome != "treino":
            lista += [(FOGUEIRA, x0 + LADO / 2, longe, 1.65, 0, 1)]
    # A passagem da ponte norte, e o que sobrou do parapeito trocado: o lado do parapeito que não é passagem.
    lista += [(PONTA, x, y, 1.65, giro, 1) for x in (136.5, 137.5) for y, giro in ((153.87, 0), (158.13, 180))]
    return lista + [(PONTA, 136.5, y + .5, 1.65, 90, 1) for y in (152, 153, 158)]


# O portão da dourada, igual aos da cidade, entra no lugar de dois pedaços da muralha e de uma tocha; a entrada da de treino, no lugar de metade do
# parapeito da ponte norte: (tipo, x, y) de antes e a peça de agora.
TROCADAS = [
    ((51, 155.8, 135.4), (PONTA, 157.5, 133.13, 1.65, 0, 1)),
    ((78, 155.5, 133.5), (GRADE, 155, 135, 1.65, 90, 1)),
    ((77, 155.5, 136.5), (PONTA, 157.5, 136.87, 1.65, 180, 1)),
    ((80, 136.51, 155.02), (PONTA, 136.5, 151.5, 1.65, 90, 1)),
]


def registro(tipo, x, y, z, giro, tamanho) -> bytes:
    return struct.pack("<h7f", tipo, x * 100, y * 100, z * 100, 0, 0, giro, tamanho)


def objetos(cifrado: bytes) -> list[tuple[int, int, bytes]]:
    aberto = abrir(cifrado)
    quantos, = struct.unpack_from("<h", aberto, 2)
    assert aberto[0] == 0 and len(aberto) == 4 + 30 * quantos, "arenas: o arquivo de objetos de Lorencia mudou de formato"
    novos = b"".join(registro(*p) for p in pecas())
    lidos = [struct.unpack_from("<h2f", aberto, 4 + 30 * i) for i in range(quantos)]
    troca = {}
    for (tipo, x, y), peca in TROCADAS:
        achados = [i for i, o in enumerate(lidos) if o[0] == tipo and abs(o[1] - x * 100) < 10 and abs(o[2] - y * 100) < 10]
        assert len(achados) == 1, f"arenas: a muralha de Lorencia mudou, não achei {tipo} em {x}, {y}"
        troca[achados[0]] = peca
    trechos = []
    for i in sorted(troca):
        if i - 1 in troca:
            continue
        fim = i
        while fim in troca:
            fim += 1
        # O byte da emenda é o menor da posição do objeto seguinte.
        dados = b"".join(registro(*troca[j]) for j in range(i, fim)) + aberto[4 + 30 * fim:6 + 30 * fim]
        trechos.append(emenda(cifrado, 4 + 30 * i, [*dados], range(256)))
    # A emenda da contagem cai no tipo do primeiro objeto, que não pode mudar: segue até o último byte menor da posição dele.
    contagem = struct.pack("<h", quantos + len(pecas()))
    return [emenda(cifrado, 2, [*contagem, *aberto[4:6]], range(256)), *trechos, (len(cifrado), 0, cifrar(novos, len(cifrado), cifrado[-1]))]


def casas_livres() -> set[tuple[int, int]]:
    """Onde se anda: as ilhas menos os cantos e as fogueiras, e as passagens."""
    tomadas = set()
    for nome, (x0, y0) in ARENAS.items():
        longe = y0 if nome == "azul" else y0 + LADO - 1
        tomadas |= {(x, y) for x in (x0, x0 + LADO - 1) for y in (y0, y0 + LADO - 1)}
        if nome != "treino":
            tomadas |= {(x0 + LADO // 2 - 1, longe), (x0 + LADO // 2, longe)}
    return ilhas() - tomadas | set(PASSAGEM)
