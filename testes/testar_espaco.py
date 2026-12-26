"""Testa a publicação da área livre da tela sem abrir o jogo (Windows). Uso: testar_espaco.py <Main.original.exe> <código do MuMain 1.51.0> <pasta temporária>

Confere que toda tela que usa essas medidas está na lista de launcher/codigo/espaco.c, e chama a função nova, dentro do programa
corrigido, com uma raiz e telas de mentira: só as quatro telas recebem a medida, e a raiz, só a primeira.
"""
import ctypes as c
import re
import struct
import sys
from pathlib import Path

RAIZ = Path(__file__).parent.parent
sys.path.insert(0, str(RAIZ / "launcher"))
import derivar  # noqa: E402
import programa  # noqa: E402

original, mumain, pasta = (Path(a).resolve() for a in sys.argv[1:4])
TELAS = {"buff_strip", "party_list", "mini_map", "item_endurance"}
MEDIDA = re.compile(r"var\(--(?:world|workspace)-")
do_jogo, do_tema = mumain / "src/bin/Data/Interface/RmlUi", RAIZ / "launcher/pacote/Data/Interface/RmlUi/themes/fenrir"
usam = {f.stem for lugar in (do_jogo, do_jogo / "themes/legacy", do_tema) for f in lugar.iterdir() if f.suffix in (".rcss", ".rml") and MEDIDA.search(f.read_text(encoding="utf-8"))}
assert usam == TELAS, usam
titulos = [re.search(r"<title>(.+?)</title>", (do_jogo / f"{t}.rml").read_text(encoding="utf-8"))[1] for t in sorted(TELAS)]
assert "<title>Mini Map</title>" in (do_tema / "mini_map.rml").read_text(encoding="utf-8")

antes = original.read_bytes()
novo = pasta / "espaco-novo.exe"
novo.write_bytes(derivar.receita("Main.exe", "Main.exe", antes, programa.trocas(antes, mumain / "src/Localization", RAIZ / "launcher/textos"))[1])
k = c.WinDLL("kernel32", use_last_error=True)
k.LoadLibraryExW.restype, k.LoadLibraryExW.argtypes = c.c_void_p, [c.c_wchar_p, c.c_void_p, c.c_uint32]
k.VirtualProtect.argtypes = [c.c_void_p, c.c_size_t, c.c_uint32, c.c_void_p]
base = k.LoadLibraryExW(str(novo), None, 1)
assert base, c.WinError(c.get_last_error())
P, guarda = c.c_void_p, []


def texto(t: str):
    b = t.encode()
    longo = c.create_string_buffer(b)
    guarda.append(longo)
    s = c.create_string_buffer(struct.pack("<QQ", c.addressof(longo), 0) + struct.pack("<QQ", len(b), 31) if len(b) > 15 else b.ljust(16, b"\0") + struct.pack("<QQ", len(b), 15), 32)
    guarda.append(s)
    return c.addressof(s)


telas = {1000 + i: texto(t) for i, t in enumerate([*titulos, "Main Frame", "", "My Inventory", "Mini", "Character Info Window"])}
tem, recebeu = set(), []


def trocar(endereco, volta, argumentos, funcao):
    f = c.CFUNCTYPE(volta, *argumentos)(funcao)
    guarda.append(f)
    onde, velha = endereco - 0x140000000 + base, c.c_uint32()
    assert k.VirtualProtect(onde, 12, 0x40, c.byref(velha))
    c.memmove(onde, b"\x48\xb8" + struct.pack("<Q", c.cast(f, P).value) + b"\xff\xe0", 12)


def por(quem, nome, valor):
    recebeu.append((quem, valor))
    tem.add((quem, nome))
    return 1


enderecos = {n: a for n, (a, _) in programa.DO_ESPACO.items()}
trocar(enderecos["SetProperty"], c.c_ubyte, [P, P, P], por)
trocar(enderecos["GetNumChildren"], c.c_int, [P, c.c_ubyte], lambda raiz, _: len(telas) + 1)
trocar(enderecos["GetChild"], P, [P, c.c_int], lambda raiz, i: list(telas)[i] if i < len(telas) else None)
trocar(enderecos["GetTitle"], P, [P], lambda tela: telas[tela])
trocar(enderecos["GetLocalProperty"], P, [P, P], lambda quem, nome: 1 if (quem, nome) in tem else None)

chamadas = [0x1402C4307, 0x1402C44AB, 0x1402C465B, 0x1402C4812]
alvos = {a + 5 + c.c_int32.from_address(a - 0x140000000 + base + 1).value for a in chamadas}
assert len(alvos) == 1 and enderecos["SetProperty"] not in alvos
publicar = c.CFUNCTYPE(c.c_ubyte, P, P, P)(alvos.pop() - 0x140000000 + base)
nome, quatro = texto("--world-right"), [1000, 1001, 1002, 1003]
assert publicar(7, nome, 11) == 1 and recebeu == [(7, 11)] + [(t, 11) for t in quatro], recebeu
recebeu.clear()
assert publicar(7, nome, 22) == 1 and recebeu == [(t, 22) for t in quatro], recebeu
print("OK: a área livre vai só para", ", ".join(titulos))
