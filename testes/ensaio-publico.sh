#!/usr/bin/env bash
# Sobe a versão pública inteira nesta máquina, com banco próprio, e testa. Uso: ensaio-publico.sh subir|testar|descer
# Com outro ensaio no ar, use nome, IP e portas próprios: PROJETO_ENSAIO, IP_ENSAIO, PORTA_ENSAIO e PORTA_ENSAIO_PAINEL.
set -euo pipefail
cd "$(dirname "$0")/.."
P=${PROJETO_ENSAIO:-mu-ensaio} IP=${IP_ENSAIO:-127.127.127.128}
export IP_ESCUTA=$IP IP_PUBLICO=$IP IMAGEM_BOT=$P-carga SITE_ORIGEM=http://127.0.0.1:${PORTA_ENSAIO:-8091}
# Senhas fixas de propósito: só existem no ensaio, que não abre porta para fora da máquina.
export DB_ADMIN_PW=ensaio OPENMU_ADMIN_PASSWORD=ensaio SITE_DB_PW=ensaio SITE_CHAVE_API=omu_ensaio SITE_SEGREDO_SESSAO=ensaio
compor() { docker compose -p "$P" -f docker-compose.vps.yml -f docker-compose.vps-local.yml "$@"; }
case "${1:-}" in
  subir) docker network inspect coolify >/dev/null 2>&1 || docker network create coolify >/dev/null
         compor up -d --build --wait --wait-timeout 420
         # O preparo.sql muda servidores e limites no banco; o jogo só lê na subida.
         compor restart mu-online && compor up -d --wait --wait-timeout 300 ;;
  testar) docker build -q -t "$IMAGEM_BOT" testes/carga >/dev/null
          docker build -q -t "$P-fases" --build-context backup=publico/backup testes/fases >/dev/null
          jogo=$(compor ps -q mu-online)
          IP_BOT=$(docker inspect -f '{{(index .NetworkSettings.Networks "'"${P}_default"'").IPAddress}}' "$jogo") \
          REDE_BOT="--network ${P}_default" python3 testes/testar_publico.py "$IP" "$SITE_ORIGEM"
          python3 testes/testar_mercado.py "$(compor ps -q mu-online-db)"
          docker run --rm --network "${P}_default" -e DB_HOST=mu-online-db -e DB_ADMIN_PW "$P-fases"
          IP_BOT=$(docker inspect -f '{{(index .NetworkSettings.Networks "'"${P}_default"'").IPAddress}}' "$jogo") \
          REDE_BOT="--network ${P}_default" python3 testes/testar_mercado_jogo.py "$(compor ps -q mu-online-db)" "$SITE_ORIGEM"
          REDE_BOT="--network ${P}_default" python3 testes/testar_fases_jogo.py "$(compor ps -q mu-online-db)" "$jogo" "$(compor ps -q mu-online-backup)" ;;
  descer) compor down -v ;;
  *) compor "$@" ;;
esac
