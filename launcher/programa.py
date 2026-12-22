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

    saida += nitidez(p, dados)

    titulo = b"\0MU Online\0"
    assert dados.count(titulo) == 1
    saida.append((dados.index(titulo) + 1, 9, b"MU Fenrir"))

    # Cabeçalho da seção nova, logo depois das existentes.
    livre = p.tabela + 40 * p.n_secoes
    assert livre + 40 <= p.cabecalho and not any(dados[livre:livre + 40])
    assert len(dados) % p.alinha_arq == 0
    blocos_n = len(blocos)
    blocos += bytes(-blocos_n % p.alinha_arq)
    saida += [
        (p.pos_n_secoes, 2, struct.pack("<H", p.n_secoes + 1)),
        (p.opcional + 56, 4, struct.pack("<I", rva + -(-blocos_n // p.alinha_mem) * p.alinha_mem)),
        (livre, 40, struct.pack("<8sIIIIIIHHI", b".fenrir", blocos_n, rva, len(blocos), len(dados), 0, 0, 0, 0, 0x40000040)),
        (len(dados), 0, bytes(blocos)),
    ]
    return sorted(saida)
