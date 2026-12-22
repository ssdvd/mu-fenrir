#!/usr/bin/env bash
# Cria o .env com senhas aleatórias, sem mostrá-las. Não sobrescreve um .env existente.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -e .env ] && { echo ".env já existe, nada a fazer"; exit 0; }
umask 077
cat > .env <<EOF
DB_ADMIN_PW=$(openssl rand -hex 24)
OPENMU_ADMIN_USER=admin
OPENMU_ADMIN_PASSWORD=$(openssl rand -hex 16)
MU_IP=127.127.127.127
EOF
echo ".env criado"
