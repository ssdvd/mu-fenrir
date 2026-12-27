"""Põe os nossos textos dentro do Main.exe, sem recompilar.

Os textos do jogo ficam em tabelas geradas pelo ResxGen do MuMain: uma linha por texto, com o endereço da variável e um
ponteiro para o texto em cada idioma. Acrescentamos uma seção com os textos novos e apontamos a coluna do português para ela.
Os ponteiros já estão na tabela de realocação do programa, então o endereço base aleatório continua funcionando.
"""
import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

IDIOMAS = 12  # en, de, es, id, ja, pl, pt, ru, tl, uk, zh-CN, zh-TW
PORTUGUES = 6
LINHA = 8 * (1 + IDIOMAS)


MARCADOR = re.compile(r"%([-+ #0]*\d*(?:\.\d+)?)(ll|l|h)?([a-zA-Z%])")


def largo(texto: str) -> str:
    """O gerador troca %s por %ls, porque os textos são de 16 bits. Sem isso o jogo leria o nome errado."""
    return MARCADOR.sub(lambda m: f"%{m[1]}ls" if m[3] in "sS" and not m[2] else m[0], texto)


def marcadores(texto: str) -> list[str]:
    return [m for m in ("".join(x) for x in MARCADOR.findall(largo(texto))) if not m.startswith(" ")]  # "0 % mantém" é só porcentagem


def ler_resx(caminho: Path) -> dict[str, str]:
    return {x.get("name"): x.find("value").text or "" for x in ET.parse(caminho).getroot().iter("data")}


class Programa:
    def __init__(self, dados: bytes):
        self.dados = dados
        pe = struct.unpack_from("<I", dados, 0x3C)[0]
        self.n_secoes, = struct.unpack_from("<H", dados, pe + 6)
        self.pos_n_secoes, self.opcional = pe + 6, pe + 24
        self.base, = struct.unpack_from("<Q", dados, self.opcional + 24)
        self.alinha_mem, self.alinha_arq = struct.unpack_from("<II", dados, self.opcional + 32)
        self.tamanho_imagem, self.cabecalho = struct.unpack_from("<II", dados, self.opcional + 56)
        self.tabela = self.opcional + struct.unpack_from("<H", dados, pe + 20)[0]
        self.secoes = [struct.unpack_from("<IIII", dados, self.tabela + 40 * i + 8) for i in range(self.n_secoes)]

    def endereco(self, posicao: int) -> int | None:
        return next((self.base + va + posicao - rp for _, va, rs, rp in self.secoes if rp <= posicao < rp + rs), None)

    def posicao(self, endereco: int) -> int | None:
        r = endereco - self.base
        return next((r - va + rp for _, va, rs, rp in self.secoes if va <= r < va + rs), None)

    def texto(self, endereco: int) -> str | None:
        inicio = self.posicao(endereco)
        if inicio is None:
            return None
        fim = inicio
        while self.dados[fim:fim + 2] != b"\0\0":
            fim += 2
        return self.dados[inicio:fim].decode("utf-16le")

    def achar_tabela(self, ingles: dict[str, str]) -> int:
        """Posição do primeiro texto em inglês. Confere todas as linhas, para nunca trocar o texto errado."""
        textos = [largo(t) for t in ingles.values()]
        alvo, posicao = (textos[0] + "\0").encode("utf-16le"), -1
        while (posicao := self.dados.find(alvo, posicao + 1)) >= 0:
            if self.endereco(posicao) is None:
                continue
            ponteiro, h = struct.pack("<Q", self.endereco(posicao)), -1
            while (h := self.dados.find(ponteiro, h + 1)) >= 0:
                if all(self.texto(struct.unpack_from("<Q", self.dados, h + LINHA * i)[0]) == t for i, t in enumerate(textos[:40])):
                    assert all(self.texto(struct.unpack_from("<Q", self.dados, h + LINHA * i)[0]) == t for i, t in enumerate(textos))
                    return h
        raise ValueError("tabela de textos não encontrada: o programa do jogo mudou")


# Função que entra na sobra do .text e fica na frente de RenderInterface_SDL_GPU::SetTransform. As janelas são ampliadas e
# o texto desfaz essa ampliação, mas cai em posição quebrada (meio pixel) e sai borrado. Quando a escala final é 1, ela
# arredonda a posição para o pixel inteiro e chama a original. Recebe rcx = objeto, rdx = matriz (ou nulo); copia a matriz.
NITIDO = bytes.fromhex(
    "4885d274654883ec68"  # nulo: segue direto; reserva a pilha
    "0f10020f114424200f1042100f114424300f1042200f114424400f1042300f11442450"  # copia os 16 números
    "8b022d00807f3f3d00c0000077218b42142d00807f3f3d00c000007712"  # escala x e y entre 0,998 e 1,002?
    "f30f7e4230660f5bc00f5bc0660fd6442450"  # arredonda a posição x e y
    "488d542420e8000000004883c468c3e900000000"  # chama a original
)


def nitidez(p: "Programa", dados: bytes) -> list[tuple[int, int, bytes]]:
    nome = dados.index(b".?AVRmlUiRenderInterface@@") - 16
    alvo, i = struct.pack("<I", p.endereco(nome) - p.base), -1
    while True:  # localizador da classe: assinatura 1, tipo na posição 12 e o próprio endereço na 20
        i = dados.index(alvo, i + 1)
        if dados[i - 12:i - 8] == b"\1\0\0\0" and p.endereco(i - 12) == p.base + struct.unpack_from("<I", dados, i + 8)[0]:
            break
    casa = dados.index(struct.pack("<Q", p.endereco(i - 12))) + 8 + 8 * 11
    original = struct.unpack_from("<Q", dados, casa)[0]
    assert dados[p.posicao(original):][:24].hex() == "40534881ecb0000000488b05b00502024833c448898424a0"
    virtual, _, tamanho, inicio = struct.unpack_from("<4I", dados, p.tabela + 8)
    assert dados[p.tabela:p.tabela + 5] == b".text"
    livre = inicio + (virtual + 31 & ~15)
    assert livre + len(NITIDO) <= inicio + tamanho and not any(dados[inicio + virtual:inicio + tamanho])
    aqui, codigo = p.endereco(livre), bytearray(NITIDO)
    for onde in (0x61, 0x6B):
        struct.pack_into("<i", codigo, onde, original - (aqui + onde + 4))
    return [(livre, len(codigo), bytes(codigo)), (casa, 8, struct.pack("<Q", aqui))]


# Mapa do TAB e minimapa. O jogo só mostrava o mapa com o TAB aberto e o esticava conforme a largura da tela. Agora a tela do
# mapa fica sempre ligada e ganha a classe "aberto" enquanto o TAB está aberto (o minimapa é a mesma tela, sem a classe).
# Com o TAB fechado, tira a posição do "painel", que é o que o mouse arrasta: o mapa abre sempre no personagem.
# Recebe rbx = CMiniMap e rax = tabela de funções dele.
MAPA_ABERTO = bytes.fromhex(
    "4883ec58ff50308844244031d2488d8bf85a0000e80000000048894424484889c148ba61626572746f0000488954242048c74424300600000048"
    "c74424380f000000488d542420440fb6442440e800000000807c2440007556488b4c244848ba7061696e656c0000488954242048c74424300600"
    "000048c74424380f000000488d542420e8000000004885c0742148894424484889c1ba17000000e800000000488b4c2448ba1a000000e8000000"
    "004883c458c3"
)
# No lugar de ScreenOverlayTransform nas contas do mapa: a mesma escala na horizontal e na vertical, metade da original,
# com o desvio que mantém o nome dos pontos embaixo do mouse. Recebe rcx = resultado, edx = largura, r8d = altura.
MAPA_ESCALA = bytes.fromhex(
    "4883ec28895424304489442434e800000000f30f105004ba0000003f660f6ee2f30f59d4f30f1110f30f115004"
    "ba00002044660f6edaf30f59daf30f2a442430f30f5cc3f30f59c4f30f114008"  # desvio x = (largura - 640 * escala) / 2
    "ba0000f043660f6edaf30f59daf30f2a442434f30f5cc3f30f59c4f30f11400c4883c428c3"  # desvio y = (altura - 480 * escala) / 2
)
# A mesma escala, para achar o nome debaixo do mouse: o desvio vem de onde o "centro" do mapa está agora na tela, então o
# nome continua certo com o mapa arrastado. Antes disso, se o arrasto levou o meio do quadro para fora do losango do mapa
# (|x| + |y| até o centro dele maior que meia diagonal), traz o "painel" de volta para a beirada.
# Só vale com o "painel" arrastado (com "left" próprio): na primeira abertura a tela ainda não foi montada, a posição lida é zero,
# e o mapa ia parar longe do personagem. Recebe também rsi = CMiniMap.
MAPA_NOMES = bytes.fromhex(
    "5357554881ec900000004889cb89542468448944246ce80000000031d2488d8ef85a0000e8000000004885c00f847e0200004889c54889c148ba"
    "63656e74726f0000488954242048c74424300600000048c74424380f000000488d542420e8000000004885c00f84440200004889c74889e948ba"
    "7061696e656c0000488954242048c74424300600000048c74424380f000000488d542420e8000000004885c00f840a0200004889c54889e9ba1a"
    "000000e80000000048894424784889f9e800000000f30f114424704889f9e800000000f30f11442474488b0500000000f30f2a80b8010000f30f"
    "2a88b4010000b8de6b0d40660f6ed0f30f5913b800008043660f6ed8f30f5cd8f30f5cd9f30f59daf30f5cc1f30f59c2f30f585c2470f30f5844"
    "2474b80000003f660f6ee8f30f2a4c2468f30f59cdf30f5cd9f30f2a64246cf30f59e5f30f5cc40f28cb0f28e0660f76ed660f72d5010f54cd0f"
    "54e5f30f58ccb800008043660f6ee0f30f59e2b800004040660f6ee8f30f58ec0f2fcd0f86f300000048837c2478000f84e7000000f30f5ee1b8"
    "0000803f660f6ee8f30f5ce5f30f59dcf30f59c4f30f585c2470f30f115c2470f30f58442474f30f11442474f30f2dc38b4c2468d1e929c84189"
    "c048c7c0256470784889442460488d542460488d4c2440e8000000004889e948c7c26c656674488954242048c74424300400000048c74424380f"
    "000000488d5424204c8d442440e800000000f30f2d4424748b4c246cd1e929c84189c048c7c0256470784889442460488d542460488d4c2440e8"
    "000000004889e948c7c2746f7000488954242048c74424300300000048c74424380f000000488d5424204c8d442440e800000000b80000a04366"
    "0f6ec8f30f590bf30f10442470f30f5cc1f30f114308b800007043660f6ec8f30f590bf30f10442474f30f5cc1f30f11430c4889d84881c49000"
    "00005d5f5bc3"
)


def mapa(p: "Programa", dados: bytes) -> list[tuple[int, int, bytes]]:
    saida = []

    def trocar(endereco: int, antes: str, novo: bytes) -> None:
        onde, antes = p.posicao(endereco), bytes.fromhex(antes)
        assert dados[onde:onde + len(antes)] == antes and len(novo) <= len(antes), hex(endereco)
        saida.append((onde, len(antes), novo + b"\x90" * (len(antes) - len(novo))))

    def desvio(de: int, para: int) -> bytes:
        return b"\xe8" + struct.pack("<i", para - de - 5)

    documento, classe, escala = 0x140265080, 0x14158C780, 0x140227DF0
    procurar, tirar, esquerda, topo, propria = 0x141586200, 0x14158B9D0, 0x141585210, 0x1415852B0, 0x141586770  # propria: GetLocalProperty
    escrever, mudar, heroi = 0x141545520, 0x14158D0D0, 0x14AE30828  # CreateString, SetProperty e Hero
    # As funções novas ocupam o lugar de CMiniMap::SyncClips, que calculava recortes que a nossa tela não usa.
    aberto = 0x1403EB5B0
    uniforme = aberto + (len(MAPA_ABERTO) + 15 & ~15)
    nomes = uniforme + (len(MAPA_ESCALA) + 15 & ~15)
    for inicio, funcao, chamadas in (
        (aberto, MAPA_ABERTO, (documento, classe, procurar, tirar, tirar)),
        (uniforme, MAPA_ESCALA, (escala,)),
        (nomes, MAPA_NOMES, (uniforme, documento, procurar, procurar, propria, esquerda, topo, escrever, mudar, escrever, mudar)),
    ):
        codigo, onde = bytearray(funcao), -1
        for alvo in chamadas:
            onde = codigo.index(b"\xe8\0\0\0\0", onde + 1)
            codigo[onde:onde + 5] = desvio(inicio + onde, alvo)
        if (onde := codigo.find(bytes.fromhex("488b0500000000"))) >= 0:
            struct.pack_into("<i", codigo, onde + 3, heroi - (inicio + onde + 7))
        assert b"\xe8\0\0\0\0" not in codigo and inicio + len(codigo) < 0x1403EBB70
        saida.append((p.posicao(inicio), len(codigo), bytes(codigo)))
    trocar(0x1403ED1F9, "e8b2e3ffff", b"")  # a chamada de SyncClips

    trocar(0x1403ED17C, "ff503084c07415", desvio(0x1403ED17C, aberto))  # CMiniMap::Update
    trocar(0x1403EC077, "e874bde3ff", desvio(0x1403EC077, uniforme))  # CMiniMap::SyncMap
    trocar(0x1403EBC07, "e8e4c1e3ff", desvio(0x1403EBC07, nomes))  # CMiniMap::SyncHint
    # O original desenha cada ponto 25 pixels à direita do lugar certo.
    trocar(0x1403E3522, "f30f5815922d7d01", b"")
    trocar(0x1403E3A5B, "f30f102d59287d01", bytes.fromhex("0f57ed"))
    # O nome só aparecia com o mouse em um quarto do ponto. Agora vale o ponto todo; nos portais, que giram, a volta do canto.
    trocar(0x1403E3BC9, "740cf3410f5cd3f3410f5ccbeb04450f28fb", bytes.fromhex("7410f3410f5cd7f3410f5ccff3450f58ff"))
    return saida


# Pontos por valor na janela de atributos. A tela chama o mesmo clique do botão +, mas com atributo + 8 * quantidade. Do 0 ao 4 o
# clique segue como sempre; acima disso, esta função manda "/add str 500" ao servidor, que confere os pontos e o limite.
# Entra na sobra do .text. Recebe edx = número da tela e ecx = quantos atributos a classe tem (4 ou 5).
SOMAR = bytes.fromhex(
    "4883c428c3"  # saída: desfaz a pilha da original e volta
    "89d083e00739c873f2c1ea0374ed81faffff000077e5"  # separa atributo e quantidade (1 a 65.535, o que só o botão "Ver tudo" manda); inválido sai
    "488d0d00000000660f6e4114660f6e0c81660f62c10f57c9660f60c1"  # "/add str" em 16 bits
    "4883ec404c8d44243e6641832000926a0a5999f7f183c2304983e8026641891085c075ee"  # quantidade em dígitos, de trás para a frente
    "4983e812410f11006641c740102000"  # junta as duas partes
    "488b0d00000000488b4910488b15000000004883c25ee8000000004883c440e900000000"  # SendPublicChatMessage e o som do clique
)
SOMAR_NOMES = b" str agi vit ene cmd/add"


def somar(p: "Programa", dados: bytes, livre: int, nomes: int) -> list[tuple[int, int, bytes]]:
    virtual, _, tamanho, inicio = struct.unpack_from("<4I", dados, p.tabela + 8)
    assert inicio + virtual <= livre and livre + len(SOMAR) <= inicio + tamanho and not any(dados[livre:livre + len(SOMAR)])
    aqui, codigo, clique = p.endereco(livre), bytearray(SOMAR), 0x1405C6951
    conexao, heroi, enviar, som = 0x14ABF0130, 0x14AE30828, 0x140A72980, 0x1405C6972
    for antes, alvo in (("488d0d", nomes), ("488b0d", conexao), ("488b15", heroi), ("5ee8", enviar), ("40e9", som)):
        antes = bytes.fromhex(antes)
        assert codigo.count(antes + bytes(4)) == 1
        onde = codigo.index(antes + bytes(4)) + len(antes)
        struct.pack_into("<i", codigo, onde, alvo - (aqui + onde + 4))
    casa = p.posicao(clique)
    assert dados[casa:casa + 28].hex() == "837c2438007c2d394c24387d27488b0dcb97620a8b542438488b4910"
    sem_pontos = p.posicao(0x1405C692E)
    assert dados[sem_pontos:sem_pontos + 2].hex() == "7655"  # jbe: sai se não há pontos
    # mov edx, [número]; cmp edx, ecx; jae função nova (o negativo, sem sinal, também vai para lá e sai).
    return [(livre, len(codigo), bytes(codigo)),
            (casa, 13, bytes.fromhex("8b5424383bd10f83") + struct.pack("<i", aqui + 5 - (clique + 12)) + b"\x90"),
            # Sem pontos livres o clique parava aqui, e o botão "Ver tudo" tem de abrir sempre. O + some sem pontos, e o servidor confere.
            (sem_pontos, 2, b"\x90\x90")]


def pilhas(p: "Programa", dados: bytes) -> list[tuple[int, int, bytes]]:
    """Arrastar uma pilha de poções sobre outra: o cliente só junta se as duas tiverem menos de 3 (ou 250). O servidor aceita 255."""
    saida = []
    for endereco, antes in ((0x1403AE854, "4080fdfa733b4080fefa"), (0x1403AE885, "4080fd03730a4080fe03"), (0x1403AE8B3, "4080fd03730a4080fe03")):
        casa = p.posicao(endereco)
        assert dados[casa:casa + 10].hex() == antes
        saida += [(casa + 3, 1, b"\xff"), (casa + 9, 1, b"\xff")]
    return saida


# O círculo no chão ao subir de nível nasce com tamanho quase zero. Nos gráficos melhorados o jogo lia ali a versão reduzida da
# textura, que não tem a borda preta, e pintava de claro os 3 x 3 ladrilhos em volta do personagem: um quadrado. O jogo só usa as
# versões reduzidas nas pastas de Data que ele conhece (Effect, Player...). Com ".\" na frente, o arquivo é o mesmo e o filtro não entra.
ANEL = "Effect\\Magic_Ground2.jpg"


# Avisos escritos direto no código do jogo, fora das tabelas de idioma. A tradução entra por cima, então não pode ser mais comprida.
FRASES = {
    "You already reached maximum Level.": "Você já está no nível máximo.",
    "You already reached maximum master Level.": "Você já está no nível de mestre máximo.",
    "You need to kill stronger monsters to gain master experience.": "Cace monstros mais fortes para ganhar experiência de mestre.",
}


def frases(dados: bytes) -> list[tuple[int, int, bytes]]:
    saida = []
    for ingles, portugues in FRASES.items():
        antes, depois = (f"{t}\0".encode("utf-16-le") for t in (ingles, portugues))
        assert dados.count(antes) == 1 and len(depois) <= len(antes), ingles
        saida.append((dados.index(antes), len(antes), depois.ljust(len(antes), b"\0")))
    return saida


def anel(p: "Programa", dados: bytes, novo: int) -> list[tuple[int, int, bytes]]:
    """Aponta a carga da textura para o nome novo, que fica no endereço dado."""
    antigo, chamada = (ANEL + "\0").encode("utf-16le"), 0x1409AEB8A
    assert dados.count(antigo) == 1
    casa = p.posicao(chamada)
    assert dados[casa:casa + 7] == b"\x48\x8d\x0d" + struct.pack("<i", p.endereco(dados.index(antigo)) - (chamada + 7))
    return [(casa + 3, 4, struct.pack("<i", novo - (chamada + 7)))]


# Tempo que falta no pé de cada ícone de efeito. Fica no lugar de BuildIconDecorator em CBuffStrip::SyncRmlModel: chama a original,
# que devolve image(atlas1-55), e acrescenta o fecho do ícone e o tempo, se houver: "></i><b class="n4">0:08</b>. Com hora são
# duas linhas (1h e 05:30), para caber no ícone. O buff_strip.rml do tema monta a tela com isso. Fonte comentada em launcher/codigo/contador.s. Recebe rcx = retorno, edx = efeito.
CONTADOR = bytes.fromhex(
    "5356574883ec704889cb89d6e800000000e8000000004889c1488d5424204189f0e800000000807c2428000f84c7000000488b4424204885c00f"
    "84b90000004805e703000031d2b9e803000048f7f1488d7c24604989f9c7073c2f623e41bb0a0000006a02415a31d26a3c5948f7f14989c089d0"
    "31d241f7f3043080c2304883ef03c6073a8847018857024c89c041ffca75d44885c0750d48ffc7803f30752b48ffc7eb264883ef05c707683c62"
    "7266c747042f3e31d249f7f380c23048ffcf88174885c075eeb068eb074489c829f804300f10053d0000008b0d470000004883ef140f1107894f"
    "108847114889fa4d8d41044929f8eb0b488d15170000006a0641584889d9e8000000004889d84883c4705f5e5bc3223e3c2f693e3c6220636c61"
    "73733d226e30223e"
)
# Como desfazer a pilha do CONTADOR se algo falhar dentro dele: três registradores guardados e 0x70 bytes reservados.
CONTADOR_PILHA = bytes.fromhex("0107040007d2037002600130")


# A janela da máquina do caos sabia mostrar "50% + 5%", com o bônus que o servidor manda, mas só nos convites de evento (opção "F" da receita).
# Sem esse salto, mostra em qualquer combinação: é assim que a chance do VIP aparece (publico/jogo/trava/MaquinaDoCaos.cs).
def soma_na_janela(p: "Programa", dados: bytes) -> list[tuple[int, int, bytes]]:
    casa = p.posicao(0x14038407E)  # em CMixInventory::SyncRmlModel
    assert dados[casa:casa + 14].hex() == "80b848010000467545498bcee861", "o programa do jogo mudou"  # cmp byte [rax+148h], 'F'; jne
    return [(casa + 7, 2, b"\x90\x90")]


def contador(p: "Programa", dados: bytes, aqui: int) -> tuple[bytes, list[tuple[int, int, bytes]], bytes]:
    """Devolve o código para o endereço dado, a troca no programa original e a pilha."""
    icone, chamada, onde, codigo = 0x1404553D0, 0x1404570FA, -1, bytearray(CONTADOR)
    # Começo de cada função chamada, para nunca chamar o lugar errado: controle, falta e juntar.
    for alvo, comeco in ((icone, "48895c24184889742420555741544156"), (0x140E09D00, "488b0521598f0a488b4018c3"),
                         (0x140994300, "48895c2408574883ec20488bfa488b51"), (0x1400F14D0, "4889742418574883ec30488bf9498bf0")):
        assert dados[p.posicao(alvo):][:len(comeco) // 2].hex() == comeco, hex(alvo)
        onde = codigo.index(b"\xe8\0\0\0\0", onde + 1)
        struct.pack_into("<i", codigo, onde + 1, alvo - (aqui + onde + 5))
    assert b"\xe8\0\0\0\0" not in codigo
    casa = p.posicao(chamada)
    assert dados[casa - 7:casa + 9].hex() == "8b5310488d4dc7e8d1e2ffff488d4de7"
    return bytes(codigo), [(casa + 1, 4, struct.pack("<i", aqui - (chamada + 5)))], CONTADOR_PILHA


# Tecla H: a janela de eventos. O código vem de launcher/codigo/eventos.c, montado em eventos.json por launcher/codigo/montar.py.
# Endereço de cada função do jogo que ele chama e os primeiros bytes dela, para nunca chamar o lugar errado.
DO_JOGO = {
    "AddFromPacket": (0x140986610, "48895c24205556574154415541564157"), "OpenningProcess": (0x14052C820, "40534883ec20488bd9e872030000488b"),
    "GetPlacedDocument": (0x14052BBF0, "4881c1d800000033d2e98294d3ffcccc"), "IsPress": (0x140550AF0, "40534883ec204863d9e832ffffff803c"),
    "GetInstance": (0x140544F10, "4883ec288b0d56541c0b65488b042558"), "GetWindow": (0x140545090, "488b8168010000c3"), "IsVisible": (0x140546430, "488b094885c90f85748a000032c0c3cc"),
    "Hide": (0x1405454D0, "48895c2408574883ec20488bd98bfa48"), "Show": (0x1405488D0, "48896c2418564883ec208bea488bf1e8"),
    "GetElementById": (0x141586200, "4c8b52184c8bc14c8b4a10488bc24983"), "SetClass": (0x14158C780, "40534883ec20488bd9488b8980010000"),
    "IsClassSet": (0x141588410, "488b89800100004883c138e970de0700"), "SetInnerRML": (0x14158C9D0, "48895c2410574883ec20488bfa488bd9"),
    "Novo": (0x141791F20, "40534883ec20488bd9e8722300004885"), "Apagar": (0x1417930E0, "e9b5110000"), "PlayBuffer": (0x140F59C20, "40535556574883ec288be9418bf8488d"),
    "SendPublicChatMessage": (0x140A72980, "48895c24084889742410574883ec2049"), "SocketClient": (0x14ABF0130, None), "Hero": (0x14AE30828, None),
}
EVENTOS = json.loads((Path(__file__).parent / "codigo/eventos.json").read_text(encoding="utf-8"))


def evento(funcao: str, chamada: int, no_lugar_de: str):
    """Um bloco para CODIGO_NOVO: a função de eventos.c que passa a atender a chamada, no lugar de uma do jogo."""
    def bloco(p: "Programa", dados: bytes, aqui: int) -> tuple[bytes, list[tuple[int, int, bytes]], bytes]:
        parte = EVENTOS[funcao]
        codigo = bytearray.fromhex(parte["codigo"])
        for onde, nome in parte["trocas"]:
            alvo, comeco = DO_JOGO[nome]
            assert comeco is None or dados[p.posicao(alvo):].startswith(bytes.fromhex(comeco)), nome
            struct.pack_into("<i", codigo, onde, alvo - (aqui + onde + 4))
        casa = p.posicao(chamada)
        assert dados[casa:casa + 5] == b"\xe8" + struct.pack("<i", DO_JOGO[no_lugar_de][0] - (chamada + 5)), funcao
        return bytes(codigo), [(casa + 1, 4, struct.pack("<i", aqui - (chamada + 5)))], bytes.fromhex(parte["pilha"])
    return bloco


# Tecla F1: o guia (launcher/ajuda.py). A janela original tem duas páginas, e o F1 passava para a segunda antes de fechar: agora fecha
# logo. E o X do canto fecha também: launcher/codigo/ajuda.c responde no lugar da pergunta "apertou Esc?".
GUIA = json.loads((Path(__file__).parent / "codigo/ajuda.json").read_text(encoding="utf-8"))["fechar"]
DO_GUIA = {"IsPress": DO_JOGO["IsPress"], "GetElementById": DO_JOGO["GetElementById"],
           "DocumentoDaVista": (0x140265080, "48895c2408574883ec204c8bca488bf9"), "IsPseudoClassSet": (0x141588630, "488b89800100004883c138e930dd0700")}


def guia(p: "Programa", dados: bytes, aqui: int) -> tuple[bytes, list[tuple[int, int, bytes]], bytes]:
    codigo, janela = bytearray.fromhex(GUIA["codigo"]), 0x1404E9D00
    for onde, nome in GUIA["trocas"]:
        alvo, comeco = DO_GUIA[nome]
        assert dados[p.posicao(alvo):].startswith(bytes.fromhex(comeco)), nome
        struct.pack_into("<i", codigo, onde, alvo - (aqui + onde + 4))
    casa = p.posicao(janela)
    # rbx é a janela. Em +0x38, "se ainda há página, não feche"; em +0x63, IsPress(VK_ESCAPE).
    assert dados[casa:casa + 9].hex() == "40534883ec20488bd9" and dados[casa + 0x2d:casa + 0x3a].hex() == "8b4330ffc089433083f8027c21"
    assert dados[casa + 0x63:casa + 0x71] == bytes.fromhex("b91b000000e8") + struct.pack("<i", DO_JOGO["IsPress"][0] - (janela + 0x6d)) + bytes.fromhex("3c0174c9")
    chamada = b"\x48\x8b\xcb\xe8" + struct.pack("<i", aqui - (janela + 0x6b)) + b"\x66\x90"
    return bytes(codigo), [(casa + 0x38, 2, b"\x90\x90"), (casa + 0x63, 10, chamada)], bytes.fromhex(GUIA["pilha"])


# Buffs do MU Helper: launcher/codigo/helper.c. "buff" atende as duas chamadas de CMuHelper::BuffTarget, dentro de Buff, e não lança o que
# já está ativo. "mirar" atende CheckTarget em ExecuteSkill, AttackRagefighter, AttackElf e AttackWizard: buff em si mesmo sai sem andar.
HELPER = json.loads((Path(__file__).parent / "codigo/helper.json").read_text(encoding="utf-8"))
DO_HELPER = {"BuffTarget": (0x14086FFB0, "40535556574883ec28418be8488bfa48"), "isBuff": (0x14099A520, "4883791000743a4c8b4108498bc8498b"), "Hero": DO_JOGO["Hero"],
             "CheckTarget": (0x14098D5D0, "48895c2408574883ec304863053b3b78"), "SetTargetTile": (0x14098DD00, "f30f1081fc010000f30f100d886d2201")}


def do_helper(funcao: str, no_lugar_de: str, chamadas: tuple[int, ...]):
    def bloco(p: "Programa", dados: bytes, aqui: int) -> tuple[bytes, list[tuple[int, int, bytes]], bytes]:
        parte, saida = HELPER[funcao], []
        codigo = bytearray.fromhex(parte["codigo"])
        for onde, nome in parte["trocas"]:
            alvo, comeco = DO_HELPER[nome]
            assert comeco is None or dados[p.posicao(alvo):].startswith(bytes.fromhex(comeco)), nome
            struct.pack_into("<i", codigo, onde, alvo - (aqui + onde + 4))
        for chamada in chamadas:
            casa = p.posicao(chamada)
            assert dados[casa:casa + 5] == b"\xe8" + struct.pack("<i", DO_HELPER[no_lugar_de][0] - (chamada + 5)), hex(chamada)
            saida.append((casa + 1, 4, struct.pack("<i", aqui - (chamada + 5))))
        return bytes(codigo), saida, bytes.fromhex(parte["pilha"])
    return bloco


# Trava ao abrir e fechar janela: launcher/codigo/espaco.c atende as quatro chamadas de Element::SetProperty em PublishWorkspaceBounds.
ESPACO = json.loads((Path(__file__).parent / "codigo/espaco.json").read_text(encoding="utf-8"))["publicar"]
DO_ESPACO = {"SetProperty": (0x14158D0D0, "40535556574881ecd8000000498bd848"), "GetNumChildren": (0x141586840, "84d27411488b412033d2482b411848c1"),
             "GetChild": (0x141585D60, "85d2781b4c8b4118488b4920492bc848"), "GetTitle": (0x141574E00, "488d8188010000c3cccccccccccccccc"),
             "GetLocalProperty": (0x1415866C0, "48895c2408574883ec50488bf9488bda")}


def espaco(p: "Programa", dados: bytes, aqui: int) -> tuple[bytes, list[tuple[int, int, bytes]], bytes]:
    codigo, saida = bytearray.fromhex(ESPACO["codigo"]), []
    for onde, nome in ESPACO["trocas"]:
        alvo, comeco = DO_ESPACO[nome]
        assert dados[p.posicao(alvo):].startswith(bytes.fromhex(comeco)), nome
        struct.pack_into("<i", codigo, onde, alvo - (aqui + onde + 4))
    for chamada in (0x1402C4307, 0x1402C44AB, 0x1402C465B, 0x1402C4812):
        casa = p.posicao(chamada)
        assert dados[casa:casa + 5] == b"\xe8" + struct.pack("<i", DO_ESPACO["SetProperty"][0] - (chamada + 5)), hex(chamada)
        saida.append((casa + 1, 4, struct.pack("<i", aqui - (chamada + 5))))
    return bytes(codigo), saida, bytes.fromhex(ESPACO["pilha"])


def lista_de_itens(p: "Programa", dados: bytes) -> list[tuple[int, int, bytes]]:
    """Outros itens do MU Helper: ao salvar, o jogo apagava todo nome com 15 letras ou mais. Agora guarda as 15 primeiras, que é o que cabe,
    e elas bastam para achar o item: o helper procura o texto dentro do nome."""
    casa = p.posicao(0x14086C051)  # inc rax; test rax, ~16: apaga se wcstombs devolveu -1 (erro) ou 15. Fica só o erro.
    assert dados[casa:casa + 11].hex() == "48ffc048a9efffffff750f"
    return [(casa + 5, 1, b"\xff")]


def ligar(p: "Programa", dados: bytes, codigo: bytes, aqui: int, alvos: list[tuple[str, int, str]]) -> bytes:
    """Preenche os endereços que o código deixou zerados, na ordem. Cada alvo é (instrução, endereço, começo da função ou "")."""
    codigo, onde = bytearray(codigo), 0
    for instrucao, alvo, comeco in alvos:
        assert dados[p.posicao(alvo):][:len(comeco) // 2].hex() == comeco if comeco else p.base < alvo < p.base + p.tamanho_imagem, hex(alvo)
        onde = codigo.index(bytes.fromhex(instrucao) + bytes(4), onde) + len(instrucao) // 2
        struct.pack_into("<i", codigo, onde, alvo - (aqui + onde + 4))
        onde += 4
    return bytes(codigo)


# Abas do baú, botão do saldo e o de organizar o baú: o clique do botão de baú expandido passa a olhar o argumento que a tela manda. Fonte: codigo/abas.s.
ABAS = bytes.fromhex(
    "4883ec38498b09498b41084829c84883f828754a488d542420832200e8000000008b442420ffc883f80c732dc1e0044c8d053c0000004901c048"
    "8b0d000000004885c97414488b4910488b15000000004883c25ee8000000004883c438c34883c4384883ec28488b0500000000e9000000002f00"
    "62006100750020003100000000002f0062006100750020003200000000002f0062006100750020003300000000002f0062006100750020003400"
    "000000002f0062006100750020003500000000002f0062006100750020003600000000002f0062006100750020003700000000002f0062006100"
    "750020003800000000002f0062006100750020003900000000002f0062006100750020003100300000002f00730061006c0064006f0000000000"
    "2f006f007200670061006e0069007a0061007200200062006100750000000000"
)
ABAS_PILHA = bytes.fromhex("0104010004620000")  # reserva 0x38 bytes
# Número do baú aberto e janela de saldo: o pacote 0x82, que o jogo só anotava no log, passa a valer. Fonte: codigo/aviso_do_bau.s.
AVISO = bytes.fromhex(
    "535556574883ec480fb6410183f8040f82230100000fb6590383fb100f84af00000083f8060f820d0100008d43ff83f80a0f83010100000fb669"
    "04488b05000000004885c00f84ed0000008a4905884819e800000000488b88a00000004885c90f84d20000004883c15831d2e8000000004885c0"
    "0f84be0000004889c731f6b86261752d89d989f283fe0a720ab874656d2d89e983ea0affc2488944242039ca410f94c083c260885424246a0558"
    "48894424306a0f5848894424384889f9488d542420e800000000ffc683fe1472b0eb67e8000000004889c74889f96a6e5ae800000000488bbf68"
    "0100004885ff7448488b7740482b773848c1fe02ffce78384889f989f2e8000000004885c0742948b92f00230073006100483908751a48b96c00"
    "64006f00000048394808750a4889f989f2e8000000004883c4485f5e5d5bc3"
)
AVISO_PILHA = bytes.fromhex("01080500088204700360025001300000")  # quatro registradores guardados e 0x48 bytes reservados


def abas(p: "Programa", dados: bytes, aqui: int) -> tuple[bytes, list[tuple[int, int, bytes]], bytes]:
    clique = 0x1403576D0
    codigo = ligar(p, dados, ABAS, aqui, [
        ("e8", 0x14019C290, "4883ec28488b014883c0d64883f84b77"), ("488b0d", 0x14ABF0130, ""), ("488b15", 0x14AE30828, ""),
        ("e8", 0x140A72980, "48895c24084889742410574883ec2049"), ("488b05", 0x14AE30810, ""), ("e9", clique + 11, "8078190076")])
    casa = p.posicao(clique)
    assert dados[casa:casa + 11].hex() == "4883ec28488b053591ad0a"
    return codigo, [(casa, 11, b"\xe9" + struct.pack("<i", aqui - (clique + 5)) + b"\x90" * 6)], ABAS_PILHA


DEPOIS_DO_AVISO = 0x14081BBBA


def aviso_do_bau(p: "Programa", dados: bytes, aqui: int) -> tuple[bytes, list[tuple[int, int, bytes]], bytes]:
    # Existe uma ReceiveStorageExit solta em 0x1408447E0, mas ninguém a chama: o compilador a copiou para dentro de ProcessPacket, aqui.
    caso = 0x14081BBB2
    codigo = ligar(p, dados, AVISO, aqui, [
        ("488b05", 0x14AE30810, ""), ("e8", 0x140544F10, "4883ec288b0d56541c0b65488b042558"), ("e8", 0x140265080, "48895c2408574883ec204c8bca488bf9"),
        ("e8", 0x14158C780, "40534883ec20488bd9488b8980010000"), ("e8", 0x140544F10, "4883ec288b0d56541c0b65488b042558"), ("e8", 0x1405488D0, "48896c2418564883ec208bea488bf1e8"),
        ("e8", 0x14052BB10, "48895c2408574883ec20488bd985d278"), ("e8", 0x14052C860, "48895c241048896c2418565741544156")])
    casa = p.posicao(caso)
    assert dados[casa:casa + 25].hex() == "e8b94f5f004c8d054ae03c01ba02000000488bc8e8655e5f00"
    # mov rcx, r14 (o pacote); call aviso. Os 17 bytes que sobram do log são de da_pocao("estado").
    assert DEPOIS_DO_AVISO == caso + 8
    return codigo, [(casa, 8, bytes.fromhex("498bcee8") + struct.pack("<i", aqui - (caso + 8)))], AVISO_PILHA


# Poção automática no inventário e tempo do MU Helper no painel dele: launcher/codigo/pocao.c. "estado" é chamada no pacote 0x82, logo depois
# de aviso_do_bau, que não conhece o código 17; "clique", no lugar do clique de abrir o inventário expandido.
POCAO = json.loads((Path(__file__).parent / "codigo/pocao.json").read_text(encoding="utf-8"))
DA_POCAO = DO_JOGO | {"DocumentoDaVista": DO_GUIA["DocumentoDaVista"], "Toggle": (0x140549580, "48895c2408574883ec20488bd98bfa48"),
                      "GetInto": (0x14019C290, "4883ec28488b014883c0d64883f84b77")}


def da_pocao(funcao: str):
    def bloco(p: "Programa", dados: bytes, aqui: int) -> tuple[bytes, list[tuple[int, int, bytes]], bytes]:
        parte = POCAO[funcao]
        codigo = bytearray.fromhex(parte["codigo"])
        for onde, nome in parte["trocas"]:
            alvo, comeco = DA_POCAO[nome]
            assert comeco is None or dados[p.posicao(alvo):].startswith(bytes.fromhex(comeco)), nome
            struct.pack_into("<i", codigo, onde, alvo - (aqui + onde + 4))
        if funcao == "estado":
            troca = (p.posicao(DEPOIS_DO_AVISO), 17, bytes.fromhex("498bcee8") + struct.pack("<i", aqui - (DEPOIS_DO_AVISO + 8)) + b"\x90" * 9)  # mov rcx, r14; call
        else:
            clique = 0x140376E90
            casa = p.posicao(clique)
            # sub rsp, 28h; call GetInstance; mov rcx, rax; mov edx, 15 (o inventário expandido); add rsp, 28h; jmp Toggle
            assert dados[casa:casa + 26] == (b"\x48\x83\xec\x28\xe8" + struct.pack("<i", DO_JOGO["GetInstance"][0] - (clique + 9)) + bytes.fromhex("488bc8ba0f0000004883c428e9")
                                             + struct.pack("<i", DA_POCAO["Toggle"][0] - (clique + 26))), "o programa do jogo mudou"
            troca = (casa, 26, b"\xe9" + struct.pack("<i", aqui - (clique + 5)) + b"\xcc" * 21)
        return bytes(codigo), [troca], bytes.fromhex(parte["pilha"])
    return bloco


# Botão direito nas janelas de itens: launcher/codigo/clique.c. "tirar" atende o clique em um item da máquina, "vaga" acha o lugar também na
# mochila expandida e "clicar" põe o item na loja pessoal.
CLIQUE = json.loads((Path(__file__).parent / "codigo/clique.json").read_text(encoding="utf-8"))
DO_CLIQUE = {
    "GetInstance": DO_JOGO["GetInstance"], "IsVisible": DO_JOGO["IsVisible"], "GetMyInventory": (0x140545250, "488b4158c3"), "GetMyShop": (0x140545280, "488b81c0000000c3"),
    "GetSystemLog": (0x1405453B0, "488b4128c3"), "AddText": (0x140441810, "48895c2418555657415441554156"), "FindEmptySlot": (0x1403AFF90, "40535556574154415541564157"),
    "FindEmptySlotIncludingExtensions": (0x140372B00, "48895c2408574883ec20488b4938418b"), "AutoMoveItem": (0x14037F540, "40534881ec80000000488b05f058da01"),
    "HandleRightClick": (0x1403B7250, "48895c2408574883ec20488bf9488bda"), "GetPickedItem": (0x1403B0BC0, "488b0599d1de01c3"), "FindItemAtPointer": (0x1403B0290, "48895c2418574883ec30f30f1005"),
    "IsPersonalShopBan": (0x140956610, "40534883ec20488bd94885c9743d80b9"), "CreatePickedItem": (0x1403AFA40, "48895c24084889742410574883ec3041"),
    "RemoveItem": (0x1403B15B0, "48895c2408574883ec20488bf9488bda"), "HidePickedItem": (0x1403B0F50, "c6412000c3"), "GetSourceLinealPos": (0x1403B0CD0, "488b51104885d2741c488b49180fb681"),
    "ShowPersonalShopItemValueDialog": (0x14036A290, "4883ec58488b05a5abdb014833c44889"), "ItemAttribute": (0x14AE2F5B0, None), "EquipmentItem": (0x14AC52C8E, None),
    "NaoVaiParaALoja": (0x142097270, None),
}


def do_clique(funcao: str, chamada: int, no_lugar_de: str, instrucao: bytes = b"\xe8"):
    def bloco(p: "Programa", dados: bytes, aqui: int) -> tuple[bytes, list[tuple[int, int, bytes]], bytes]:
        parte, casa = CLIQUE[funcao], p.posicao(chamada)
        codigo = bytearray.fromhex(parte["codigo"])
        for onde, nome in parte["trocas"]:
            alvo, comeco = DO_CLIQUE[nome]
            assert comeco is None or dados[p.posicao(alvo):].startswith(bytes.fromhex(comeco)), nome
            struct.pack_into("<i", codigo, onde, alvo - (aqui + onde + 4))
        assert dados[casa:casa + 5] == instrucao + struct.pack("<i", DO_CLIQUE[no_lugar_de][0] - (chamada + 5)), hex(chamada)
        saida = [(casa + 1, 4, struct.pack("<i", aqui - (chamada + 5)))]
        if funcao == "vaga":  # logo depois vem CanMove, que confere o mesmo lugar, mas só na grade principal: vira mov al, 1
            assert dados[casa + 5:casa + 26].hex() == "8be885c0786e4c8bc38bd0488bcfe8ef49ffff84c0", "o programa do jogo mudou"
            saida.append((casa + 0x13, 5, bytes.fromhex("b001909090")))
        return bytes(codigo), saida, bytes.fromhex(parte["pilha"])
    return bloco


# Funções novas que não cabem na sobra do .text. Todas ficam na seção .fcodigo, que o jogo pode ler e executar, nunca escrever.
# Cada função daqui recebe (programa, dados, endereço) e devolve (código, trocas no programa, informação da pilha ou b"").
CODIGO_NOVO = [
    contador, abas, aviso_do_bau,
    evento("tecla", 0x14042CA1F, "IsPress"),  # em CHotKey::UpdateKeyEvent, logo antes de olhar a tecla M
    evento("abrir", 0x140548DF3, "OpenningProcess"),  # em CSystem::Show
    evento("lista", 0x14081C023, "AddFromPacket"),  # na chegada da lista de comandos
    guia,
    do_helper("buff", "BuffTarget", (0x14086FEC8, 0x14086FF32)),  # companheiro do grupo e o próprio personagem
    do_helper("mirar", "CheckTarget", (0x140988720, 0x140988C52, 0x14098E323, 0x14099137C)),
    da_pocao("estado"), da_pocao("clique"),
    espaco,
    do_clique("tirar", 0x14038641B, "AutoMoveItem"),  # em CMixInventory::UpdateMouseEvent
    do_clique("vaga", 0x1403BA599, "FindEmptySlot"),  # em AutoMoveItemAtCursor
    do_clique("clicar", 0x1403B6B9D, "HandleRightClick", b"\xe9"),  # em CInventoryActionController::HandleInventoryActions
]


def secao_de_codigo(p: "Programa", dados: bytes, rva: int) -> tuple[bytes, list[tuple[int, int, bytes]]]:
    secao, saida, pilhas = bytearray(), [], []
    for funcao in CODIGO_NOVO:
        secao += b"\xcc" * (-len(secao) % 16)
        inicio = rva + len(secao)
        codigo, trocas_dela, pilha = funcao(p, dados, p.base + inicio)
        secao += codigo
        saida += trocas_dela
        if pilha:
            secao += b"\xcc" * (-len(secao) % 4)
            pilhas.append((inicio, inicio + len(codigo), rva + len(secao)))
            secao += pilha

    # A tabela .pdata diz ao Windows como desfazer a pilha de cada função. É em ordem de endereço, e as nossas são as últimas.
    if pilhas:
        i = next(i for i in range(p.n_secoes) if dados[p.tabela + 40 * i:][:8] == b".pdata\0\0")
        (virtual, va, bruto, inicio), diretorio = p.secoes[i], p.opcional + 112 + 8 * 3
        assert struct.unpack_from("<II", dados, diretorio) == (va, virtual) and virtual % 12 == 0
        novas = b"".join(struct.pack("<III", *x) for x in pilhas)
        assert virtual + len(novas) <= bruto and not any(dados[inicio + virtual:inicio + bruto])
        assert struct.unpack_from("<I", dados, inicio + virtual - 12)[0] < pilhas[0][0]
        novo_tamanho = struct.pack("<I", virtual + len(novas))
        saida += [(inicio + virtual, len(novas), novas), (diretorio + 4, 4, novo_tamanho), (p.tabela + 40 * i + 8, 4, novo_tamanho)]
    return bytes(secao), saida


def trocas(dados: bytes, localizacao: Path, textos: Path) -> list[tuple[int, int, bytes]]:
    p, saida, blocos, tamanho = Programa(dados), [], bytearray(), {}
    rva = -(-p.tamanho_imagem // p.alinha_mem) * p.alinha_mem
    for grupo, arquivo in (("Game", "jogo.json"), ("Dialog", "falas.json")):
        ingles = ler_resx(localizacao / f"{grupo}.en.resx")
        tabela, chaves = p.achar_tabela(ingles), list(ingles)
        atuais = ler_resx(localizacao / f"{grupo}.pt.resx")
        for i, chave in enumerate(chaves):  # confere que a coluna é mesmo a do português
            assert p.texto(struct.unpack_from("<Q", dados, tabela + LINHA * i + 8 * PORTUGUES)[0]) == largo(atuais.get(chave, ingles[chave]))
        for chave, texto in json.loads((textos / arquivo).read_text(encoding="utf-8")).items():
            assert marcadores(texto) == marcadores(ingles[chave]), f"marcadores diferentes: {ingles[chave]!r} e {texto!r}"
            texto = largo(texto)
            if texto not in tamanho:
                tamanho[texto] = len(blocos)
                blocos += (texto + "\0").encode("utf-16le")
            saida.append((tabela + LINHA * chaves.index(chave) + 8 * PORTUGUES, 8, struct.pack("<Q", p.base + rva + tamanho[texto])))

    do_texto = nitidez(p, dados)
    saida += do_texto
    saida += mapa(p, dados)
    saida += pilhas(p, dados)
    saida += lista_de_itens(p, dados)
    saida += frases(dados)
    saida += soma_na_janela(p, dados)
    saida += somar(p, dados, do_texto[0][0] + (len(NITIDO) + 15 & ~15), p.base + rva + len(blocos))
    blocos += SOMAR_NOMES
    blocos += bytes(len(blocos) % 2)
    saida += anel(p, dados, p.base + rva + len(blocos))
    blocos += (".\\" + ANEL + "\0").encode("utf-16le")

    titulo = b"\0MU Online\0"
    assert dados.count(titulo) == 1
    saida.append((dados.index(titulo) + 1, 9, b"MU Fenrir"))

    # O tempo de recarga na dica das habilidades não passa pela tradução: fica fixo no programa. O novo cabe no mesmo lugar.
    antes, novo = (f"{x}\0".encode("utf-16le") for x in ("Cooldown: %.1f sec", "Recarga: %.1f s"))
    assert dados.count(antes) == 1
    saida.append((dados.index(antes), len(antes), novo.ljust(len(antes), b"\0")))

    # Duas seções novas, logo depois das existentes: .fenrir com os textos (só leitura) e .fcodigo com as funções (leitura e execução).
    paginas = lambda n: -(-n // p.alinha_mem) * p.alinha_mem  # noqa: E731
    codigo, do_codigo = secao_de_codigo(p, dados, rva + paginas(len(blocos)))
    saida += do_codigo
    livre = p.tabela + 40 * p.n_secoes
    assert livre + 80 <= p.cabecalho and not any(dados[livre:livre + 80])
    assert len(dados) % p.alinha_arq == 0
    cabecalhos, corpo = b"", b""
    for nome, conteudo, acesso in ((b".fenrir", bytes(blocos), 0x40000040), (b".fcodigo", codigo, 0x60000020)):
        cheio = conteudo + bytes(-len(conteudo) % p.alinha_arq)
        cabecalhos += struct.pack("<8sIIIIIIHHI", nome, len(conteudo), rva, len(cheio), len(dados) + len(corpo), 0, 0, 0, 0, acesso)
        corpo += cheio
        rva += paginas(len(conteudo))
    saida += [
        (p.pos_n_secoes, 2, struct.pack("<H", p.n_secoes + 2)),
        (p.opcional + 56, 4, struct.pack("<I", rva)),
        (livre, 80, cabecalhos),
        (len(dados), 0, corpo),
    ]
    return sorted(saida)
