"""Confere, para cada receita da máquina do caos, a chance que a janela do jogo mostra. Não abre o jogo nem usa servidor.

Uso: testar_janela_do_caos.py <pasta cliente> <código do MuMain 1.51.0>   (a pasta que tem originais/ e Main.original.exe)

A janela mostra a chance do mix.bmd, que é a do jogador normal, e ao lado o que o servidor manda somar (MaquinaDoCaos.cs). Aqui: o mix.bmd
que sai do gerar-pacote.py tem os números do vip.sql, em toda receita do +10 ao +15 a sorte vale 10, e o Main.exe mostra a soma em todas.
O testar_vip.py confere o outro lado, com o servidor.
"""
import ast
import re
import struct
import sys
from pathlib import Path

RAIZ, CLIENTE, MUMAIN = Path(__file__).parent.parent, Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(RAIZ / "launcher"))
import programa  # noqa: E402

fonte = (RAIZ / "launcher/gerar-pacote.py").read_text(encoding="utf-8")
partes = ast.parse(fonte).body
quero = {"CIFRA", "CHANCES", "APRIMORAR", "cifrar", "chances_da_maquina"}
nomes = lambda no: {no.name} if isinstance(no, ast.FunctionDef) else {a.id for a in no.targets if isinstance(a, ast.Name)} if isinstance(no, ast.Assign) else set()  # noqa: E731
g = {"struct": struct}
exec(compile(ast.Module([no for no in partes if nomes(no) & quero], []), "gerar-pacote.py", "exec"), g)  # o arquivo inteiro montaria o pacote

antes = (CLIENTE / "originais/Data/Local/mix.bmd").read_bytes()
depois = g["chances_da_maquina"](antes)
assert len(antes) == len(depois)
no_banco = {int(n): int(para) for n, para in re.findall(r"\((\d+), (?:238|226), (?:true|false), \d+, (\d+)\)", (RAIZ / "publico/backup/vip.sql").read_text(encoding="utf-8"))}
assert no_banco == g["CHANCES"] | g["APRIMORAR"], (no_banco, g["CHANCES"], g["APRIMORAR"])
receitas, casa = 0, 56
for _ in range(sum(struct.unpack("<14i", g["cifrar"](depois[:56])))):
    r = g["cifrar"](depois[casa:casa + 656])
    numero, = struct.unpack_from("<i", r, 4)
    maxima, = struct.unpack_from("<i", r, 324)
    if numero in g["APRIMORAR"]:
        conta = [struct.unpack_from("<if", r, 68 + 8 * i) for i in range(struct.unpack_from("<i", r, 64)[0])]
        # número + sorte; a sorte é 25 fixo no programa, e a máxima corta.
        assert [c[0] for c in conta] == [0, 1, 64], conta
        chance = lambda sorte: min(int(conta[0][1]) + 25 * sorte, maxima)  # noqa: E731, B023
        assert (chance(0), chance(1)) == (no_banco[numero], no_banco[numero] + 10), (numero, chance(0), chance(1))
    elif numero in no_banco:
        assert maxima == no_banco[numero], (numero, maxima)
    else:
        assert r == g["cifrar"](antes[casa:casa + 656]), numero
    receitas += numero in no_banco
    casa += 656
print(f"ok {receitas} receitas do mix.bmd com a chance do servidor, e a sorte somando 10 do +10 ao +15")

exe = (CLIENTE / "Main.original.exe").read_bytes()
novo = bytearray(exe)
for onde, saem, entram in sorted(programa.trocas(exe, MUMAIN / "src/Localization", RAIZ / "launcher/textos"), reverse=True):
    novo[onde:onde + saem] = entram
p = programa.Programa(exe)
# cmp byte [rax+148h], 'F' e, no lugar do salto, nada: segue sempre para "%d%% + %d%%".
assert novo[p.posicao(0x14038407E):][:9].hex() == "80b848010000469090"
print("ok a janela mostra a soma em qualquer combinação")
print("TUDO OK")
