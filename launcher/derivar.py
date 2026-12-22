"""Receitas para o launcher montar, no PC do jogador, arquivos que derivam do cliente original.

O pacote do MuMain não tem licença publicada, então não redistribuímos nada dele. Cada receita diz de qual arquivo partir e
alterna trechos copiados desse arquivo ([início, tamanho]) com trechos nossos (texto em base64). O launcher confere o
sha256 da origem e do resultado.
"""
import base64
import hashlib


def sha(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


def receita(origem: str, destino: str, antes: bytes, trocas: list[tuple[int, int, bytes]]) -> tuple[dict, bytes]:
    """trocas: (posição, quantos bytes saem, bytes que entram), em ordem e sem sobreposição."""
    passos, partes, fim = [], [], 0
    for posicao, saem, entram in trocas:
        assert fim <= posicao <= len(antes), (destino, posicao)
        if posicao > fim:
            passos.append([fim, posicao - fim])
            partes.append(antes[fim:posicao])
        if entram:
            passos.append(base64.b64encode(entram).decode())
            partes.append(entram)
        fim = posicao + saem
    if fim < len(antes):
        passos.append([fim, len(antes) - fim])
        partes.append(antes[fim:])
    depois = b"".join(partes)
    return {"origem": origem, "destino": destino, "sha256_origem": sha(antes), "sha256": sha(depois), "passos": passos}, depois


def linhas_trocadas(antes: bytes, depois: bytes) -> list[tuple[int, int, bytes]]:
    a, d = antes.splitlines(True), depois.splitlines(True)
    assert len(a) == len(d)
    trocas, posicao = [], 0
    for x, y in zip(a, d):
        if x != y:
            trocas.append((posicao, len(x), y))
        posicao += len(x)
    return trocas
