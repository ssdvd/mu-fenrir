#!/usr/bin/env bash
# Compila o launcher em container e põe no site. Depois rode launcher/publicar.py para assinar a versão.
set -euo pipefail
cd "$(dirname "$0")/.."
export MSYS_NO_PATHCONV=1
raiz=$(pwd -W 2>/dev/null || pwd)
docker run --rm -v "$raiz/launcher:/launcher" mcr.microsoft.com/dotnet/sdk:10.0 sh -c '
  cp -r /launcher/app /src && cd /src && dotnet build -c Release -o /saida -v quiet -nologo && cp /saida/MU-Fenrir.exe /launcher/MU-Fenrir.exe'
mv launcher/MU-Fenrir.exe publico/site/app/estatico/atualizacao/MU-Fenrir.exe
ls -l publico/site/app/estatico/atualizacao/
