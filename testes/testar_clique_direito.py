"""Testa o botão direito nas janelas de itens sem abrir o jogo. Precisa só do Python com o unicorn (pip install unicorn), em qualquer sistema.

Uso: testar_clique_direito.py <Main.original.exe> <código do MuMain 1.51.0>

Um processador de mentira roda as funções de verdade do jogo, no programa original e no alterado: o clique na mochila, na máquina e na troca.
São de mentira a posição do mouse, quais janelas estão abertas, o item clicado, o envio ao servidor e a pergunta do preço.
"""
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64, Uc, x86_const as x

RAIZ = Path(__file__).parent.parent
sys.path.insert(0, str(RAIZ / "launcher"))
import derivar  # noqa: E402
import programa  # noqa: E402

original, mumain = (Path(a).resolve() for a in sys.argv[1:3])
antes = original.read_bytes()
depois = derivar.receita("Main.exe", "Main.exe", antes, programa.trocas(antes, mumain / "src/Localization", RAIZ / "launcher/textos"))[1]

BAU, BAU_2, TROCA, MAQUINA, VENDEDOR, MOCHILA, LOJA, ITEM_DE_SORTE = 8, 9, 7, 10, 13, 14, 16, 78
PRONTA, ESPERANDO, TERMINADA = 0, 1, 2
DA_MOCHILA, DA_TROCA, DA_LOJA = 0, 1, 4
R = (x.UC_X86_REG_RCX, x.UC_X86_REG_RDX, x.UC_X86_REG_R8, x.UC_X86_REG_R9)
GUARDADOS = (x.UC_X86_REG_RBX, x.UC_X86_REG_RBP, x.UC_X86_REG_RSI, x.UC_X86_REG_RDI, x.UC_X86_REG_R12, x.UC_X86_REG_R13, x.UC_X86_REG_R14, x.UC_X86_REG_R15)
MEMORIA, PILHA, FIM = 0x10000000, 0x20000000, 0x30000000
AVISO = "Este item não pode ir para a loja"


class Jogo:
    def __init__(self, dados):
        p, self.uc = programa.Programa(dados), Uc(UC_ARCH_X86, UC_MODE_64)
        self.uc.mem_map(p.base, -(-p.tamanho_imagem // 4096) * 4096)
        for _, va, bruto, inicio in p.secoes:
            self.uc.mem_write(p.base + va, dados[inicio:inicio + bruto])
        for lugar in (MEMORIA, PILHA, FIM):
            self.uc.mem_map(lugar, 0x100000)
        # No Windows, o carregador preenche estes endereços; aqui nada do que roda usa função de fora do programa.
        self.trocas = {
            0x140544F10: lambda: MEMORIA,                                                        # GetInstance
            0x140546430: lambda: self.r(1) in self.abertas,                                      # IsVisible
            0x140550AF0: lambda: self.r(0) == 2,                                                 # IsPress: só o botão direito
            0x140550B80: lambda: 0,                                                              # IsRelease
            0x1403B1D50: lambda: 0,                                                              # ShouldConsumePanelPress
            0x1403B0290: lambda: self.item if self.r(0) == self.debaixo else 0,                  # FindItemAtPointer
            0x1403B09B0: lambda: 20, 0x1403B0CD0: lambda: 20,                                    # lugar de onde o item saiu
            0x1403B0A10: lambda: self.item,                                                      # GetItem, do item na mão
            0x1403B0BC0: lambda: self.mao,                                                       # GetPickedItem
            0x1403AFA40: self.pegar, 0x1403B15B0: lambda: self.fez("tirou da grade", self.r(0)), 0x1403B0F50: lambda: self.fez("escondeu"),
            0x1403AEBB0: self.devolver, 0x1409EBF90: self.enviar, 0x140F59C20: lambda: 0,        # BackupPickedItem, SendRequestEquipmentItem e o som
            0x140960FA0: lambda: 3, 0x140961FC0: lambda: self.ingrediente, 0x140381E20: lambda: self.ingrediente,  # tipo da máquina e IsMixSource
            0x1409564F0: lambda: 0,                                                              # IsTradeBan
            0x140956610: lambda: self.proibido, 0x140441810: self.avisar,                        # IsPersonalShopBan e o aviso
            0x14036A290: lambda: self.fez("perguntou o preço"), 0x140A73CD0: lambda: 0,          # e o "confirmei" da troca
            0x1403B6C70: lambda: self.fez("usou ou equipou"), 0x1403B74A0: lambda: self.fez("vendeu"),
            0x140355180: lambda: self.fez("guardou no baú"), 0x14034E1A0: lambda: self.fez("guardou no baú 2"),
            FIM + 0x100: lambda: 0,                                                              # GetRepairMode e ResetMouseRButton
        }
        for endereco in self.trocas:
            self.uc.mem_write(endereco, b"\xc3")
            self.uc.hook_add(UC_HOOK_CODE, self.atender, begin=endereco, end=endereco)

    def r(self, i):
        return self.uc.reg_read(R[i])

    def le(self, endereco, formato="<Q"):
        return struct.unpack(formato, self.uc.mem_read(endereco, struct.calcsize(formato)))[0]

    def poe(self, endereco, valor, formato="<Q"):
        self.uc.mem_write(endereco, struct.pack(formato, valor))

    def atender(self, uc, endereco, *_):
        valor = self.trocas[endereco]()
        uc.reg_write(x.UC_X86_REG_RAX, int(valor or 0) & 2**64 - 1)
        for lixo, reg in enumerate((*R, x.UC_X86_REG_R10, x.UC_X86_REG_R11)):  # uma função pode estragar estes
            uc.reg_write(reg, 0xDEAD0000 + lixo)

    def fez(self, *o_que):
        self.feito.append(o_que if len(o_que) > 1 else o_que[0])
        return 1

    def pegar(self):
        self.mao = MEMORIA + 0x9000
        return self.fez("pegou", self.r(0))

    def devolver(self):
        self.mao = 0
        self.fez("devolveu")

    def enviar(self):
        para = self.le(self.uc.reg_read(x.UC_X86_REG_RSP) + 0x28, "<i")
        if self.esperando:
            return 0
        return self.fez("enviou", self.r(0) & 0xFF, self.r(1), self.r(3) & 0xFF, para)

    def avisar(self):
        texto, tamanho, cabe = self.le(self.r(1)), self.le(self.r(1) + 16), self.le(self.r(1) + 24)
        assert cabe > 7 and self.r(2) == 4
        self.fez("avisou", self.uc.mem_read(texto, 2 * tamanho).decode("utf-16le"))

    def preparar(self, abertas, estado=PRONTA, cheias=(), expansoes=0, ingrediente=1, proibido=0, mao=0, perguntando=0, esperando=0, item=1):
        self.uc.mem_write(MEMORIA, bytes(0x20000))
        self.mochila, self.maquina, self.troca, self.loja, self.expandida = (MEMORIA + 0x1000 * i for i in range(1, 6))
        self.g = {n: MEMORIA + 0x10000 + 0x400 * i for i, n in enumerate(("mochila", "maquina", "troca", "loja", "exp1", "exp2"))}
        for n, (tipo, linhas, comeco) in {"mochila": (0, 8, 12), "maquina": (3, 4, 0), "troca": (1, 4, 0), "loja": (4, 4, 204), "exp1": (0, 4, 76), "exp2": (0, 4, 108)}.items():
            for i, valor in enumerate((tipo, 8, linhas, comeco)):
                self.poe(self.g[n] + 0x48 + 4 * i, valor, "<i")
            self.poe(self.g[n] + 0x58, self.g[n] + 0x80)  # as casas da grade: 0 é vazia, 1 é ocupada
            self.uc.mem_write(self.g[n] + 0x80, struct.pack("<I", n in cheias) * 8 * linhas)
        sistema = MEMORIA
        for onde, janela in ((0x58, self.mochila), (0xC0, self.loja), (0x28, MEMORIA + 0x8000)):
            self.poe(sistema + onde, janela)
        for getter, janela in ((0x140545260, self.expandida), (0x140545230, self.maquina), (0x1405453C0, self.troca)):
            corpo = bytes(self.uc.mem_read(getter, 7))  # mov rax, [rcx + n]
            self.poe(sistema + (corpo[3] if corpo[2] == 0x41 else struct.unpack("<I", corpo[3:])[0]), janela)
        self.poe(self.mochila + 0x38, self.g["mochila"])
        self.poe(self.maquina + 0x30, self.g["maquina"])
        self.poe(self.maquina + 0x38, estado, "<i")
        self.poe(self.troca + 0x38, self.g["troca"])
        self.poe(self.loja + 0x30, self.g["loja"])
        self.poe(self.loja + 0x4C4, -1, "<i"), self.poe(self.loja + 0x4C8, -1, "<i"), self.poe(self.loja + 0x4CD, perguntando, "<B")
        self.poe(self.expandida + 0x30, self.g["exp1"]), self.poe(self.expandida + 0x38, self.g["exp2"])
        self.poe(0x14AE30810, MEMORIA + 0x6000), self.poe(MEMORIA + 0x6018, expansoes, "<B")     # CharacterAttribute->InventoryExtensions
        self.poe(0x14AE2F5B0, MEMORIA + 0x7000)                                                   # ItemAttribute: o item 3 ocupa 2 x 3
        self.uc.mem_write(MEMORIA + 0x7000 + 160 * 3 + 0x6C, b"\x02\x03")
        self.item = MEMORIA + 0xA000 if item else 0
        self.poe(MEMORIA + 0xA000, 3, "<h")
        self.poe(0x14ABF0130, MEMORIA + 0xB000), self.poe(0x142124E40, 0x1234)
        self.poe(0x142097270, MEMORIA + 0xC000)
        self.uc.mem_write(MEMORIA + 0xC000, (AVISO + "\0").encode("utf-16le"))
        self.poe(0x14AC52C8E, esperando, "<B")
        contexto, tabela = MEMORIA + 0xD000, MEMORIA + 0xD100
        self.poe(MEMORIA + 0xD200, contexto), self.poe(contexto, tabela)
        for i in range(6):
            self.poe(tabela + 8 * i, FIM + 0x100)
        self.abertas, self.ingrediente, self.proibido = {MOCHILA, *abertas}, ingrediente, proibido
        self.mao, self.esperando, self.feito = MEMORIA + 0x9000 if mao else 0, esperando, []

    def rodar(self, comeco, fim, *argumentos, **outros):
        topo = PILHA + 0x80000 - (8 if fim == FIM else 0)
        self.poe(topo, FIM)
        self.uc.reg_write(x.UC_X86_REG_RSP, topo)
        esperado = [0x7000 + i for i in range(len(GUARDADOS))]
        for reg, valor in zip(GUARDADOS, esperado):
            self.uc.reg_write(reg, valor)
        for reg, valor in zip(R, argumentos):
            self.uc.reg_write(reg, valor)
        if "rbx" in outros:
            self.uc.reg_write(x.UC_X86_REG_RBX, outros["rbx"])
        self.uc.emu_start(comeco, fim, count=2_000_000)
        assert self.uc.reg_read(x.UC_X86_REG_RIP) == fim, hex(self.uc.reg_read(x.UC_X86_REG_RIP))
        if fim == FIM:
            assert self.uc.reg_read(x.UC_X86_REG_RSP) == topo + 8 and [self.uc.reg_read(reg) for reg in GUARDADOS] == esperado, "registrador ou pilha estragados"
        return self.uc.reg_read(x.UC_X86_REG_RAX) & 0xFF

    def na_maquina(self, **como):
        """O clique em um item da máquina: o trecho de CMixInventory::UpdateMouseEvent a partir de IsPress(VK_RBUTTON)."""
        self.preparar({MAQUINA}, **como)
        self.debaixo = self.g["maquina"]
        self.rodar(0x1403863B9, 0x140386420, rbx=self.maquina)
        assert self.le(self.maquina + 0x38, "<i") == como.get("estado", PRONTA)
        return self.envio()

    def na_troca(self, **como):
        self.preparar({TROCA}, **como)
        self.debaixo = self.g["troca"]
        self.rodar(0x140347CB0, FIM, self.troca)
        return self.envio()

    def na_mochila(self, *abertas, grade="mochila", **como):
        self.preparar(set(abertas), **como)
        self.debaixo = self.g[grade]
        return self.rodar(0x1403B6AF0, FIM, MEMORIA + 0xD200, self.g[grade])

    def envio(self):
        return next((f[1:] for f in self.feito if f[0] == "enviou"), None)


velho, novo = Jogo(antes), Jogo(depois)

for jogo in (velho, novo):
    assert jogo.na_maquina() == (3, 20, DA_MOCHILA, 12)
    assert jogo.na_maquina(estado=ESPERANDO) is None and not jogo.feito
    assert jogo.na_maquina(cheias=["mochila"]) is None and not jogo.feito
    assert jogo.na_troca() == (DA_TROCA, 20, DA_MOCHILA, 12)
print("ok o que já funcionava continua: tirar da máquina antes de combinar e da troca; esperando o servidor, nada sai")

assert velho.na_maquina(estado=TERMINADA) is None and not velho.feito
assert novo.na_maquina(estado=TERMINADA) == (3, 20, DA_MOCHILA, 12)
assert novo.feito[:3] == [("pegou", novo.g["maquina"]), ("tirou da grade", novo.g["maquina"]), "escondeu"]
assert novo.na_maquina(estado=TERMINADA, item=0) is None and novo.na_maquina(estado=TERMINADA, mao=1) is None
assert novo.na_maquina(estado=TERMINADA, esperando=1) is None and novo.feito[-1] == "devolveu"
print("ok o resultado da combinação sai com o botão direito; no programa original não saía")

cheia = dict(cheias=["mochila"], expansoes=2)
assert velho.na_maquina(**cheia) is None and velho.na_troca(**cheia) is None
for estado in (PRONTA, TERMINADA):
    assert novo.na_maquina(estado=estado, **cheia) == (3, 20, DA_MOCHILA, 76)
assert novo.na_troca(**cheia) == (DA_TROCA, 20, DA_MOCHILA, 76)
assert novo.na_troca(cheias=["mochila", "exp1"], expansoes=2) == (DA_TROCA, 20, DA_MOCHILA, 108)
assert novo.na_troca(cheias=["mochila", "exp1"], expansoes=1) is None and not novo.feito
print("ok com a mochila cheia, o item vai para a expandida, e só para as expansões que o personagem tem")

for jogo in (velho, novo):
    for grade in ("mochila", "exp1"):
        assert jogo.na_mochila(MAQUINA, grade=grade) == 1 and jogo.envio() == (0, 20, 3, 0)
        assert jogo.na_mochila(TROCA, grade=grade) == 1 and jogo.envio() == (0, 20, DA_TROCA, 0)
        for como in (dict(ingrediente=0), dict(estado=ESPERANDO), dict(estado=TERMINADA), dict(cheias=["maquina"], expansoes=4)):
            assert jogo.na_mochila(MAQUINA, grade=grade, **como) == 0 and not jogo.feito, como
        for abertas, resultado in (([], "usou ou equipou"), ([VENDEDOR], "vendeu"), ([BAU], "guardou no baú")):
            assert jogo.na_mochila(*abertas, grade=grade) == 1 and jogo.feito == [resultado], (abertas, jogo.feito)
    assert jogo.na_mochila(ITEM_DE_SORTE) == 0 and not jogo.feito
print("ok da mochila: máquina, troca, venda, baú, usar e equipar iguais ao original; a máquina só aceita ingrediente, e nunca depois de combinar")

assert velho.na_mochila(LOJA) == 0 and not velho.feito
assert novo.na_mochila(LOJA) == 1
assert novo.feito == [("pegou", novo.g["mochila"]), ("tirou da grade", novo.g["mochila"]), "escondeu", "perguntou o preço"]
assert (novo.le(novo.loja + 0x4C8, "<i"), novo.le(novo.loja + 0x4C4, "<i"), novo.le(novo.loja + 0x4CD, "<B")) == (20, 204, 1)
for como in (dict(cheias=["loja"], expansoes=4), dict(item=0), dict(mao=1), dict(perguntando=1), dict(esperando=1), dict(grade="exp1")):
    assert novo.na_mochila(LOJA, **como) == 0 and not novo.feito, como
    assert novo.le(novo.loja + 0x4C8, "<i") == -1
assert novo.na_mochila(LOJA, proibido=1) == 1 and novo.feito == [("avisou", AVISO)]
print("ok da mochila para a loja pessoal: pergunta o preço antes de enviar; item proibido avisa; loja cheia ou pergunta aberta não faz nada")
print("TUDO OK")
