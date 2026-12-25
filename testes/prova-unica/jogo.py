"""Abre e usa o cliente da prova em uma área de trabalho invisível do Windows: nada aparece na tela, e o mouse e o teclado seguem livres.

Uso: jogo.py <ip> <passo> [passo...], com os passos na ordem:
  abrir  focar  fechar  espera:SEG  foto:NOME  tecla:CÓDIGO  texto:ABC  clique:X,Y  direito:X,Y  arrastar:X,Y,X,Y  puxar:X,Y,X,Y  mouse:X,Y  tamanho:LARGURAxALTURA
Antes do primeiro clique: carregar o mouse.js no processo do jogo.pid com o Frida e rodar focar. Tudo vai por mensagem direto para a janela do jogo da prova. As fotos ficam em cliente/prova-unica/fotos.
"""
import ctypes as c
import subprocess
import sys
import time
from ctypes import wintypes as w
from pathlib import Path

from PIL import Image

PROVA = Path(__file__).resolve().parents[2] / "cliente/prova-unica"
JOGO, PID, FOTOS, AREA = PROVA / "jogo", PROVA / "jogo.pid", PROVA / "fotos", "provaunica"
u, g, k = c.WinDLL("user32", use_last_error=True), c.WinDLL("gdi32"), c.WinDLL("kernel32", use_last_error=True)
P = c.c_void_p
for funcao, volta, recebe in (
    (u.CreateDesktopW, P, [w.LPCWSTR, P, P, w.DWORD, w.DWORD, P]), (u.SetThreadDesktop, w.BOOL, [P]), (u.GetDC, P, [P]), (u.ReleaseDC, c.c_int, [P, P]),
    (u.PostMessageW, w.BOOL, [P, w.UINT, c.c_size_t, c.c_ssize_t]), (u.SetPropW, w.BOOL, [P, w.LPCWSTR, P]), (u.PrintWindow, w.BOOL, [P, P, w.UINT]), (u.GetClientRect, w.BOOL, [P, P]),
    (u.GetWindowRect, w.BOOL, [P, P]), (u.SetWindowPos, w.BOOL, [P, P, c.c_int, c.c_int, c.c_int, c.c_int, w.UINT]),
    (u.GetWindowThreadProcessId, w.DWORD, [P, P]), (u.GetClassNameW, c.c_int, [P, w.LPWSTR, c.c_int]),
    (g.CreateCompatibleDC, P, [P]), (g.CreateCompatibleBitmap, P, [P, c.c_int, c.c_int]), (g.SelectObject, P, [P, P]), (g.DeleteObject, w.BOOL, [P]),
    (g.DeleteDC, w.BOOL, [P]), (g.GetDIBits, c.c_int, [P, P, w.UINT, w.UINT, P, P, w.UINT]),
):
    funcao.restype, funcao.argtypes = volta, recebe


class Inicio(c.Structure):
    _fields_ = [("cb", w.DWORD), ("r", w.LPWSTR), ("area", w.LPWSTR), ("titulo", w.LPWSTR)] + [(f"a{i}", w.DWORD) for i in range(8)] + [
        ("s", w.WORD), ("n", w.WORD), ("p", P), ("i", w.HANDLE), ("o", w.HANDLE), ("e", w.HANDLE)]


class Processo(c.Structure):
    _fields_ = [("processo", w.HANDLE), ("linha", w.HANDLE), ("pid", w.DWORD), ("tid", w.DWORD)]


u.SetProcessDPIAware()
area = u.CreateDesktopW(AREA, None, None, 0, 0x10000000, None)
# Sem isto o resto iria para a tela de quem está usando o PC: melhor parar.
assert area and u.SetThreadDesktop(area), "não deu para usar a área de trabalho invisível"


def janela():
    pid, achadas = int(PID.read_text()), []

    @c.WINFUNCTYPE(w.BOOL, P, w.LPARAM)
    def ver(h, _):
        dono, classe = w.DWORD(), c.create_unicode_buffer(64)
        u.GetWindowThreadProcessId(h, c.byref(dono))
        u.GetClassNameW(h, classe, 64)
        if dono.value == pid and classe.value == "SDL_app":
            achadas.append(h)
        return True

    u.EnumDesktopWindows(P(area), ver, 0)
    assert achadas, "o jogo da prova não tem janela na área invisível"
    return achadas[0]


def abrir(ip):
    assert not PID.exists(), f"já existe {PID}: rode fechar antes"
    inicio, processo = Inicio(), Processo()
    inicio.cb, inicio.area = c.sizeof(inicio), "WinSta0\\" + AREA
    linha = c.create_unicode_buffer(f'"{JOGO / "Main.exe"}" connect /u{ip} /p44406')
    assert k.CreateProcessW(None, linha, None, None, False, 0, None, str(JOGO), c.byref(inicio), c.byref(processo)), c.WinError(c.get_last_error())
    PID.write_text(str(processo.pid))
    # A área invisível some se este programa sair antes de o jogo criar a janela nela.
    for _ in range(80):
        time.sleep(.5)
        try:
            janela()
            break
        except AssertionError:
            pass
    else:
        fechar()
        raise SystemExit("o jogo da prova não abriu a janela em 40 segundos")
    print("jogo da prova aberto, processo", processo.pid)


def fechar():
    if PID.exists():
        pid = PID.read_text()
        dono = subprocess.run(["powershell", "-NoProfile", "-Command", f"(Get-Process -Id {pid} -ErrorAction SilentlyContinue).Path"], capture_output=True, text=True).stdout.strip()
        if dono and Path(dono).resolve() == (JOGO / "Main.exe").resolve():  # o Windows reaproveita números de processo
            subprocess.run(["taskkill", "/f", "/pid", pid], capture_output=True)
        PID.unlink()
        print("jogo da prova fechado")


def foto(nome):
    h, r = janela(), w.RECT()
    u.GetClientRect(h, c.byref(r))
    tela = u.GetDC(None)
    m = g.CreateCompatibleDC(tela)
    b = g.CreateCompatibleBitmap(tela, r.right, r.bottom)
    g.SelectObject(m, b)
    u.PrintWindow(h, m, 3)  # só o conteúdo da janela, desenhado pela placa de vídeo
    cabecalho = (c.c_uint32 * 10)(40, r.right, -r.bottom & 0xFFFFFFFF, 1 | 32 << 16)
    pontos = c.create_string_buffer(r.right * r.bottom * 4)
    g.GetDIBits(m, b, 0, r.bottom, pontos, cabecalho, 0)
    g.DeleteDC(m), g.DeleteObject(b), u.ReleaseDC(None, tela)
    FOTOS.mkdir(exist_ok=True)
    Image.frombuffer("RGB", (r.right, r.bottom), pontos.raw, "raw", "BGRX", 0, 1).save(FOTOS / f"{nome}.png")
    print(f"{nome}.png {r.right}x{r.bottom} às {time.strftime('%H:%M:%S')}")


def mandar(mensagem, a, b):
    assert u.PostMessageW(janela(), mensagem, a, b), c.WinError(c.get_last_error())


def tecla(codigo):
    s = u.MapVirtualKeyW(codigo, 0)
    mandar(0x100, codigo, 1 | s << 16)
    time.sleep(.12)
    mandar(0x101, codigo, 1 | s << 16 | 3 << 30)
    time.sleep(.25)


def texto(t):
    for letra in t:
        mandar(0x102, ord(letra), 1)
        time.sleep(.05)


def lugar(x, y, botoes=0):
    """O jogo pergunta ao Windows onde está o mouse. O mouse.js, carregado nele com o Frida, responde com estas marcas da janela."""
    h = janela()
    for nome, valor in (("fx", x), ("fy", y), ("fb", 4 | botoes)):
        u.SetPropW(h, nome, valor)
    mandar(0x200, botoes, y << 16 | x)


def focar():
    lugar(640, 600)
    mandar(6, 1, 0)
    mandar(7, 0, 0)
    time.sleep(.3)


def mouse(x, y):
    lugar(x, y)
    time.sleep(.3)


def clique(x, y, desce=0x201, sobe=0x202, botao=1):
    mouse(x, y)
    lugar(x, y, botao)
    mandar(desce, botao, y << 16 | x)
    time.sleep(.15)
    lugar(x, y)
    mandar(sobe, 0, y << 16 | x)
    time.sleep(.3)


def direito(x, y):
    clique(x, y, 0x204, 0x205, 2)


def arrastar(x, y, ate_x, ate_y):
    """Pega e solta com dois cliques, como o jogo faz com os itens."""
    clique(x, y)
    mouse((x + ate_x) // 2, (y + ate_y) // 2)
    clique(ate_x, ate_y)


def puxar(x, y, ate_x, ate_y):
    """Arrasta com o botão apertado, como no mapa do TAB."""
    mouse(x, y)
    lugar(x, y, 1)
    mandar(0x201, 1, y << 16 | x)
    for i in range(1, 11):
        time.sleep(.05)
        lugar(x + (ate_x - x) * i // 10, y + (ate_y - y) * i // 10, 1)
    time.sleep(.1)
    lugar(ate_x, ate_y)
    mandar(0x202, 0, ate_y << 16 | ate_x)
    time.sleep(.3)


def tamanho(largura, altura):
    h, fora, dentro = janela(), w.RECT(), w.RECT()
    u.GetWindowRect(h, c.byref(fora))
    u.GetClientRect(h, c.byref(dentro))
    u.SetWindowPos(h, None, 0, 0, largura + fora.right - fora.left - dentro.right, altura + fora.bottom - fora.top - dentro.bottom, 0x16)
    time.sleep(1.5)


if __name__ == "__main__":
    for passo in sys.argv[2:]:
        nome, _, valor = passo.partition(":")
        if nome == "abrir":
            abrir(sys.argv[1])
        elif nome in ("clique", "direito", "arrastar", "puxar", "mouse", "tamanho"):
            globals()[nome](*map(int, valor.replace("x", ",").split(",")))
        elif nome == "tecla":
            tecla(int(valor, 0))
        elif nome == "espera":
            time.sleep(float(valor))
        else:
            {"fechar": fechar, "focar": focar, "foto": foto, "texto": texto}[nome](*[valor] if valor else [])
