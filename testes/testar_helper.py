"""Testa os buffs do MU Helper sem abrir o jogo (Windows). Uso: testar_helper.py <Main.original.exe> <código do MuMain 1.51.0> <pasta temporária>

O Windows carrega o programa sem rodar nada dele, e o teste chama CMuHelper::Buff, a de verdade, 300 vezes seguidas, como o helper faz
quando não há monstro. Só são de mentira o grupo, a lista de efeitos e o lançamento, que aqui liga o mesmo efeito que o OpenMU 0.10.1.
O programa original roda antes, para provar que o teste enxerga o defeito.
"""
import ctypes as c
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
print("TUDO OK")
