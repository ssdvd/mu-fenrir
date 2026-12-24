#!/usr/bin/env bash
# Clica em todas as abas do guia no RmlUi do jogo. Uso: rodar.sh <pasta com src/ (Include e Source do RmlUi do MuMain) e o/*.o já compilados> <pasta RmlUi do cliente> <pasta temporária>
set -e
aqui=$(cd "$(dirname "$0")" && pwd -W); rml=$(cygpath -m "$1"); cliente=$(cygpath -m "$2"); tmp=$(cygpath -m "$3")
CC=${CXX:-$(ls /c/Users/*/AppData/Local/Microsoft/WinGet/Packages/MartinStorsjo*/llvm-mingw*/bin/clang++.exe | head -1)}
mkdir -p "$tmp/tela"
python - "$aqui/../../launcher" "$tmp" <<'P'
import sys, pathlib
sys.path.insert(0, sys.argv[1])
import ajuda
p = pathlib.Path(sys.argv[2])
(p / "tela/help_window.rml").write_text(ajuda.tela(), encoding="utf-8")
(p / "tela/help_window.rcss").write_text(ajuda.estilo(), encoding="utf-8")
with open(p / "larguras.txt", "w") as f:
    for n in (0, 1):
        for c in [*range(32, 127), *range(160, 256), 0x203A]:
            f.write(f"{n} {c} {round(ajuda.letra(bool(n)).getlength(chr(c)) * 5)}\n")
P
"$CC" -std=c++17 -O1 -w -DRMLUI_STATIC_LIB -DRMLUI_MATH_EXPRESSIONS '-DRMLUI_VERSION="6"' "-I$rml/src/Include" "-I$rml/src/Source/Core" -c "$aqui/guia.cpp" -o "$tmp/g.o"
ls "$rml"/o/*.o | grep -v '/h\.cpp\.o$' > "$tmp/l.rsp"; echo "$tmp/g.o" >> "$tmp/l.rsp"
"$CC" "@$tmp/l.rsp" -static -o "$tmp/guia.exe"
cd "$tmp" && ./guia.exe tela "$cliente"
