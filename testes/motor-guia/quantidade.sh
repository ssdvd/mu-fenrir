#!/usr/bin/env bash
# Compra em quantidade no RmlUi do jogo. Uso: quantidade.sh <pasta com src/ e o/, como no rodar.sh> <pasta RmlUi do cliente> <pasta temporária>
set -e
aqui=$(cd "$(dirname "$0")" && pwd -W); rml=$(cygpath -am "$1"); cliente=$(cygpath -am "$2"); tmp=$(cygpath -am "$3")
CC=${CXX:-$(ls /c/Users/*/AppData/Local/Microsoft/WinGet/Packages/MartinStorsjo*/llvm-mingw*/bin/clang++.exe | head -1)}
mkdir -p "$tmp/tela"
total=$(python - "$aqui/../../launcher" "$tmp" "$cliente" <<'P'
import sys, pathlib
sys.path.insert(0, sys.argv[1])
import ajuda, loja
p, cliente = pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
tela = (cliente / "igs_buy_select.rml").read_text(encoding="utf-8")
for a, b in loja.telas()["igs_buy_select.rml"]:
    assert tela.count(a) == 1, a
    tela = tela.replace(a, b)
(p / "tela/igs_buy_select.rml").write_text(tela, encoding="utf-8")
(p / "tela/quantidade.rcss").write_bytes((loja.AQUI / "pacote/Data/Interface/RmlUi/themes/fenrir/quantidade.rcss").read_bytes())
with open(p / "larguras.txt", "w") as f:
    for n in (0, 1):
        for c in [*range(32, 127), *range(160, 256), 0x203A]:
            f.write(f"{n} {c} {round(ajuda.letra(bool(n)).getlength(chr(c)) * 5)}\n")
print(max(x.get("ate", 0) for x in loja.montar()[2].values()))
P
)
"$CC" -std=c++17 -O1 -w -DRMLUI_STATIC_LIB -DRMLUI_MATH_EXPRESSIONS '-DRMLUI_VERSION="6"' "-I$rml/src/Include" "-I$rml/src/Source/Core" "-I$aqui" -c "$aqui/quantidade.cpp" -o "$tmp/q.o"
ls "$rml"/o/*.o | grep -v '/h\.cpp\.o$' > "$tmp/q.rsp"; echo "$tmp/q.o" >> "$tmp/q.rsp"
"$CC" "@$tmp/q.rsp" -static -o "$tmp/quantidade.exe"
cd "$tmp" && ./quantidade.exe tela "$cliente" "$total"
