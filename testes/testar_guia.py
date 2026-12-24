"""Testa o guia (tecla F1) sem abrir o jogo (Windows). Uso: testar_guia.py <Main.original.exe> <código do MuMain 1.51.0> <pasta temporária>

1. A tela: XML certo, uma página por aba, todo desenho e toda cor existem, texto sem travessão nem comando de equipe.
2. O programa: roda a função original da janela no Main.exe alterado, com as funções que ela chama trocadas por outras de mentira.
"""
import ctypes as c
import json
import re
import struct
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from ctypes import wintypes as w
from pathlib import Path

RAIZ = Path(__file__).parent.parent
sys.path.insert(0, str(RAIZ / "launcher"))
import ajuda  # noqa: E402
import derivar  # noqa: E402
import programa  # noqa: E402

arvore, estilo = ET.fromstring(ajuda.tela()), ajuda.estilo()
conjuntos = list(arvore.iter("tabset"))
for t in conjuntos:
    assert len(t.findall("tab")) == len(t.findall("panel")) > 1 and {f.tag for f in t} == {"tab", "panel"}
assert len(conjuntos[0].findall("tab")) == 18
classes = {x for e in arvore.iter() for x in e.get("class", "").split()} - {"stage", "sharp-text", "sharp-right", "dentro"}
sem_estilo = {x for x in classes if not re.search(rf"\.{re.escape(x)}[\s,:{{]", estilo)}
assert not sem_estilo, sem_estilo
assert set(re.findall(r"decorator: image\(([\w-]+)\)", estilo)) == set(re.findall(r"([\w-]+): \d+px \d+px \d+px \d+px;", estilo))
assert estilo.count("{") == estilo.count("}")
escrito = "\n".join("".join(e.itertext()) for e in arvore.iter("span"))
assert not re.search(r"[—–*<>]|�", escrito), re.findall(r".*[—–*<>].*", escrito)
equipe = set(re.findall(r'"(/\w+)"', (RAIZ / "publico/jogo/trava/Painel.cs").read_text(encoding="utf-8").split("Grupos =")[1].split("];")[0])) | {"/fase"}
assert not equipe & set(re.findall(r"/\w+", escrito)), equipe & set(re.findall(r"/\w+", escrito))
pacote = ajuda.arquivos()
for imagem in re.findall(r'src: "\.\./\.\./\.\./(guia_\w+)\.(tga|jpg)"', estilo):
    assert f"Data/Interface/{imagem[0]}.{'OZT' if imagem[1] == 'tga' else 'OZJ'}" in pacote, imagem
# Os spots do guia são os do servidor, menos os marcados "fora do guia".
sql = (RAIZ / "publico/backup/spots.sql").read_text(encoding="utf-8")
todos = re.findall(r"^\s+\((\d+), (\d+), (\d+), (\d+), (\d+)\)(.*)$", sql, re.M)
assert [s[:5] for s in ajuda.dados["spots"]] == [list(map(int, x[:5])) for x in todos if "fora do guia" not in x[5]], "spots mudaram: rode launcher/extrair-ajuda.py"
assert {x[0] for x in todos if "fora do guia" in x[5]} >= {str(s[0]) for s in ajuda.dados["spots"]}, "todo mapa com spot tem algum para descobrir"
por_chegada = Counter((s[0], s[5]) for s in ajuda.dados["spots"] if s[5])
assert len(por_chegada) == 31 and min(por_chegada.values()) >= 4, f"chegada com menos de quatro spots no guia: {por_chegada}"
# Spot forte não fica perto de spot fraco: a 14 casas ou menos, no máximo 15% de nível a mais (ou 6 níveis, nos mapas iniciais).
nivel = {n: m["nivel"] for n, m in ajuda.monstros.items()}
lista = [tuple(map(int, x[:4])) for x in todos]
perigo = [(a, b) for a in lista for b in lista if a[0] == b[0] and max(abs(a[2] - b[2]), abs(a[3] - b[3])) <= 14 and nivel[b[1]] > nivel[a[1]] + max(6, nivel[a[1]] * .15)]
assert not perigo, f"spot forte perto de spot fraco: {perigo[:5]}"
espera = int(re.search(r"\"RespawnDelay\" = '(\d+) seconds'", sql)[1])
assert espera > 1 and f"voltam em {espera} segundos" in escrito, "o tempo de renascimento do guia não é o do servidor"
# E as chances e os limites que o texto cita, também.
fases = json.loads((RAIZ / "publico/backup/fases.json").read_text(encoding="utf-8"))
assert fases["joias-dos-monstros"]["chance-por-morte"] == 0.005 and [i.split()[0] for i in fases["joias-dos-monstros"]["itens"]] == [j for j, _ in ajuda.JOIAS]
assert fases["limite-de-opcoes-excelentes"] == {"itens": 2, "aneis-e-pendentes": 3}
assert {d["item"].split()[0]: d["chance"] for d in fases["drops-por-mapa"]} == {"14-41": 0.002, "13-38": 0.001}
preparo = (RAIZ / "publico/backup/preparo.sql").read_text(encoding="utf-8")
assert re.findall(r'"PointsGranted": (\d+)', preparo) == ["200", "250", "300", "400", "470"] and '"ResetLimit": 500, "RequiredLevel": 400, "LevelAfterReset": 10' in preparo
print(f"ok tela: {sum(len(t.findall('panel')) for t in conjuntos) - len(conjuntos) + 1} páginas, {len(pacote)} arquivos")

antes = Path(sys.argv[1]).read_bytes()
novo = Path(sys.argv[3]).resolve() / "guia.exe"
novo.write_bytes(derivar.receita("Main.exe", "Main.exe", antes, programa.trocas(antes, Path(sys.argv[2]) / "src/Localization", RAIZ / "launcher/textos"))[1])
p = programa.Programa(novo.read_bytes())
k, nt = c.WinDLL("kernel32", use_last_error=True), c.WinDLL("ntdll")
k.LoadLibraryExW.restype, k.LoadLibraryExW.argtypes = c.c_void_p, [w.LPCWSTR, w.HANDLE, w.DWORD]
k.VirtualProtect.argtypes = [c.c_void_p, c.c_size_t, w.DWORD, c.c_void_p]
nt.RtlLookupFunctionEntry.restype, nt.RtlLookupFunctionEntry.argtypes = c.c_void_p, [c.c_uint64, c.c_void_p, c.c_void_p]
base = k.LoadLibraryExW(str(novo), None, 1)
assert base, c.WinError(c.get_last_error())
P, U8 = c.c_void_p, c.c_uint8
SISTEMA, DOCUMENTO, X = 0x11000, 0x33000, 0x44000
diario, teclas, estado, guardadas = [], set(), {"visivel": True, "documento": DOCUMENTO, "x": X, "apertado": False}, []
ler = lambda t: c.string_at(t, c.c_uint64.from_address(t + 16).value)  # noqa: E731
janela = c.create_string_buffer(0x100)
JANELA = c.addressof(janela)

fechar = base + 0x4E9D66 + 5 + struct.unpack("<i", c.string_at(base + 0x4E9D67, 4))[0]
imagem = c.c_uint64()
assert fechar % 16 == 0 and base + p.secoes[-1][1] <= fechar < base + p.secoes[-1][1] + p.secoes[-1][0]
assert nt.RtlLookupFunctionEntry(fechar + 0x20, c.byref(imagem), None) and imagem.value == base, "função fora da .pdata"


def falsa(endereco, volta, *recebe):
    def por(funcao):
        f = c.CFUNCTYPE(volta, *recebe)(funcao)
        guardadas.append(f)
        lugar, codigo = endereco - p.base + base, b"\x48\xb8" + struct.pack("<Q", c.cast(f, P).value) + b"\xff\xe0"
        assert k.VirtualProtect(lugar, len(codigo), 0x40, c.byref(w.DWORD()))
        c.memmove(lugar, codigo, len(codigo))
    return por


de = {**programa.DO_JOGO, **programa.DO_GUIA}
falsa(de["IsPress"][0], U8, c.c_int)(lambda t: t in teclas)
falsa(de["GetInstance"][0], P)(lambda: SISTEMA)
falsa(de["IsVisible"][0], U8, P, c.c_uint)(lambda s, n: estado["visivel"] and (s, n) == (SISTEMA, 0x26))
falsa(de["Hide"][0], None, P, c.c_uint)(lambda s, n: diario.append(("fechou", n)))
falsa(de["PlayBuffer"][0], c.c_int, c.c_int, P, c.c_int)(lambda s, o, r: diario.append(("som", s)) or 0)
falsa(de["DocumentoDaVista"][0], P, P, c.c_uint64)(lambda v, i: estado["documento"] if (v, i) == (JANELA + 0x38, 0) else 0xBAD)
falsa(de["GetElementById"][0], P, P, P)(lambda d, t: estado["x"] if (d, ler(t)) == (DOCUMENTO, b"fechar") else 0)
falsa(de["IsPseudoClassSet"][0], U8, P, P)(lambda e, t: estado["apertado"] and (e, ler(t)) == (X, b"active"))

quadro = c.CFUNCTYPE(U8, P)(base + 0x4E9D00)  # CHelpWindow::UpdateKeyEvent, a função original inteira
fechou = [("fechou", 0x26), ("som", 25)]
for nome, aperta, muda, volta, espera in (
        ("nada apertado", set(), {}, 1, []), ("F1", {0x70}, {}, 0, fechou), ("Esc", {0x1B}, {}, 0, fechou), ("X", set(), {"apertado": True}, 0, fechou),
        ("outra tecla", {0x48}, {}, 1, []), ("sem documento", set(), {"documento": 0, "apertado": True}, 1, []), ("sem o X na tela", set(), {"x": 0, "apertado": True}, 1, []),
        ("janela fechada", {0x70, 0x1B}, {"visivel": False, "apertado": True}, 1, [])):
    diario.clear(), teclas.clear(), teclas.update(aperta)
    estado.update({"visivel": True, "documento": DOCUMENTO, "x": X, "apertado": False} | muda)
    c.memset(JANELA, 0, 0x100)
    assert (quadro(JANELA), diario) == (volta, espera), (nome, diario)
print("ok programa: F1, Esc e o X fecham na primeira vez, e nada mais fecha")
print("TUDO OK")
