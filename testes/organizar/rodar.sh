#!/usr/bin/env bash
# Confere a arrumação de /organizar com os depósitos do próprio OpenMU, sem subir servidor nem banco. Precisa do SDK do .NET 10 e das
# bibliotecas do OpenMU: a pasta em OPENMU ou, sem ela, copiadas da imagem que vai ao ar. Uso: rodar.sh [sorteios]
set -euo pipefail
cd "$(dirname "$0")"
if [ -z "${OPENMU:-}" ]; then
  OPENMU=$(mktemp -d)
  caixa=$(docker create "$(sed -n 's/^FROM \(munique\/openmu:.*\) AS openmu$/\1/p' ../../publico/jogo/Dockerfile)")
  docker cp -q "$caixa:/app/." "$OPENMU" && docker rm "$caixa" >/dev/null
fi
saida=$(mktemp -d)
dotnet build -c Release -o "$saida" -p:OpenMU="$OPENMU" -v quiet -nologo
cp -r "$saida"/. "$OPENMU"/
dotnet "$OPENMU/Fenrir.TesteOrganizar.dll" "$@"
