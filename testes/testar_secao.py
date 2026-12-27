"""Testa a seção .fcodigo com mais blocos que os de hoje, até passar de 512 bytes e de uma página (Windows).

Uso: testar_secao.py <Main.original.exe> <código do MuMain 1.51.0> <pasta temporária>
"""
import ctypes as c
import struct
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).parent.parent
sys.path.insert(0, str(RAIZ / "launcher"))
import derivar  # noqa: E402
import programa  # noqa: E402

original, mumain, pasta = (Path(a).resolve() for a in sys.argv[1:4])
antes = original.read_bytes()
k = c.WinDLL("kernel32", use_last_error=True)
k.LoadLibraryExW.restype, k.LoadLibraryExW.argtypes = c.c_void_p, [c.c_wchar_p, c.c_void_p, c.c_uint32]


def ficticio(numero, tamanho, com_pilha):
    """Um bloco que só devolve o próprio número. Com pilha, reserva 0x28 bytes, como uma função que chama outra."""
    corpo = b"\xb8" + struct.pack("<I", numero)
    corpo = b"\x48\x83\xec\x28" + corpo + b"\x48\x83\xc4\x28\xc3" if com_pilha else corpo + b"\xc3"
    return lambda p, dados, aqui: (corpo.ljust(tamanho, b"\xcc"), [], bytes.fromhex("0104010004420000") if com_pilha else b"")


de_hoje = list(programa.CODIGO_NOVO)
# Só cabe mais um bloco com pilha: a tabela .pdata do programa tem 1 vaga.
for caso, extras in (("250", [(7001, 250, True)]), ("dois", [(7001, 249, False), (7002, 251, True)]), ("pagina", [(7001, 250, True), (7002, 4001, False)])):
    programa.CODIGO_NOVO[:] = de_hoje + [ficticio(*x) for x in extras]
    lista = programa.trocas(antes, mumain / "src/Localization", RAIZ / "launcher/textos")
    depois = derivar.receita("Main.exe", "Main.exe", antes, lista)[1]
    p = programa.Programa(depois)
    (usado, va, bruto, inicio), (textos, va_textos, _, _) = p.secoes[-1], p.secoes[-2]
    assert usado > 512 and bruto == -(-usado // 512) * 512 and inicio + bruto == len(depois), (usado, bruto)
    assert va == va_textos + -(-textos // 4096) * 4096 and p.tamanho_imagem == va + -(-usado // 4096) * 4096
    exe = pasta / f"secao-{caso}.exe"
    exe.write_bytes(depois)
    base = k.LoadLibraryExW(str(exe), None, 1)
    assert base, c.WinError(c.get_last_error())
    onde = depois[inicio:inicio + usado]
    for numero, _, com_pilha in extras:
        i = onde.index(b"\xb8" + struct.pack("<I", numero)) - 4 * com_pilha
        assert i % 16 == 0 and c.CFUNCTYPE(c.c_uint32)(base + va + i)() == numero
    print(f"ok {caso}: {usado} bytes usados, {bruto} no arquivo, imagem {p.tamanho_imagem:#x}, e cada bloco roda em endereço múltiplo de 16")
    r = subprocess.run([sys.executable, str(RAIZ / "testes/testar_contador.py"), str(exe), str(original)], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0 and "TUDO OK" in r.stdout, r.stdout + r.stderr
    print(f"ok {caso}: o contador continua certo com os outros blocos")
print("TUDO OK")
