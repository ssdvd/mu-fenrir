"""Monta <nome>.c em <nome>.json: os bytes de cada função, onde entram os endereços das que ela chama e a informação da pilha.

Uso: python launcher/codigo/montar.py eventos. Precisa do clang (LLVM-MinGW). Para o jogo só vai o .json; quem põe os endereços é programa.py.
"""
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

nome = sys.argv[1]
aqui = Path(__file__).parent
with tempfile.TemporaryDirectory() as pasta:
    objeto = Path(pasta) / "a.o"
    subprocess.run(["clang", "--target=x86_64-w64-mingw32", "-Os", "-ffreestanding", "-fasynchronous-unwind-tables", "-fno-builtin", "-ffunction-sections", "-fno-ident", "-fno-jump-tables", "-fno-stack-protector",
                    "-fno-autolink", "-fno-auto-import", "-mno-stack-arg-probe", "-Wall", "-Werror", "-fms-extensions", "-Wno-microsoft-anon-tag", "-c", str(aqui / f"{nome}.c"), "-o", str(objeto)], check=True)
    d = objeto.read_bytes()

_, n, _, simbolos, n_simbolos = struct.unpack_from("<HHIII", d)
textos = simbolos + 18 * n_simbolos
cadeia = lambda i: d[textos + i:d.index(b"\0", textos + i)].decode()  # noqa: E731
tabela, sobra = [], 0
for i in range(n_simbolos):
    b = d[simbolos + 18 * i:][:18]
    if sobra:  # registro auxiliar do símbolo anterior: só conta na numeração
        sobra -= 1
        tabela.append(None)
        continue
    sobra = b[17]
    tabela.append((cadeia(struct.unpack_from("<I", b, 4)[0]) if b[:4] == bytes(4) else b[:8].rstrip(b"\0").decode(), *struct.unpack_from("<Ih", b, 8)))
secoes = {}
for i in range(n):
    b = d[20 + 40 * i:][:40]
    rotulo = b[:8].rstrip(b"\0").decode()
    rotulo = cadeia(int(rotulo[1:])) if rotulo.startswith("/") else rotulo
    _, _, tamanho, onde, relocacoes, _, quantas, _, _ = struct.unpack_from("<IIIIIIHHI", b, 8)
    secoes[rotulo] = d[onde:onde + tamanho], [struct.unpack_from("<IIH", d, relocacoes + 10 * j) for j in range(quantas)]

saida = {}
for rotulo, (codigo, relocacoes) in secoes.items():
    if rotulo.startswith(".text$"):
        funcao, trocas = rotulo[6:], []
        for lugar, simbolo, tipo in relocacoes:
            alvo, _, secao = tabela[simbolo]
            assert tipo == 4 and secao == 0 and codigo[lugar:lugar + 4] == bytes(4), (funcao, alvo, tipo, secao)  # só REL32 para fora
            trocas.append([lugar, alvo])
        pilha, sobra = secoes[f".xdata${funcao}"]
        assert not sobra
        saida[funcao] = {"codigo": codigo.hex(), "trocas": trocas, "pilha": pilha.hex()}
    else:
        assert not codigo or rotulo.startswith((".xdata", ".pdata", ".llvm", ".debug")), rotulo
(aqui / f"{nome}.json").write_text(json.dumps(saida, indent=1) + "\n", encoding="utf-8", newline="\n")
print({k: len(v["codigo"]) // 2 for k, v in saida.items()})
