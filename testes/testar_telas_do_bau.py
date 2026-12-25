"""Testa no Main.exe já alterado, sem abrir o jogo (Windows), as abas do baú, o aviso do baú aberto e a abertura do saldo.

Uso: testar_telas_do_bau.py <Main.exe alterado>. Como no testar_contador.py, o Windows carrega o programa sem rodar nada dele, e as funções
do jogo que os blocos chamam são trocadas por outras de mentira, só na memória deste teste.
"""
import ctypes as c
import struct
import sys
from ctypes import wintypes as w
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "launcher"))
from programa import DA_POCAO, Programa  # noqa: E402

arquivo = Path(sys.argv[1]).resolve()
dados = arquivo.read_bytes()
p = Programa(dados)
k, nt = c.WinDLL("kernel32", use_last_error=True), c.WinDLL("ntdll")
k.LoadLibraryExW.restype, k.LoadLibraryExW.argtypes = c.c_void_p, [w.LPCWSTR, w.HANDLE, w.DWORD]
k.VirtualAlloc.restype, k.VirtualAlloc.argtypes = c.c_void_p, [c.c_void_p, c.c_size_t, w.DWORD, w.DWORD]
base = k.LoadLibraryExW(str(arquivo), None, 1)  # DONT_RESOLVE_DLL_REFERENCES
assert base, c.WinError(c.get_last_error())
real = lambda endereco: endereco - p.base + base  # noqa: E731
area = k.VirtualAlloc(None, 8192, 0x3000, 0x40)
u64 = lambda onde: c.c_uint64.from_address(onde)  # noqa: E731
antiga, alinhados, guardadas = w.DWORD(), 0, []
CLIQUE, CASO = 0x1403576D0, 0x14081BBB2


def liberar(onde, tamanho):
    assert k.VirtualProtect(c.c_void_p(onde), tamanho, 0x40, c.byref(antiga))


def trocar(alvo, tipo, funcao):
    """Põe a função de mentira no lugar da original e guarda o rsp da entrada, para conferir o alinhamento da pilha."""
    global alinhados
    falsa = tipo(funcao)
    guardadas.append(falsa)
    codigo = b"\x48\x89\xe0\x48\xa3" + struct.pack("<Q", area + 8 * alinhados) + b"\x48\xb8" + struct.pack("<Q", c.cast(falsa, c.c_void_p).value) + b"\xff\xe0"
    alinhados += 1
    liberar(real(alvo), len(codigo))
    c.memmove(real(alvo), codigo, len(codigo))


def destino(salto):
    return salto + 5 + struct.unpack("<i", c.string_at(salto + 1, 4))[0]


feito = []
P, I, B = c.c_void_p, c.c_int, c.c_bool
trocar(0x14019C290, c.CFUNCTYPE(B, P, P), lambda variante, saida: (c.memmove(saida, variante, 4), True)[1])
trocar(0x140A72980, c.CFUNCTYPE(None, P, P, c.c_wchar_p), lambda jogo, nome, texto: feito.append((jogo, c.wstring_at(nome), texto)))
sistema = c.create_string_buffer(0x400)
bau, comandos, tela = c.create_string_buffer(0x400), c.create_string_buffer(0x400), 0xABC0
trocar(0x140544F10, c.CFUNCTYPE(P), lambda: c.addressof(sistema))
trocar(0x140265080, c.CFUNCTYPE(P, P, c.c_uint64), lambda vista, n: (feito.append(("tela", vista - c.addressof(bau), n)), tela)[1])


def classe(elemento, texto, ligada):
    tamanho, cabem = u64(texto + 16).value, u64(texto + 24).value
    assert cabem == 15 and c.string_at(texto + tamanho, 1) == b"\0"
    feito.append((elemento, c.string_at(texto, tamanho).decode(), ligada))


trocar(0x14158C780, c.CFUNCTYPE(None, P, P, B), classe)
trocar(0x1405488D0, c.CFUNCTYPE(None, P, c.c_uint32), lambda s, janela: feito.append(("abrir", s == c.addressof(sistema), janela)))
linhas = []
trocar(0x14052BB10, c.CFUNCTYPE(P, P, I), lambda janela, n: c.addressof(linhas[n]) if n < len(linhas) else None)
trocar(0x14052C860, c.CFUNCTYPE(None, P, I), lambda janela, n: feito.append(("escolher", janela == c.addressof(comandos), n)))

# Ponte: chama com valores conhecidos nos registradores que toda função tem de preservar e guarda como voltaram.
fixos = (("48bb", "48891d"), ("48be", "488935"), ("48bf", "48893d"), ("48bd", "48892d"), ("49bc", "4c8925"), ("49bd", "4c892d"), ("49be", "4c8935"), ("49bf", "4c893d"))


def ponte(onde, alvo, r14=None):
    codigo = bytearray.fromhex("5356575541544155415641574883ec28")
    for i, (carrega, _) in enumerate(fixos):
        codigo += bytes.fromhex(carrega) + struct.pack("<Q", r14 if r14 and i == 6 else 0xA0A0A0A000 + i)
    codigo += b"\x48\xb8" + struct.pack("<Q", alvo) + b"\xff\xd0"
    for i, (_, guarda) in enumerate(fixos):
        codigo += bytes.fromhex(guarda) + struct.pack("<i", area + 256 + 8 * i - (onde + len(codigo) + 7))
    codigo += bytes.fromhex("4883c428415f415e415d415c5d5f5e5bc3")
    c.memmove(onde, bytes(codigo), len(codigo))
    return onde


def preservou(r14=None):
    assert [u64(area + 256 + 8 * i).value for i in range(8)] == [r14 if r14 and i == 6 else 0xA0A0A0A000 + i for i in range(8)], "registrador mudou"
    assert all(u64(area + 8 * i).value % 16 in (0, 8) and (u64(area + 8 * i).value == 0 or u64(area + 8 * i).value % 16 == 8) for i in range(alinhados)), "pilha desalinhada"


# 1. Abas e botão do saldo, a partir do endereço do clique original.
conexao, heroi = c.create_string_buffer(64), c.create_unicode_buffer("Heroi")
u64(c.addressof(conexao) + 0x10).value = 0x7770
atributos = c.create_string_buffer(64)
for endereco, valor in ((0x14ABF0130, c.addressof(conexao)), (0x14AE30828, c.addressof(heroi) - 0x5E), (0x14AE30810, c.addressof(atributos))):
    liberar(real(endereco), 8)
    u64(real(endereco)).value = valor
trocar(0x140549580, c.CFUNCTYPE(None, P, c.c_uint32), lambda s, janela: feito.append(("original", s == c.addressof(sistema), janela)))
assert c.string_at(real(CLIQUE), 1) == b"\xe9" and destino(real(CLIQUE)) % 16 == 0
chamar = c.CFUNCTYPE(None, P, P, P, P)(ponte(area + 1024, real(CLIQUE)))


def clicar(*argumentos):
    feito.clear()
    lista = c.create_string_buffer(0x28 * max(1, len(argumentos)))
    for i, v in enumerate(argumentos):
        struct.pack_into("<i", lista, 0x28 * i, v)
    vetor = (c.c_uint64 * 2)(c.addressof(lista), c.addressof(lista) + 0x28 * len(argumentos))
    chamar(1, 2, 3, c.addressof(vetor))
    preservou()
    return list(feito)


for n in range(1, 11):
    assert clicar(n) == [(0x7770, "Heroi", f"/bau {n}")], feito
assert clicar(11) == [(0x7770, "Heroi", "/saldo")], feito
assert clicar(12) == [(0x7770, "Heroi", "/organizar bau")], feito
for n in (0, 13, -1, 2**31 - 1, -2**31):
    assert clicar(n) == [], (n, feito)
for expandido in (0, 1):  # sem argumento, o clique original: só abre a parte de baixo de quem tem o baú expandido
    atributos[0x19] = expandido
    assert clicar() == clicar(1, 2) == [("original", True, 9)] * expandido, feito
u64(real(0x14ABF0130)).value = 0
assert clicar(1) == []
print("ok abas: 1 a 10 pedem o baú, 11 pede o saldo, 12 organiza, o resto não faz nada, e o botão de baú expandido continua igual")

# 1b. Inventário: o mesmo clique serve ao inventário expandido, à poção automática e ao botão de organizar.
u64(real(0x14ABF0130)).value = c.addressof(conexao)
mochila = c.create_string_buffer(0x400)
aberta = [False]
u64(c.addressof(sistema) + 0x58).value = c.addressof(mochila)
trocar(DA_POCAO["IsClassSet"][0], c.CFUNCTYPE(B, P, P), lambda elemento, texto: aberta[0])
trocar(DA_POCAO["PlayBuffer"][0], c.CFUNCTYPE(I, I, P, I), lambda som, objeto, repete: 0)
CLIQUE_MOCHILA = 0x140376E90
assert c.string_at(real(CLIQUE_MOCHILA), 1) == b"\xe9" and destino(real(CLIQUE_MOCHILA)) % 16 == 0
chamar = c.CFUNCTYPE(None, P, P, P, P)(ponte(area + 5120, real(CLIQUE_MOCHILA)))
so_isto = lambda: [x for x in feito if x[0] not in ("tela",)]  # noqa: E731
fecha = (tela, "sobre", False)
clicar(101)
assert so_isto() == [fecha, (0x7770, "Heroi", "/organizar")], feito
for n in range(0, 91, 10):
    clicar(n)
    assert so_isto() == [fecha, (0x7770, "Heroi", f"/pocao {n}")], feito
for aberta[0] in (False, True):
    clicar(100)
    assert so_isto() == [(tela, "sobre", not aberta[0])], feito
for n in (91, 99, 102, -1, 2**31 - 1):
    clicar(n)
    assert so_isto() == [fecha], (n, feito)
clicar()
assert so_isto() == [("original", True, 15)], feito
u64(real(0x14ABF0130)).value = 0
clicar(101)
assert so_isto() == [fecha], feito
print("ok inventário: 101 organiza, a poção automática e o inventário expandido continuam iguais")

# 2. Pacote 0x82, a partir do ponto em que ProcessPacket o trata. O fim do caso vira um "ret", só neste teste.
pacote = c.create_string_buffer(16)
liberar(real(CASO), 32)
assert c.string_at(real(CASO), 4).hex() == "498bcee8" and destino(real(CASO) + 3) % 16 == 0 and c.string_at(real(CASO) + 25, 1) == b"\xe9"
c.memmove(real(CASO) + 25, b"\x48\x83\xc4\x28\xc3", 5)
c.memmove(area + 3000, b"\x48\x83\xec\x28\x48\xb8" + struct.pack("<Q", real(CASO)) + b"\xff\xe0", 16)
receber = c.CFUNCTYPE(None)(ponte(area + 2048, area + 3000, c.addressof(pacote)))


def aviso(*corpo):
    feito.clear()
    c.memmove(pacote, bytes((0xC1, 3 + len(corpo), 0x82, *corpo)).ljust(16, b"\x05"), 16)
    receber()
    preservou(c.addressof(pacote))
    return list(feito)


u64(c.addressof(sistema) + 0xA0).value, u64(c.addressof(sistema) + 0x168).value = c.addressof(bau), c.addressof(comandos)
for n in range(1, 11):
    for liberados, expandido in ((2, 0), (n, 1), (10, 0)):
        atributos[0x19] = 7
        esperado = [(tela, "bau-" + chr(96 + i), i == n) for i in range(1, 11)] + [(tela, "tem-" + chr(96 + i), i == liberados) for i in range(1, 11)]
        assert aviso(n, liberados, expandido) == [("tela", 0x58, 0)] + esperado, feito
        assert atributos[0x19] == bytes((expandido,)), "a marca de baú expandido não acompanhou"
atributos[0x19] = 7
assert aviso() == aviso(0) == aviso(6) == aviso(1, 2) == aviso(11, 10, 1) == aviso(15, 1, 1) == aviso(17) == aviso(255, 1, 1) == [] and atributos[0x19] == b"\7", feito
u64(real(0x14AE30810)).value = 0
assert aviso(1, 2, 1) == []  # sem personagem carregado, nada
u64(real(0x14AE30810)).value = c.addressof(atributos)
print("ok aviso: a tela sabe o baú aberto, quantos estão liberados e se este é expandido; o pacote comum continua sem efeito")


def lista(*nomes):
    linhas[:] = [c.create_string_buffer(n.encode("utf-16le").ljust(16, b"\0"), 0x80) for n in nomes]
    u64(c.addressof(comandos) + 0x38).value, u64(c.addressof(comandos) + 0x40).value = 0x10000, 0x10000 + 4 * len(nomes)


ABRIR = ("abrir", True, 0x6E)
lista("/bau", "/reset", "/#saldo")
assert aviso(16) == [ABRIR, ("escolher", True, 2)], feito
for nomes in ((), ("/reset",), ("/#saldo", "/reset"), ("/#saldx",), ("/#sald",), ("/xsaldo",)):
    lista(*nomes)
    assert aviso(16) == [ABRIR], (nomes, feito)  # nunca escolhe outra linha: escolher executaria o comando
u64(c.addressof(sistema) + 0x168).value = u64(c.addressof(sistema) + 0xA0).value = 0
assert aviso(16) == [ABRIR] and aviso(2, 2, 0) == []
print("ok saldo: abre a janela só na linha do saldo e nunca executa outro comando")

# 3. A pilha se desenrola no meio dos dois blocos, na volta de cada chamada.
nt.RtlLookupFunctionEntry.restype, nt.RtlLookupFunctionEntry.argtypes = c.c_void_p, [c.c_uint64, c.c_void_p, c.c_void_p]
nt.RtlVirtualUnwind.argtypes, nt.RtlVirtualUnwind.restype = [w.DWORD, c.c_uint64, c.c_uint64, P, P, P, P, P], P
imagem, bruta, pilha = c.c_uint64(), c.create_string_buffer(1232 + 16), (c.c_uint64 * 64)()
contexto, topo = c.addressof(bruta) + 15 & ~15, c.addressof(pilha) + 15 & ~15
RSP, RIP = 0x98, 0xF8
for inicio, reserva, guardados in ((destino(real(CLIQUE)), 0x38, ()), (destino(real(CASO) + 3), 0x48, (0xB0, 0xA8, 0xA0, 0x90))):
    corpo = c.string_at(inicio, 0x138 if guardados else 0x72)
    voltas = [i + 5 for i in range(len(corpo) - 4) if corpo[i] == 0xE8 and p.secoes[0][1] <= destino(inicio + i) - base < p.secoes[0][1] + p.secoes[0][0]]
    assert len(voltas) == (7 if guardados else 2), voltas
    for ponto in voltas:
        for i in range(len(guardados)):
            u64(topo + reserva + 8 * i).value = 0xD0 + i
        u64(topo + reserva + 8 * len(guardados)).value = real(0x1404570FF)
        funcao = nt.RtlLookupFunctionEntry(inicio + ponto, c.byref(imagem), None)
        assert funcao and imagem.value == base, "função fora da .pdata"
        u64(contexto + RSP).value, u64(contexto + RIP).value = topo, inicio + ponto
        nt.RtlVirtualUnwind(0, base, inicio + ponto, funcao, contexto, c.byref(c.c_void_p()), c.byref(c.c_uint64()), None)
        assert u64(contexto + RIP).value == real(0x1404570FF) and u64(contexto + RSP).value == topo + reserva + 8 * len(guardados) + 8
        assert [u64(contexto + r).value for r in guardados] == [0xD0 + i for i in range(len(guardados))]
print("ok a pilha se desenrola certo na volta das 9 chamadas")
print("TUDO OK")
