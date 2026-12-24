#!/usr/bin/env bash
# Sobe a versão pública inteira nesta máquina, com banco próprio, e testa. Uso: ensaio-publico.sh subir|testar|descer
set -euo pipefail
cd "$(dirname "$0")/.."
export IP_ESCUTA=127.127.127.128 IP_PUBLICO=127.127.127.128 SITE_ORIGEM=http://127.0.0.1:${PORTA_ENSAIO:-8091}
# Senhas fixas de propósito: só existem no ensaio, que não abre porta para fora da máquina.
export DB_ADMIN_PW=ensaio OPENMU_ADMIN_PASSWORD=ensaio SITE_DB_PW=ensaio SITE_CHAVE_API=omu_ensaio SITE_SEGREDO_SESSAO=ensaio SITE_PIX_CHAVE=ensaio@exemplo.com
compor() { docker compose -p mu-ensaio -f docker-compose.vps.yml -f docker-compose.vps-local.yml "$@"; }
case "${1:-}" in
  subir) docker network inspect coolify >/dev/null 2>&1 || docker network create coolify >/dev/null
         compor up -d --build --wait --wait-timeout 420
         # O preparo.sql muda servidores e limites no banco; o jogo só lê na subida.
         compor restart mu-online && compor up -d --wait --wait-timeout 300 ;;
  testar) docker build -q -t mu-online-carga testes/carga >/dev/null
          jogo=$(compor ps -q mu-online)
          IP_BOT=$(docker inspect -f '{{(index .NetworkSettings.Networks "mu-ensaio_default").IPAddress}}' "$jogo") \
          REDE_BOT="--network mu-ensaio_default" python3 testes/testar_publico.py 127.127.127.128 "$SITE_ORIGEM"
          python3 testes/testar_mercado.py "$(compor ps -q mu-online-db)"
          IP_BOT=$(docker inspect -f '{{(index .NetworkSettings.Networks "mu-ensaio_default").IPAddress}}' "$jogo") \
          REDE_BOT="--network mu-ensaio_default" python3 testes/testar_mercado_jogo.py "$(compor ps -q mu-online-db)" "$SITE_ORIGEM"
          IP_BOT=$(docker inspect -f '{{(index .NetworkSettings.Networks "mu-ensaio_default").IPAddress}}' "$jogo") \
          REDE_BOT="--network mu-ensaio_default" python3 testes/testar_loja_jogo.py "$(compor ps -q mu-online-db)" "$SITE_ORIGEM"
          IP_BOT=$(docker inspect -f '{{(index .NetworkSettings.Networks "mu-ensaio_default").IPAddress}}' "$jogo") \
          REDE_BOT="--network mu-ensaio_default" python3 testes/testar_efeitos.py "$(compor ps -q mu-online-db)"
          IP_BOT=$(docker inspect -f '{{(index .NetworkSettings.Networks "mu-ensaio_default").IPAddress}}' "$jogo") \
          REDE_BOT="--network mu-ensaio_default" python3 testes/testar_pocoes_reset.py "$(compor ps -q mu-online-db)"
          IP_BOT=$(docker inspect -f '{{(index .NetworkSettings.Networks "mu-ensaio_default").IPAddress}}' "$jogo") \
          REDE_BOT="--network mu-ensaio_default" python3 testes/testar_jerint.py "$(compor ps -q mu-online-db)"
          IP_BOT=$(docker inspect -f '{{(index .NetworkSettings.Networks "mu-ensaio_default").IPAddress}}' "$jogo") \
          REDE_BOT="--network mu-ensaio_default" python3 testes/testar_zen_party.py "$(compor ps -q mu-online-db)"
          IP_BOT=$(docker inspect -f '{{(index .NetworkSettings.Networks "mu-ensaio_default").IPAddress}}' "$jogo") \
          REDE_BOT="--network mu-ensaio_default" python3 testes/testar_bonus_novato.py "$(compor ps -q mu-online-db)" ;;
  descer) compor down -v ;;
  *) compor "$@" ;;
esac
