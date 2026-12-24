"""Arenas de Lorencia, no fosso: duas ilhas de duelo, uma de cada lado da ponte sul, e a arena aberta, encostada na margem de fora.

Muda três arquivos do cliente: o relevo (sobe o chão), o piso e os objetos. Quem libera o passo é o servidor
(publico/jogo/trava/ArenasDeX1.cs), com as mesmas casas de casas_livres(). Os arquivos do mapa têm uma cifra em que cada byte depende
do anterior cifrado; aqui cada trecho termina com um byte que não se vê, escolhido para a cifra voltar a bater com a original.
Assim só saem os trechos nossos, e o resto continua vindo do arquivo que o jogador já tem.
"""
import struct

CHAVE = bytes((0xD1, 0x73, 0x52, 0xF6, 0xD2, 0x9A, 0xCB, 0x27, 0x3E, 0xAF, 0x59, 0x31, 0x37, 0xB3, 0xE7, 0xA2))
LADO = 10  # casas
X = 158
ARENAS = {"azul": 112, "dourada": 133}  # menor Y de cada uma; a ponte fica entre as duas
ABERTA, FUNDO = 146, 14  # menor Y da arena aberta e quantas casas ela tem nele
PORTAO = range(149, 152)  # por onde se entra nela, andando, pela margem
ALTURA = 110  # a mesma da ponte
PEDRA, BORDA = 9, 3  # TileRock03 e TileGround02
MURETA, PONTA, FOGUEIRA, ANJO, GRADE, BANDEIRA = 83, 84, 52, 42, 75, {"azul": 95, "dourada": 72}


def ilhas() -> list[tuple[int, int]]:
    """Menor Y e tamanho em Y de cada ilha. Em X todas têm as mesmas casas."""
    return [(y, LADO) for y in ARENAS.values()] + [(ABERTA, FUNDO)]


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


def piso(cifrado: bytes) -> list[tuple[int, int, bytes]]:
    """Segunda camada de piso e quanto ela cobre a primeira, que continua a água do fosso."""
    trocas, aberto = [], abrir(cifrado)
    camada, mistura = 2 + 65536, 2 + 131072
    for y0, fundo in ilhas():
        for y in range(y0 - 1, y0 + fundo + 1):
            linha = [BORDA if x in (X - 1, X, X + LADO - 1, X + LADO) or y in (y0 - 1, y0, y0 + fundo - 1, y0 + fundo) else PEDRA for x in range(X - 1, X + LADO + 1)]
            # O byte da emenda cai na primeira casa em que esta camada não aparece.
            x = X + LADO + 1
            while any(aberto[mistura + (y + j) * 256 + x + i] for i in (0, 1) for j in (0, 1)):
                linha.append(aberto[camada + y * 256 + x])
                x += 1
            trocas.append(emenda(cifrado, camada + y * 256 + X - 1, linha, range(256)))
        for y in range(y0, y0 + fundo + 1):
            # A casa antes e a borda do fim variam um pouco: ficam no declive e debaixo da mureta.
            trocas.append(emenda(cifrado, mistura + y * 256 + X - 1, [0] + [255] * LADO, range(170, 256), range(90)))
    return sorted(trocas)


def relevo(bmp: bytes) -> list[tuple[int, int, bytes]]:
    base = len(bmp) - 65536
    return [(base + y * 256 + X, LADO + 1, bytes([ALTURA]) * (LADO + 1)) for y0, fundo in ilhas() for y in range(y0, y0 + fundo + 1)]


def pecas() -> list[tuple]:
    """(tipo, x, y, altura em casas, giro, tamanho) de cada objeto."""
    lista = []
    for nome, y0 in ARENAS.items():
        x1, y1 = X + LADO, y0 + LADO
        for i in range(1, LADO, 2):
            lista += [(MURETA, X + i, y0 + .13, 1.65, 0, 1), (MURETA, X + i, y1 - .13, 1.65, 180, 1), (MURETA, X + .13, y0 + i, 1.65, 270, 1), (MURETA, x1 - .13, y0 + i, 1.65, 90, 1)]
        perto, longe = (y1 - .5, y0 + .5) if nome == "azul" else (y0 + .5, y1 - .5)
        for x in (X + .5, x1 - .5):
            lista += [(BANDEIRA[nome], x, perto, 1.65, 90, 1 if nome == "azul" else 1.8), (ANJO, x, longe, 1.65, 0 if nome == "azul" else 180, 1)]
        lista += [(FOGUEIRA, X + LADO / 2, longe, 1.65, 0, 1)]
    # Arena aberta: uma grade levantada na entrada, como as dos portões da cidade, mureta no resto e fogo nos quatro cantos.
    x1, y1 = X + LADO, ABERTA + FUNDO
    for i in range(1, LADO, 2):
        lista += [(MURETA, X + i, ABERTA + .13, 1.65, 0, 1), (MURETA, X + i, y1 - .13, 1.65, 180, 1)]
    for i in range(1, FUNDO, 2):
        lista += [(MURETA, X + .13, ABERTA + i, 1.65, 270, 1)]
    lista += [(PONTA, x1 - .13, y + .5, 1.65, 90, 1) for y in range(ABERTA, y1) if y not in PORTAO]
    lista += [(GRADE, x1, 150.5, 1.65, 90, 1)]
    lista += [(FOGUEIRA, x, y, 1.65, 0, 1) for x in (X + .5, x1 - .5) for y in (ABERTA + .5, y1 - .5)]
    return lista


def objetos(cifrado: bytes) -> list[tuple[int, int, bytes]]:
    aberto = abrir(cifrado)
    quantos, = struct.unpack_from("<h", aberto, 2)
    assert aberto[0] == 0 and len(aberto) == 4 + 30 * quantos, "arenas: o arquivo de objetos de Lorencia mudou de formato"
    novos = b"".join(struct.pack("<h7f", t, x * 100, y * 100, z * 100, 0, 0, giro, tamanho) for t, x, y, z, giro, tamanho in pecas())
    # A emenda da contagem cai no tipo do primeiro objeto, que não pode mudar: segue até o último byte menor da posição dele.
    contagem = struct.pack("<h", quantos + len(pecas()))
    return [emenda(cifrado, 2, [*contagem, *aberto[4:6]], range(256)), (len(cifrado), 0, cifrar(novos, len(cifrado), cifrado[-1]))]


def casas_livres() -> set[tuple[int, int]]:
    """Onde se luta: as ilhas menos os cantos e a fogueira."""
    livres = set()
    for nome, y0 in ARENAS.items():
        longe = y0 if nome == "azul" else y0 + LADO - 1
        tomadas = {(x, y) for x in (X, X + LADO - 1) for y in (y0, y0 + LADO - 1)} | {(X + LADO // 2 - 1, longe), (X + LADO // 2, longe)}
        livres |= {(x, y) for x in range(X, X + LADO) for y in range(y0, y0 + LADO)} - tomadas
    cantos = {(x, y) for x in (X, X + LADO - 1) for y in (ABERTA, ABERTA + FUNDO - 1)}
    return livres | {(x, y) for x in range(X, X + LADO) for y in range(ABERTA, ABERTA + FUNDO)} - cantos
