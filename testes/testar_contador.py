"""Testa o contador de tempo dos ícones no Main.exe já alterado, sem abrir o jogo (Windows). Uso: testar_contador.py <Main.exe alterado> <Main.original.exe>

O Windows carrega o programa como se fosse uma biblioteca, sem rodar nada dele. As quatro funções do jogo que o contador chama são
trocadas, só na memória deste teste, por outras de mentira; o resto são os bytes finais, no lugar final.
"""
import ctypes as c
import struct
import sys
from ctypes import wintypes as w
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "launcher"))
from programa import Programa  # noqa: E402

novo, original = (Path(a).resolve() for a in sys.argv[1:3])
dados, antes = novo.read_bytes(), original.read_bytes()
p, o = Programa(dados), Programa(antes)

# 1. Cabeçalho e seções.
assert p.n_secoes == o.n_secoes + 2 and p.tabela + 40 * p.n_secoes <= p.cabecalho
nomes = [dados[p.tabela + 40 * i:][:8].rstrip(b"\0").decode() for i in range(p.n_secoes)]
acessos = [struct.unpack_from("<I", dados, p.tabela + 40 * i + 36)[0] for i in range(p.n_secoes)]
assert nomes[-2:] == [".fenrir", ".fcodigo"] and acessos[-2:] == [0x40000040, 0x60000020], (nomes, acessos)
fim_mem, fim_arq = 0, 0
for virtual, va, bruto, inicio in p.secoes:
    assert va % p.alinha_mem == 0 and va >= fim_mem and inicio % p.alinha_arq == 0 and bruto % p.alinha_arq == 0 and inicio >= fim_arq
    fim_mem, fim_arq = va + max(virtual, bruto), inicio + bruto
assert fim_arq == len(dados) and p.tamanho_imagem == -(-(p.secoes[-1][1] + p.secoes[-1][0]) // p.alinha_mem) * p.alinha_mem
print(f"ok seções: {', '.join(nomes)}; .fcodigo tem {p.secoes[-1][0]} bytes usados de {p.secoes[-1][2]}")

# 2. O Windows aceita o programa e protege a seção como leitura e execução.
k, nt = c.WinDLL("kernel32", use_last_error=True), c.WinDLL("ntdll")
k.LoadLibraryExW.restype, k.LoadLibraryExW.argtypes = c.c_void_p, [w.LPCWSTR, w.HANDLE, w.DWORD]
base = k.LoadLibraryExW(str(novo), None, 1)  # DONT_RESOLVE_DLL_REFERENCES
assert base, c.WinError(c.get_last_error())
real = lambda endereco: endereco - p.base + base  # noqa: E731


class Memoria(c.Structure):
    _fields_ = [("base", c.c_void_p), ("dona", c.c_void_p), ("acesso0", w.DWORD), ("parte", w.WORD), ("tamanho", c.c_size_t),
                ("estado", w.DWORD), ("acesso", w.DWORD), ("tipo", w.DWORD)]


m = Memoria()
aqui = base + p.secoes[-1][1]
assert k.VirtualQuery(c.c_void_p(aqui), c.byref(m), c.sizeof(m)) and m.acesso == 0x20, hex(m.acesso)
chamada = real(0x1404570FA)
assert c.string_at(chamada, 1) == b"\xe8" and chamada + 5 + struct.unpack("<i", c.string_at(chamada + 1, 4))[0] == aqui and aqui % 16 == 0
print(f"ok o Windows carrega o programa (base {base:#x}), .fcodigo só lê e executa, e o desvio cai na função")

# 3. Desenrolar a pilha: o Windows acha a função na tabela e devolve os registradores de quem chamou.
nt.RtlLookupFunctionEntry.restype, nt.RtlLookupFunctionEntry.argtypes = c.c_void_p, [c.c_uint64, c.c_void_p, c.c_void_p]
nt.RtlVirtualUnwind.argtypes = [w.DWORD, c.c_uint64, c.c_uint64, c.c_void_p, c.c_void_p, c.c_void_p, c.c_void_p, c.c_void_p]
nt.RtlVirtualUnwind.restype = c.c_void_p
imagem, bruta = c.c_uint64(), c.create_string_buffer(1232 + 16)
contexto = c.addressof(bruta) + 15 & ~15
RBX, RSP, RSI, RDI, RIP = 0x90, 0x98, 0xA8, 0xB0, 0xF8
pilha = (c.c_uint64 * 64)()
topo = c.addressof(pilha) + 15 & ~15
for i, v in enumerate((0xD1, 0x51, 0xB1, real(0x1404570FF))):  # rdi, rsi, rbx e o endereço de volta
    c.c_uint64.from_address(topo + 0x70 + 8 * i).value = v
for ponto in (0x0C, 0x40, 0xB7, 0xFC):
    funcao = nt.RtlLookupFunctionEntry(aqui + ponto, c.byref(imagem), None)
    assert funcao and imagem.value == base, "função fora da .pdata"
    c.c_uint64.from_address(contexto + RSP).value, c.c_uint64.from_address(contexto + RIP).value = topo, aqui + ponto
    nt.RtlVirtualUnwind(0, base, aqui + ponto, funcao, contexto, c.byref(c.c_void_p()), c.byref(c.c_uint64()), None)
    volta = [c.c_uint64.from_address(contexto + r).value for r in (RDI, RSI, RBX, RIP, RSP)]
    assert volta == [0xD1, 0x51, 0xB1, real(0x1404570FF), topo + 0x90], [hex(v) for v in volta]
print("ok a pilha se desenrola certo no meio da função")

# 4. Roda a função com vários tempos. Confere texto, alinhamento da pilha e registradores preservados.
saida, pedidos, falta = bytearray(), [], None
k.VirtualAlloc.restype, k.VirtualAlloc.argtypes = c.c_void_p, [c.c_void_p, c.c_size_t, w.DWORD, w.DWORD]
area = k.VirtualAlloc(None, 4096, 0x3000, 0x40)
RET, CONTROLE = 0x1234500, 0x7654300


@c.CFUNCTYPE(c.c_void_p, c.c_void_p, c.c_uint32)
def icone(ret, efeito):
    pedidos.append(("icone", ret, efeito))
    saida[:] = b"image(atlas1-%d)" % (efeito - 1)
    return ret


@c.CFUNCTYPE(c.c_void_p)
def controle():
    return CONTROLE


@c.CFUNCTYPE(c.c_void_p, c.c_void_p, c.c_void_p, c.c_uint32)
def restante(este, opcional, efeito):
    pedidos.append(("falta", este, efeito))
    c.memset(opcional, 0xEE, 16)  # sujeira: a original só escreve o número quando há tempo
    c.c_uint8.from_address(opcional + 8).value = falta is not None
    if falta is not None:
        c.c_uint64.from_address(opcional).value = falta
    return opcional


@c.CFUNCTYPE(c.c_void_p, c.c_void_p, c.c_void_p, c.c_size_t)
def juntar(ret, texto, tamanho):
    pedidos.append(("juntar", ret, 0))
    saida.extend(c.string_at(texto, tamanho))
    return ret


antiga = w.DWORD()
for i, (alvo, falsa) in enumerate(((0x1404553D0, icone), (0x140E09D00, controle), (0x140994300, restante), (0x1400F14D0, juntar))):
    # Guarda o rsp da entrada, para conferir o alinhamento, e segue para a função de mentira.
    codigo = b"\x48\x89\xe0\x48\xa3" + struct.pack("<Q", area + 8 * i) + b"\x48\xb8" + struct.pack("<Q", c.cast(falsa, c.c_void_p).value) + b"\xff\xe0"
    assert k.VirtualProtect(c.c_void_p(real(alvo)), len(codigo), 0x40, c.byref(antiga))
    c.memmove(real(alvo), codigo, len(codigo))
# Ponte: põe valores conhecidos nos registradores que a função tem de preservar, chama e guarda como voltaram.
fixos = (("48bb", "48891d"), ("48be", "488935"), ("48bf", "48893d"), ("48bd", "48892d"),
         ("49bc", "4c8925"), ("49bd", "4c892d"), ("49be", "4c8935"), ("49bf", "4c893d"))
ponte = bytearray.fromhex("53565755415441554156415748 83ec28".replace(" ", ""))
for i, (carrega, _) in enumerate(fixos):
    ponte += bytes.fromhex(carrega) + struct.pack("<Q", 0xA0A0A0A000 + i)
ponte += b"\x48\xb8" + struct.pack("<Q", aqui) + b"\xff\xd0"
for i, (_, guarda) in enumerate(fixos):
    ponte += bytes.fromhex(guarda) + struct.pack("<i", 64 + 8 * i - (1024 + len(ponte) + 7))
ponte += bytes.fromhex("4883c428415f415e415d415c5d5f5e5bc3")
c.memmove(area + 1024, bytes(ponte), len(ponte))
chamar = c.CFUNCTYPE(c.c_void_p, c.c_void_p, c.c_uint32)(area + 1024)


def tempo(segundos):
    h, m, s = segundos // 3600, segundos // 60 % 60, segundos % 60
    return f"{h}h<br/>{m:02}:{s:02}" if h else f"{m}:{s:02}"


DIAS_24 = (2**31 - 1) // 1000  # o máximo que o OpenMU 0.10.1 aceita em um efeito
casos = [None, 0, 1, 999, 1000, 1001, 7001, 8000, 52000, 59999, 60000, 187000, 760000, 3599000, 3599001, 3600000, 3930000, 86399000, DIAS_24 * 1000, 2**31 - 1]
casos += [s * 1000 for s in range(1, 90000, 37)] + [(2**32 - 1) * 1000]  # e o máximo que cabe no pacote
for falta in casos:
    pedidos.clear()
    assert chamar(RET, 56) == RET
    fim = b'"></i>'
    if falta:
        t = tempo(-(-falta // 1000))
        fim += b'<b class="n%s">%s</b>' % (b"h" if "h" in t else bytes([48 + len(t)]), t.encode())
    assert bytes(saida) == b"image(atlas1-55)" + fim, (falta, bytes(saida))
    assert pedidos == [("icone", RET, 56), ("falta", CONTROLE, 56), ("juntar", RET, 0)], pedidos
    assert all(c.c_uint64.from_address(area + 8 * i).value % 16 == 8 for i in range(4)), "pilha desalinhada"
    assert [c.c_uint64.from_address(area + 64 + 8 * i).value for i in range(8)] == [0xA0A0A0A000 + i for i in range(8)], "registrador mudou"
print(f"ok {len(casos)} tempos: de 0:01 a {tempo(DIAS_24)}, sem tempo não mostra nada, pilha alinhada e registradores preservados")

# 5. Fora do que já mudava, só o esperado mudou.
mudou = [i for i in range(0, len(antes), 16) if antes[i:i + 16] != dados[i:i + 16]]
casa = p.posicao(0x1404570FA)
do_texto = [i for i in mudou if casa - 0x2000 <= i <= casa + 0x2000]
assert do_texto == [casa & ~15] or do_texto == [casa & ~15, (casa & ~15) + 16], [hex(p.endereco(i)) for i in do_texto]
print("TUDO OK")
