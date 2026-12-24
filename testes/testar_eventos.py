"""Testa o código da tecla H no Main.exe alterado, sem abrir o jogo (Windows). Uso: testar_eventos.py <Main.original.exe> <código do MuMain 1.51.0> <pasta temporária>

O Windows carrega o programa como biblioteca, sem rodar nada dele. As funções do jogo que o nosso código chama são trocadas, só na
memória deste teste, por outras de mentira; o resto são os bytes finais, no lugar final.
"""
import ctypes as c
import struct
import sys
from ctypes import wintypes as w
from pathlib import Path

RAIZ = Path(__file__).parent.parent
sys.path.insert(0, str(RAIZ / "launcher"))
import derivar  # noqa: E402
import programa  # noqa: E402

antes = Path(sys.argv[1]).read_bytes()
novo = Path(sys.argv[3]).resolve() / "eventos.exe"
novo.write_bytes(derivar.receita("Main.exe", "Main.exe", antes, programa.trocas(antes, Path(sys.argv[2]) / "src/Localization", RAIZ / "launcher/textos"))[1])
dados = novo.read_bytes()
p = programa.Programa(dados)
k, nt = c.WinDLL("kernel32", use_last_error=True), c.WinDLL("ntdll")
k.LoadLibraryExW.restype, k.LoadLibraryExW.argtypes = c.c_void_p, [w.LPCWSTR, w.HANDLE, w.DWORD]
k.VirtualProtect.argtypes = [c.c_void_p, c.c_size_t, w.DWORD, c.c_void_p]
nt.RtlLookupFunctionEntry.restype, nt.RtlLookupFunctionEntry.argtypes = c.c_void_p, [c.c_uint64, c.c_void_p, c.c_void_p]
base = k.LoadLibraryExW(str(novo), None, 1)
assert base, c.WinError(c.get_last_error())
real = lambda endereco: endereco - p.base + base  # noqa: E731
P, U8 = c.c_void_p, c.c_uint8

desvios = {}
for nome, chamada in (("tecla", 0x14042CA1F), ("abrir", 0x140548DF3), ("lista", 0x14081C023)):
    assert c.string_at(real(chamada), 1) == b"\xe8"
    desvios[nome] = real(chamada) + 5 + struct.unpack("<i", c.string_at(real(chamada) + 1, 4))[0]
    imagem = c.c_uint64()
    assert desvios[nome] % 16 == 0 and base + p.secoes[-1][1] <= desvios[nome] < base + p.secoes[-1][1] + p.secoes[-1][0]
    assert nt.RtlLookupFunctionEntry(desvios[nome] + 0x20, c.byref(imagem), None) and imagem.value == base, "função fora da .pdata"
print("ok os três desvios caem na .fcodigo, e o Windows acha cada função na tabela da pilha")

SISTEMA, JANELA, DOCUMENTO, PAINEL, LUGAR, HEROI = 0x11000, 0x22000, 0x33000, 0x44000, 0x55000, 0x66000
diario, teclas, estado, guardadas, memoria = [], set(), {"visivel": False, "classe": False, "documento": DOCUMENTO, "abre": True, "baus": ()}, [], []
ler = lambda t: (lambda n, cabe: c.string_at(t if cabe < 16 else c.c_uint64.from_address(t).value, n))(c.c_uint64.from_address(t + 16).value, c.c_uint64.from_address(t + 24).value)  # noqa: E731


def falsa(nome, volta, *recebe):
    def por(funcao):
        f = c.CFUNCTYPE(volta, *recebe)(funcao)
        guardadas.append(f)
        lugar, codigo = real(programa.DO_JOGO[nome][0]), b"\x48\xb8" + struct.pack("<Q", c.cast(f, P).value) + b"\xff\xe0"
        assert k.VirtualProtect(lugar, len(codigo), 0x40, c.byref(w.DWORD()))
        c.memmove(lugar, codigo, len(codigo))
        return funcao
    return por


falsa("IsPress", U8, c.c_int)(lambda t: t in teclas)
falsa("GetInstance", P)(lambda: SISTEMA)
falsa("GetWindow", P, P)(lambda s: JANELA if s == SISTEMA else 0)
falsa("GetPlacedDocument", P, P)(lambda j: estado["documento"] if j == JANELA else 0)
falsa("IsVisible", U8, P, c.c_uint)(lambda s, n: n in estado["baus"] or estado["visivel"] and n == 0x6E)
falsa("GetElementById", P, P, P)(lambda d, t: {b"panel": PAINEL, b"eventos": LUGAR}[ler(t)] if d == DOCUMENTO else 0)
falsa("IsClassSet", U8, P, P)(lambda e, t: estado["classe"] and e == PAINEL and ler(t) == b"eventos")
falsa("OpenningProcess", None, P)(lambda j: diario.append(("montou", j)))
falsa("SetInnerRML", None, P, P)(lambda e, t: diario.append(("tela", e, ler(t).decode())))
falsa("PlayBuffer", c.c_int, c.c_int, P, c.c_int)(lambda s, o, r: diario.append(("som", s)) or 0)
falsa("SendPublicChatMessage", None, P, P, P)(lambda con, quem, t: diario.append(("mandou", con, quem, c.wstring_at(t))))


@falsa("Hide", None, P, c.c_uint)
def esconder(_, n):
    diario.append(("fechou", n))
    estado["visivel"] = False


@falsa("Show", None, P, c.c_uint)
def mostrar(_, n):
    diario.append(("abriu", n))
    estado["visivel"] = estado["abre"]
    c.CFUNCTYPE(None, P)(desvios["abrir"])(JANELA)  # o jogo passa pelo nosso desvio aqui


@falsa("SetClass", None, P, P, U8)
def classe(e, t, liga):
    assert e == PAINEL and ler(t) == b"eventos"
    estado["classe"] = bool(liga)


@falsa("Novo", P, c.c_uint64)
def novo_bloco(n):
    memoria.append(c.create_string_buffer(b"\xee" * (n + 16), n + 16))
    memoria[-1].pedido = n
    return c.addressof(memoria[-1])


@falsa("Apagar", None, P)
def apagar(onde):
    m = memoria.pop()
    assert c.addressof(m) == onde and m.raw[m.pedido:] == b"\xee" * 16, "escreveu fora do bloco"


tecla = c.CFUNCTYPE(U8, c.c_int)(desvios["tecla"])
conexao = c.create_string_buffer(32)
c.c_uint64.from_buffer(conexao, 0x10).value = 0x77000
for nome, valor in (("SocketClient", c.addressof(conexao)), ("Hero", HEROI)):
    c.c_uint64.from_address(real(programa.DO_JOGO[nome][0])).value = valor

assert tecla(0x4D) == 0 and not diario
teclas.add(0x4D)
assert tecla(0x4D) == 1 and not diario
teclas.clear(), teclas.add(0x48)
pedido = [("mandou", 0x77000, HEROI + 0x5E, "/eventos"), ("som", 25)]
assert tecla(0x4D) == 0 and diario == pedido, diario
diario.clear()
estado.update(visivel=True, classe=False)  # com a janela da tecla J aberta, troca para os eventos
assert tecla(0x4D) == 0 and diario == pedido, diario
diario.clear()
estado.update(classe=True)
assert tecla(0x4D) == 0 and diario == [("fechou", 0x6E), ("som", 25)], diario
diario.clear()
c.c_uint64.from_address(real(programa.DO_JOGO["SocketClient"][0])).value = 0
assert tecla(0x4D) == 0 and diario == [("som", 25)], diario
for baus in ((8,), (8, 9), (9,)):  # o baú, com e sem a segunda grade: o H não é nosso, com ou sem a janela dos eventos na tela
    for aberta in (False, True):
        diario.clear()
        estado.update(baus=baus, visivel=aberta, classe=aberta)
        assert tecla(0x4D) == 0 and not diario, diario
        teclas.add(0x4D)
        assert tecla(0x4D) == 1 and not diario
        teclas.discard(0x4D)
estado.update(baus=(), visivel=False, classe=False)
print("ok com o baú aberto, com ou sem expansão, a tecla H não abre nem fecha os eventos")
print("ok tecla H: pede os eventos, fecha a janela deles, troca a da tecla J, e a tecla M segue igual")


def texto_largo(destino, t, vivos):
    b = t.encode("utf-16le") + b"\0\0"
    n = len(b) // 2 - 1
    if n > 7:
        vivos.append(c.create_string_buffer(b, len(b)))
        c.c_uint64.from_address(destino).value = c.addressof(vivos[-1])
    else:
        c.memmove(destino, b, len(b))
    c.c_uint64.from_address(destino + 16).value, c.c_uint64.from_address(destino + 24).value = n, max(n, 7)


def chegar(comandos, certo=1, completa=1):
    """Chama a função como se tivesse chegado a última mensagem da lista."""
    vivos, bruto = [], c.create_string_buffer(128 * len(comandos) + 1)
    for i, (comando, descricao) in enumerate(comandos):
        for j, t in enumerate((comando, "x", descricao)):
            texto_largo(c.addressof(bruto) + 128 * i + 32 * j, t, vivos)
    catalogo = (c.c_uint64 * 4)(c.addressof(bruto), c.addressof(bruto) + 128 * len(comandos), 0, len(comandos) | completa << 8)
    falsa("AddFromPacket", U8, P, P, c.c_int)(lambda este, d, t: certo if (este, d, t) == (c.addressof(catalogo), 0x99, 345) else 7)
    return c.CFUNCTYPE(U8, P, P, c.c_int)(desvios["lista"])(c.addressof(catalogo), 0x99, 345)


for comandos, certo, completa in ((([("/reset", "a")]), 1, 1), ([], 1, 1), ([("@eventos", "a")], 0, 1), ([("@eventos", "a")], 1, 0), ([("@evento5", "a")], 1, 1), ([("/ --- A", "a")], 1, 1)):
    diario.clear()
    assert chegar(comandos, certo, completa) == certo and not diario, (comandos, diario)
for partes in (["oi"], ["<b>Invasão</b> às 01:30, ", "ação…", "", "€ fim"], ["é" * 125] * 255, ["…" * 83] * 40):
    diario.clear()
    estado.update(visivel=False, classe=False)
    assert chegar([("@eventos" if i == 0 else "@", t) for i, t in enumerate(partes)]) == 1
    assert diario == [("abriu", 0x6E), ("montou", JANELA), ("tela", LUGAR, "".join(partes))] and estado["classe"] and not memoria, diario
for troca in ({"documento": 0}, {"documento": DOCUMENTO, "abre": False}):
    diario.clear()
    estado.update(visivel=False, classe=False, **troca)
    assert chegar([("@eventos", "a")]) == 1 and not memoria and not estado["classe"] and all(d[0] != "tela" for d in diario)
for baus in ((8,), (8, 9)):  # a resposta chegou depois de abrir o baú
    diario.clear()
    estado.update(visivel=False, classe=False, abre=True, baus=baus)
    assert chegar([("@eventos", "a")]) == 1 and not diario and not memoria and not estado["classe"]
estado.update(abre=True, classe=True, baus=())
mostrar(SISTEMA, 0x6E)
assert not estado["classe"]
print("ok lista: só a marcada abre a janela, com acentos certos até 255 partes; a tecla J abre sempre a janela dela")
print("TUDO OK")
