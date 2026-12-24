#!/usr/bin/env bash
# Sobe a versão pública inteira nesta máquina, com banco próprio, e testa. Uso: ensaio-publico.sh subir|testar|descer
# Com outro ensaio no ar, use nome, IP e portas próprios: PROJETO_ENSAIO, IP_ENSAIO, PORTA_ENSAIO e PORTA_ENSAIO_PAINEL.
set -euo pipefail
cd "$(dirname "$0")/.."
P=${PROJETO_ENSAIO:-mu-ensaio} IP=${IP_ENSAIO:-127.127.127.128}
export IP_ESCUTA=$IP IP_PUBLICO=$IP IMAGEM_BOT=$P-carga SITE_ORIGEM=http://127.0.0.1:${PORTA_ENSAIO:-8091}
# Senhas fixas de propósito: só existem no ensaio, que não abre porta para fora da máquina.
export DB_ADMIN_PW=ensaio OPENMU_ADMIN_PASSWORD=ensaio SITE_DB_PW=ensaio SERVICE_PASSWORD_EQUIPE=ensaio SITE_CHAVE_API=omu_ensaio SITE_SEGREDO_SESSAO=ensaio SITE_PIX_CHAVE=ensaio@exemplo.com
compor() { docker compose -p "$P" -f docker-compose.vps.yml -f docker-compose.vps-local.yml "$@"; }
# Teste com robô: ele entra no jogo pela rede do ensaio.
# Uma falha não para os outros testes; no fim, a lista do que falhou.
falhas=""
fazer() { echo "== $1 $(date +%T)"; "${@:2}" || falhas="$falhas $1"; }
com_robo() { IP_BOT=$ip_jogo REDE_BOT="--network ${P}_default" fazer "$1" python3 "testes/$1.py" "${@:2}"; }
case "${1:-}" in
  subir) docker network inspect coolify >/dev/null 2>&1 || docker network create coolify >/dev/null
         compor up -d --build --wait --wait-timeout 420
         # O preparo.sql muda servidores e limites no banco; o jogo só lê na subida.
         compor restart mu-online && compor up -d --wait --wait-timeout 300 ;;
  testar) docker build -q -t "$IMAGEM_BOT" testes/carga >/dev/null
          docker build -q -t "$P-fases" --build-context backup=publico/backup --build-context trava=publico/jogo/trava testes/fases >/dev/null
          jogo=$(compor ps -q mu-online) banco=$(compor ps -q mu-online-db)
          ip_jogo=$(docker inspect -f "{{(index .NetworkSettings.Networks \"${P}_default\").IPAddress}}" "$jogo")
          com_robo testar_publico "$IP" "$SITE_ORIGEM"
          fazer testar_mercado python3 testes/testar_mercado.py "$banco"
          # O serviço do hub entra no banco com a senha dele e enxerga o registro.
          fazer equipe_no_banco compor exec -T mu-fenrir-equipe python -c "from app.principal import consultar; print(consultar('select * from equipe.registro()'))"
          fazer fases docker run --rm --network "${P}_default" -e DB_HOST=mu-online-db -e DB_ADMIN_PW "$P-fases"
          com_robo testar_mercado_jogo "$banco" "$SITE_ORIGEM"
          com_robo testar_baus "$banco"
          # O site conta as entradas por IP na memória, e aqui todos os testes saem do mesmo.
          compor restart mu-online-site 2>/dev/null; compor up -d --wait mu-online-site 2>/dev/null
          com_robo testar_loja_jogo "$banco" "$SITE_ORIGEM"
          com_robo testar_doacao_simultanea "$banco"
          com_robo testar_efeitos "$banco"
          com_robo testar_pocoes_reset "$banco"
          com_robo testar_jerint "$banco"
          com_robo testar_itens_npcs "$banco"
          com_robo testar_zen_party "$banco"
          com_robo testar_bonus_novato "$banco"
          com_robo testar_bonus_party "$banco"
          com_robo testar_arenas "$banco"
          com_robo testar_arena_livre "$banco"
          com_robo testar_combo "$banco"
          com_robo testar_vip "$banco" "$jogo"
          com_robo testar_spots "$banco"
          docker stats --no-stream --format 'memória e CPU do jogo: {{.MemUsage}} {{.CPUPerc}}' "$jogo"
          # Por último: muda a fase de itens e reinicia o jogo.
          com_robo testar_fases_jogo "$banco" "$jogo" "$(compor ps -q mu-online-backup)"
          [ -z "$falhas" ] || { echo "FALHARAM:$falhas"; exit 1; }
          echo "ENSAIO TODO OK" ;;
  descer) compor down -v ;;
  *) compor "$@" ;;
esac
