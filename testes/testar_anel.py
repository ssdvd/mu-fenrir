"""Testa, sem abrir o jogo, que a textura do círculo de subir de nível fica fora do filtro dos gráficos melhorados (Windows).

Uso: testar_anel.py <Main.original.exe> <código do MuMain 1.51.0> <pasta de um cliente> <pasta temporária>

O Windows carrega o programa já alterado como biblioteca, sem rodar nada dele, e o teste chama a função do jogo que decide o filtro.
"""
import ctypes as c
import struct
import sys
from pathlib import Path

RAIZ = Path(__file__).parent.parent
sys.path.insert(0, str(RAIZ / "launcher"))
import derivar  # noqa: E402
import programa  # noqa: E402

original, mumain, cliente, pasta = (Path(a).resolve() for a in sys.argv[1:5])
antes = original.read_bytes()
depois = derivar.receita("Main.exe", "Main.exe", antes, programa.trocas(antes, mumain / "src/Localization", RAIZ / "launcher/textos"))[1]
exe = pasta / "anel.exe"
exe.write_bytes(depois)
k = c.WinDLL("kernel32", use_last_error=True)
k.LoadLibraryExW.restype, k.LoadLibraryExW.argtypes = c.c_void_p, [c.c_wchar_p, c.c_void_p, c.c_uint32]


class Visao(c.Structure):  # std::wstring_view, que o programa recebe por endereço
    _fields_ = [("texto", c.c_wchar_p), ("tamanho", c.c_size_t)]


def abrir(caminho: Path):
    base = k.LoadLibraryExW(str(caminho), None, 1)  # DONT_RESOLVE_DLL_REFERENCES
    assert base, c.WinError(c.get_last_error())
    real = lambda endereco: endereco - 0x140000000 + base  # noqa: E731
    funcao = c.CFUNCTYPE(c.c_bool, c.POINTER(Visao))(real(0x1405F0B80))  # Render::Textures::IsWorldTexturePath
    carga = real(0x1409AEB8A)  # LoadBitmap(L"Effect\\Magic_Ground2.jpg", ...)
    nome = c.wstring_at(carga + 7 + struct.unpack("<i", c.string_at(carga + 3, 4))[0])
    return nome, lambda t: funcao(c.byref(Visao(t, len(t))))


for programa_, esperado, filtro in ((original, "Effect\\Magic_Ground2.jpg", True), (exe, ".\\Effect\\Magic_Ground2.jpg", False)):
    nome, filtrada = abrir(programa_)
    assert nome == esperado, nome
    assert filtrada("Data\\" + nome) is filtro
    assert filtrada("Data\\Effect\\Shiny01.jpg") and filtrada("Data\\Player\\a.jpg") and not filtrada("Data\\Interface\\a.jpg")
    arquivo = cliente / ("Data\\" + nome.replace(".jpg", ".OZJ"))
    assert arquivo.read_bytes() and str(cliente / "Data" / nome).endswith("Magic_Ground2.jpg")
    with open(f"{cliente}\\Data\\{nome[:-4]}.OZJ", "rb") as f:  # o caminho como o jogo o escreve, com o ".\" no meio
        assert f.read() == (cliente / "Data/Effect/Magic_Ground2.OZJ").read_bytes()
    print(f"ok {programa_.name}: carrega {nome}, filtro {'ligado' if filtro else 'desligado'}; as outras texturas não mudam")
print("TUDO OK")
