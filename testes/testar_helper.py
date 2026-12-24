"""Testa os buffs do MU Helper sem abrir o jogo (Windows). Uso: testar_helper.py <Main.original.exe> <código do MuMain 1.51.0> <pasta temporária>

O Windows carrega o programa sem rodar nada dele, e o teste chama CMuHelper::Buff, a de verdade, 300 vezes seguidas, como o helper faz
quando não há monstro. Só são de mentira o grupo, a lista de efeitos e o lançamento, que aqui liga o mesmo efeito que o OpenMU 0.10.1.
O programa original roda antes, para provar que o teste enxerga o defeito. Depois testa duas outras coisas, também nos dois programas:
ExecuteSkill, a de verdade, com o mouse atrás de uma parede (buff em si mesmo não pode fazer andar), e gravar e ler a lista de outros itens.
"""
import ctypes as c
import struct
import sys
from pathlib import Path

RAIZ = Path(__file__).parent.parent
sys.path.insert(0, str(RAIZ / "launcher"))
import derivar  # noqa: E402
import programa  # noqa: E402

original, mumain, pasta = (Path(a).resolve() for a in sys.argv[1:4])
antes = original.read_bytes()
novo = pasta / "helper-novo.exe"
novo.write_bytes(derivar.receita("Main.exe", "Main.exe", antes, programa.trocas(antes, mumain / "src/Localization", RAIZ / "launcher/textos"))[1])
k = c.WinDLL("kernel32", use_last_error=True)
k.LoadLibraryExW.restype, k.LoadLibraryExW.argtypes = c.c_void_p, [c.c_wchar_p, c.c_void_p, c.c_uint32]
k.VirtualProtect.argtypes = [c.c_void_p, c.c_size_t, c.c_uint32, c.c_void_p]

SO_EM_QUEM_LANCA, NO_GRUPO, NO_ALVO = "quem lança", "grupo", "alvo"
BUFFS = {  # habilidade: (efeito que o servidor liga, em quem), do banco do OpenMU
    16: (4, NO_ALVO), 403: (4, NO_ALVO), 404: (4, NO_ALVO), 27: (2, NO_ALVO), 417: (2, NO_ALVO), 423: (2, NO_ALVO), 28: (1, NO_ALVO), 420: (1, NO_ALVO),
    48: (8, NO_GRUPO), 356: (8, NO_GRUPO), 360: (135, NO_GRUPO), 64: (5, NO_GRUPO), 511: (5, NO_GRUPO), 515: (5, NO_GRUPO), 517: (148, NO_GRUPO),
    77: (6, SO_EM_QUEM_LANCA), 441: (6, SO_EM_QUEM_LANCA), 217: (71, SO_EM_QUEM_LANCA), 218: (81, SO_EM_QUEM_LANCA), 469: (81, SO_EM_QUEM_LANCA),
    233: (82, SO_EM_QUEM_LANCA), 380: (138, SO_EM_QUEM_LANCA), 383: (139, SO_EM_QUEM_LANCA), 266: (129, SO_EM_QUEM_LANCA),
    267: (130, NO_GRUPO), 573: (155, NO_GRUPO), 268: (131, NO_GRUPO), 569: (153, NO_GRUPO), 572: (154, NO_GRUPO),
}
MESTRE_RF = {569, 572, 573}
SOZINHOS = {s for s, (_, quem) in BUFFS.items() if quem == SO_EM_QUEM_LANCA}


class Jogo:
    def __init__(self, exe):
        base = k.LoadLibraryExW(str(exe), None, 1)
        assert base, c.WinError(c.get_last_error())
        self.real = lambda endereco: endereco - 0x140000000 + base
        self.pessoas = [c.create_string_buffer(0x2000) for _ in range(3)]  # a primeira é o próprio personagem
        self.onde = [c.addressof(x) for x in self.pessoas]
        for i, x in enumerate(self.onde):
            c.c_int16.from_address(x + 0x17C).value = 100 + i
        self.guarda = []
        inteiro, ponteiro, byte = c.c_int, c.c_void_p, c.c_ubyte
        self.trocar(0x14099A520, byte, [ponteiro, inteiro], lambda lista, efeito: efeito in self.efeitos[self.onde.index(lista - 0x780)])
        self.trocar(0x1408704A0, byte, [ponteiro, inteiro, byte, inteiro], self.lancar)
        self.trocar(0x1408F2800, ponteiro, [], lambda: 1)  # o gerente do grupo
        self.trocar(0x1408F2890, byte, [ponteiro], lambda _: self.grupo > 1)
        self.trocar(0x1408F2870, ponteiro, [ponteiro, ponteiro], lambda _, membro: self.onde[(membro - self.real(0x14AC8C3C0)) // 0x2C])
        self.trocar(0x140870840, inteiro, [ponteiro, ponteiro], lambda _, alvo: 1)  # distância
        c.c_void_p.from_address(self.real(0x14AE30828)).value = self.onde[0]
        self.buff = c.CFUNCTYPE(inteiro, ponteiro)(self.real(0x14086FDF0))

    def trocar(self, endereco, volta, argumentos, funcao):
        f = c.CFUNCTYPE(volta, *argumentos)(funcao)
        self.guarda.append(f)
        lugar = self.real(endereco)
        assert k.VirtualProtect(lugar, 12, 0x40, c.byref(c.c_uint32()))
        c.memmove(lugar, b"\x48\xb8" + c.cast(f, c.c_void_p).value.to_bytes(8, "little") + b"\xff\xe0", 12)

    def lancar(self, _, habilidade, com_alvo, chave):
        self.lancados.append((self.passo, habilidade))
        efeito, quem = BUFFS[habilidade]
        assert bool(com_alvo) == (quem == NO_ALVO), habilidade
        for i in {SO_EM_QUEM_LANCA: [0], NO_GRUPO: range(self.grupo), NO_ALVO: [chave - 100]}[quem]:
            self.efeitos[i].add(efeito)
        return 0  # SkillResult::Cast

    def rodar(self, buffs, grupo=1, intervalo=0, acaba_em=(), passos=300):
        """Os passos em que cada buff foi lançado. O relógio do helper anda 1 s a cada 5 passos."""
        self.grupo, self.efeitos, self.lancados = grupo, [set() for _ in range(3)], []
        helper = c.create_string_buffer(0x400)
        x = c.addressof(helper)
        for i, habilidade in enumerate(buffs):
            c.c_int.from_address(x + 0x34 + 4 * i).value = habilidade
        c.c_int.from_address(x + 0x44).value = intervalo
        c.c_byte.from_address(x + 0x50).value = grupo > 1
        c.c_int.from_address(self.real(0x14AC8C068)).value = grupo
        for self.passo in range(passos):
            if self.passo in acaba_em:
                self.efeitos = [set() for _ in range(3)]
            c.c_int.from_address(x + 0x168).value = self.passo // 5
            assert self.buff(x) == 1
        return [passo for passo, _ in self.lancados]


velho, atual = Jogo(original), Jogo(novo)

repetem = {s for s in BUFFS if len(velho.rodar([s])) > 1}
assert repetem == MESTRE_RF, repetem
print(f"ok o defeito aparece no original, sozinho: {sorted(repetem)} saem {len(velho.rodar([572]))} vezes em 300 passos")
repetem = {s for s in BUFFS if len(velho.rodar([s], grupo=3)) > 3}
assert repetem == MESTRE_RF | SOZINHOS, repetem
print(f"ok o defeito aparece no original, em grupo: {sorted(repetem)}; o 218 sai {len(velho.rodar([218], grupo=3))} vezes")

for s, (_, quem) in BUFFS.items():
    assert len(atual.rodar([s])) == 1, s
    vezes = atual.rodar([s], acaba_em=(100, 200))
    assert len(vezes) == 3 and 100 <= vezes[1] < 104 and 200 <= vezes[2] < 204, (s, vezes)
    assert len(atual.rodar([s], grupo=3)) == (3 if quem == NO_ALVO else 1), s
    vezes = atual.rodar([s], grupo=3, acaba_em=(150,))
    assert len(vezes) == (6 if quem == NO_ALVO else 2), (s, vezes)
print(f"ok corrigido: os {len(BUFFS)} buffs saem uma vez, e de novo só quando acabam, sozinho e em grupo")

for s in BUFFS:
    # Renovar a cada 20 s é opção do jogador e vale para os mesmos buffs de antes, menos no grupo os que só pegam em quem lança.
    if s not in MESTRE_RF:
        assert atual.rodar([s], intervalo=20) == velho.rodar([s], intervalo=20), s
        if s not in SOZINHOS:
            assert atual.rodar([s], grupo=3, intervalo=20) == velho.rodar([s], grupo=3, intervalo=20), s
assert [len(atual.rodar([s], intervalo=20)) for s in sorted(MESTRE_RF)] == [len(atual.rodar([268], intervalo=20))] * 3
print("ok a renovação por tempo continua como era")
assert len(atual.rodar([266, 572, 573])) == 3 and len(atual.rodar([266, 572, 573], grupo=3)) == 3
print("ok os três buffs do Rage Fighter juntos: um lançamento de cada")


def trocar(jogo, *trocas):
    for endereco, volta, argumentos, funcao in trocas:
        jogo.trocar(endereco, volta, argumentos, funcao)


class Mira:
    """ExecuteSkill com o personagem em (100, 100), o mouse ou o alvo marcado em (107, 100) e uma parede entre os dois."""

    def __init__(self, jogo):
        self.jogo, real, ponteiro, inteiro, byte = jogo, jogo.real, c.c_void_p, c.c_int, c.c_ubyte
        self.gente = c.create_string_buffer(0x820 * 2)
        self.eu = c.addressof(self.gente)
        c.c_void_p.from_address(real(0x14AE30828)).value = c.c_void_p.from_address(real(0x14AE30820)).value = self.eu
        for i, x in enumerate((100, 107)):
            pessoa = self.eu + 0x820 * i
            (c.c_float * 3).from_address(pessoa + 0x608)[:] = (x * 100 + 50, 10050, 0)
            c.c_int.from_address(pessoa + 0x1B4).value, c.c_int.from_address(pessoa + 0x1B8).value = x, 100
        (c.c_float * 3).from_address(real(0x142265EA8))[:] = (10750, 10050, 0)  # o chão embaixo do mouse
        c.c_ubyte.from_address(real(0x1425A61CC)).value = 1
        self.alvo = [c.c_int.from_address(real(0x14AD9CAE0)), c.c_int.from_address(real(0x14AD9CAE4))]
        nada = lambda *_: 0  # noqa: E731
        trocar(jogo, (0x140F31DF0, byte, [ponteiro, byte], lambda *_: self.classe), (0x1409881B0, byte, [ponteiro, inteiro, c.c_float], lambda *_: 1),
               (0x140903F10, inteiro, [ponteiro, inteiro], lambda *_: 5), (0x14011D5C0, byte, [ponteiro, inteiro], nada), (0x14011D560, byte, [ponteiro, inteiro], nada),
               (0x140544F10, ponteiro, [], lambda: 1), (0x1405452D0, ponteiro, [ponteiro], lambda _: 1), (0x1402F1160, byte, [ponteiro], nada),
               (0x1406067E0, None, [byte], nada), (0x1409F3DF0, byte, [], nada), (0x1409F7590, byte, [inteiro] * 4, lambda x, y, tx, ty: (x, y) == (tx, ty)),
               (0x140A61D80, byte, [inteiro] * 4 + [ponteiro, c.c_float, inteiro], lambda *_: 1), (0x1409FC7B0, None, [ponteiro] * 2, lambda *_: self.fez.append("andou")),
               (0x1409679F0, byte, [inteiro], nada), (0x140A02920, ponteiro, [ponteiro, inteiro], nada), (0x1409896D0, byte, [ponteiro] * 2, nada),
               (0x140989280, byte, [ponteiro] * 2, nada), (0x14098D930, None, [ponteiro, inteiro, c.c_float], nada),
               *((x, None, [ponteiro, inteiro, c.c_float], lambda *_: self.fez.append("lançou")) for x in (0x14098DD40, 0x14098E1B0, 0x14098F2D0, 0x1409911D0, 0x140988B30)))
        self.executar = c.CFUNCTYPE(inteiro, ponteiro, inteiro, c.c_float)(real(0x140988410))
        self.mirar = []
        for chamada in (0x140988720, 0x140988C52, 0x14098E323, 0x14099137C):
            onde = real(chamada)
            assert c.string_at(onde, 1) == b"\xe8"
            self.mirar.append(c.CFUNCTYPE(byte, ponteiro, inteiro, c.c_float)(onde + 5 + struct.unpack("<i", c.string_at(onde + 1, 4))[0]))

    def lancar(self, habilidade, classe, marcado):
        self.classe, self.fez = classe, []
        c.c_int.from_address(self.jogo.real(0x14211111C)).value = marcado
        self.executar(self.eu, habilidade, 5)
        return "andou" if "andou" in self.fez else "lançou" if "lançou" in self.fez else "nada"

    def onde_mira(self, habilidade, marcado):
        c.c_int.from_address(self.jogo.real(0x14211111C)).value = marcado
        lugares = set()
        for mirar in self.mirar:
            self.alvo[0].value = self.alvo[1].value = 0
            assert mirar(self.eu, habilidade, 5) == 1
            lugares.add((self.alvo[0].value, self.alvo[1].value, tuple((c.c_float * 3).from_address(self.eu + 0x1FC))))
        assert len(lugares) == 1
        return lugares.pop()[:2]


SEM_ALVO = {s for s, (_, quem) in BUFFS.items() if quem != NO_ALVO} | {470}
antes_, agora = Mira(velho), Mira(atual)
for marcado in (-1, 1):  # só o mouse no chão, e um monstro ainda marcado
    for classe in range(1, 7):  # todas menos o Mago, que não passa por essa conta
        for s in SEM_ALVO:
            assert antes_.lancar(s, classe, marcado) == "andou" and agora.lancar(s, classe, marcado) == "lançou", (s, classe, marcado)
    for s in SEM_ALVO:
        assert antes_.onde_mira(s, marcado) == (107, 100) and agora.onde_mira(s, marcado) == (100, 100), s
    for s in set(range(1, 650)) - SEM_ALVO:
        assert antes_.onde_mira(s, marcado) == agora.onde_mira(s, marcado) == (107, 100), s
    assert antes_.lancar(41, 1, marcado) == agora.lancar(41, 1, marcado) == "andou"
print(f"ok buff em si mesmo: com parede até o mouse ou o alvo, o original anda nos {len(SEM_ALVO)}; o corrigido lança no lugar, em todas as classes")
print("ok a mira das outras habilidades não mudou")

ucrt, vcruntime = c.CDLL("ucrtbase"), c.CDLL("vcruntime140")
ucrt.setlocale(0, b"Portuguese_Brazil.1252")


class Lista:
    """Serialize, Deserialize e o insert do std::set de nomes, com as funções do Windows que o programa importa ligadas à mão."""

    def __init__(self, jogo):
        base, real = jogo.real(0x140000000), jogo.real
        pe = base + c.c_uint32.from_address(base + 0x3C).value
        i = base + c.c_uint32.from_address(pe + 24 + 112 + 8).value
        assert k.VirtualProtect(base + c.c_uint32.from_address(pe + 24 + 112 + 8 * 12).value, c.c_uint32.from_address(pe + 24 + 112 + 8 * 12 + 4).value, 4, c.byref(c.c_uint32()))
        while (nome := c.c_uint32.from_address(i + 12).value):
            dll = c.string_at(base + nome).lower()
            if dll.startswith((b"api-ms-win-crt", b"vcruntime140.dll")):
                de = vcruntime if dll.startswith(b"vc") else ucrt
                nomes, casas = (base + c.c_uint32.from_address(i + x).value for x in (0, 16))
                while (item := c.c_uint64.from_address(nomes).value):
                    funcao = getattr(de, c.string_at(base + item + 2).decode(), None) if item < 1 << 63 else None
                    if funcao:
                        c.c_void_p.from_address(casas).value = c.cast(funcao, c.c_void_p).value
                    nomes, casas = nomes + 8, casas + 8
            i += 20
        p = c.c_void_p
        self.guarda = []
        self.por = c.CFUNCTYPE(p, p, p, p)(real(0x14086B380))
        self.ler = c.CFUNCTYPE(None, p, p)(real(0x14086B6C0))
        self.gravar = c.CFUNCTYPE(None, p, p)(real(0x14086BC40))

    def config(self):
        x, no = c.create_string_buffer(0x100), c.create_string_buffer(0x40)
        self.guarda += [x, no]
        a = c.addressof(no)
        (c.c_uint64 * 3).from_address(a)[:] = (a, a, a)
        no[0x18], no[0x19] = b"\1", b"\1"
        c.c_uint64.from_address(c.addressof(x) + 0x78).value = a
        return c.addressof(x)

    def nomes(self, config):
        achados = []

        def andar(no):
            if not c.c_ubyte.from_address(no + 0x19).value:
                esquerda, _, direita = (c.c_uint64 * 3).from_address(no)
                andar(esquerda)
                texto = c.c_uint64.from_address(no + 0x20).value if c.c_uint64.from_address(no + 0x38).value > 7 else no + 0x20
                achados.append(c.wstring_at(texto, c.c_uint64.from_address(no + 0x30).value))
                andar(direita)
        andar(c.c_uint64.from_address(c.c_uint64.from_address(config + 0x78).value + 8).value)
        return achados

    def salvar(self, nomes):
        """O que o painel mostra depois de salvar: o servidor devolve os bytes como chegaram."""
        config = self.config()
        for nome in nomes:
            texto, buffer = c.create_string_buffer(32), c.create_unicode_buffer(nome)
            if len(nome) > 7:
                c.c_uint64.from_address(c.addressof(texto)).value = c.addressof(buffer)
            else:
                c.memmove(texto, buffer, 2 * len(nome))
            (c.c_uint64 * 2).from_address(c.addressof(texto) + 16)[:] = (len(nome), max(7, len(nome)))
            self.guarda += [texto, buffer]
            self.por(config + 0x78, c.addressof(c.create_string_buffer(32)), c.addressof(texto))
        assert self.nomes(config) == sorted(nomes)
        pacote, volta = c.create_string_buffer(256), self.config()
        self.gravar(config, pacote)
        self.ler(pacote, volta)
        return self.nomes(volta), pacote.raw


lv, la = Lista(velho), Lista(atual)
for nome in ("Ale", "Loch's Feather", "Poção", "Jewel of Guard", "Box of Kundun+1", "Jewel of Harmony", "Joia da Criação", "Scroll of Fire Scream"):
    depois = la.salvar([nome])[0]
    assert depois == [nome[:15]] and depois[0] in nome, (nome, depois)
    assert lv.salvar([nome])[0] == ([nome] if len(nome) < 15 else []), nome
print("ok lista de itens: o original perde todo nome com 15 letras ou mais ao salvar; o corrigido guarda, com acento também")
muitos = [f"Item comprido {x} que passa" for x in "ABCDEFGHIJKL"]
nomes, bruto = la.salvar(muitos)
assert nomes == [x[:15] for x in muitos] and bruto[245:] == bytes(11)
assert la.salvar(["\u4e2d"])[0] == [], "letra que não cabe em um byte continua de fora"
curtos = ["Ale", "Bless", "Poção de Vida"]
assert la.salvar(curtos) == lv.salvar(curtos)
print("ok lista cheia: 12 nomes compridos não se misturam nem passam do espaço deles, e listas curtas saem iguais às de antes")
print("TUDO OK")
