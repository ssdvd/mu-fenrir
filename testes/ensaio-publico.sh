#!/usr/bin/env bash
# Sobe a versão pública inteira nesta máquina, com banco próprio, e testa. Uso: ensaio-publico.sh subir|testar|descer
# O teste do painel precisa do Playwright (pip install playwright && playwright install --with-deps chromium). FOTOS_PAINEL guarda as fotos da tela.
# Com outro ensaio no ar, use nome, IP e portas próprios: PROJETO_ENSAIO, IP_ENSAIO, PORTA_ENSAIO e PORTA_ENSAIO_PAINEL.
set -euo pipefail
cd "$(dirname "$0")/.."
P=${PROJETO_ENSAIO:-mu-ensaio} IP=${IP_ENSAIO:-127.127.127.128}
export IP_ESCUTA=$IP IP_PUBLICO=$IP IMAGEM_BOT=$P-carga SITE_ORIGEM=http://127.0.0.1:${PORTA_ENSAIO:-8091}
# Senhas fixas de propósito: só existem no ensaio, que não abre porta para fora da máquina.
export DB_ADMIN_PW=ensaio OPENMU_ADMIN_PASSWORD=ensaio SITE_DB_PW=ensaio SITE_CHAVE_API=omu_ensaio SITE_SEGREDO_SESSAO=ensaio SITE_PIX_CHAVE=ensaio@exemplo.com
compor() { docker compose -p "$P" -f docker-compose.vps.yml -f docker-compose.vps-local.yml "$@"; }
# Teste com robô: ele entra no jogo pela rede do ensaio.
# Uma falha não para os outros testes; no fim, a lista do que falhou.
falhas=""
# SO_TESTES="testar_selos testar_efeitos" roda só esses.
fazer() { [[ -z "${SO_TESTES:-}" || " $SO_TESTES " == *" $1 "* ]] || return 0; echo "== $1 $(date +%T)"; "${@:2}" || falhas="$falhas $1"; }
com_robo() { IP_BOT=$ip_jogo REDE_BOT="--network ${P}_default" fazer "$1" python3 "testes/$1.py" "${@:2}"; }
case "${1:-}" in
  subir) docker network inspect coolify >/dev/null 2>&1 || docker network create coolify >/dev/null
         compor up -d --build --wait --wait-timeout 420
         # Plugin de teste (/espia), só dentro deste contêiner; o jogo o carrega na subida de baixo.
         docker build -q --output "type=local,dest=testes/espia/saida" testes/espia
         docker cp testes/espia/saida/Fenrir.Espia.dll "$(compor ps -q mu-online):/app/plugins/"
         docker exec -i "$(compor ps -q mu-online-db)" psql -qX -v ON_ERROR_STOP=1 -U postgres -d openmu -c "
           insert into config.\"PlugInConfiguration\" (\"Id\", \"GameConfigurationId\", \"TypeId\", \"IsActive\", \"ExternalAssemblyName\")
           select t, \"Id\", t, true, 'Fenrir.Espia.dll' from config.\"GameConfiguration\", (select '7c0c1e52-54d3-4c0b-9e9e-455350494131'::uuid t) x on conflict do nothing"
         # Sem a Hora Feliz (XP x1,5, quatro vezes por dia): ela mudaria as medidas de XP conforme a hora do ensaio.
         docker exec -i "$(compor ps -q mu-online-db)" psql -qX -v ON_ERROR_STOP=1 -U postgres -d openmu -c "
           update config.\"PlugInConfiguration\" set \"IsActive\" = false where \"TypeId\" = '6542e452-9780-45b8-85ae-4036422e9a6e'"
         # O preparo.sql muda servidores e limites no banco; o jogo só lê na subida.
         compor restart mu-online && compor up -d --wait --wait-timeout 300 ;;
  testar) docker build -q -t "$IMAGEM_BOT" testes/carga >/dev/null
          docker build -q -t "$P-fases" --build-context backup=publico/backup --build-context trava=publico/jogo/trava testes/fases >/dev/null
          jogo=$(compor ps -q mu-online) banco=$(compor ps -q mu-online-db)
          ip_jogo=$(docker inspect -f "{{(index .NetworkSettings.Networks \"${P}_default\").IPAddress}}" "$jogo")
          com_robo testar_publico "$IP" "$SITE_ORIGEM"
          fazer testar_mercado python3 testes/testar_mercado.py "$banco"
          fazer testar_painel_moedas python3 testes/testar_painel_moedas.py "$banco" "http://$ip_jogo:8080" ${FOTOS_PAINEL:-}
          fazer fases docker run --rm --network "${P}_default" -e DB_HOST=mu-online-db -e DB_ADMIN_PW "$P-fases"
          com_robo testar_mercado_jogo "$banco" "$SITE_ORIGEM"
          com_robo testar_baus "$banco"
          # O site conta as entradas por IP na memória, e aqui todos os testes saem do mesmo.
          compor restart mu-online-site 2>/dev/null; compor up -d --wait mu-online-site 2>/dev/null
          fazer testar_recuperacao python3 testes/testar_recuperacao.py "$banco" "$(compor ps -q mu-online-site)" "$SITE_ORIGEM"
          com_robo testar_loja_jogo "$banco" "$SITE_ORIGEM"
          com_robo testar_doacao_simultanea "$banco"
          fazer testar_moeda python3 testes/testar_moeda.py "$banco"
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
          com_robo testar_missoes_marlon "$banco"
          com_robo testar_vip "$banco" "$jogo"
          com_robo testar_atributos "$banco"
          # As medidas de XP e de drop levam 12 minutos e estourariam o prazo do CI: rodam com SO_TESTES=testar_selos.
          com_robo testar_selos "$banco" $([ -n "${SO_TESTES:-}" ] || echo troca grupo festa mascote)
          com_robo testar_spots "$banco"
          com_robo testar_bosses "$banco"
          com_robo testar_caixas "$banco"
          docker stats --no-stream --format 'memória e CPU do jogo: {{.MemUsage}} {{.CPUPerc}}' "$jogo"
          # Os quatro últimos mudam os drops no banco e reiniciam o jogo.
          com_robo testar_aneis "$banco" "$jogo"
          com_robo testar_pontos_caca "$banco" "$jogo"
          com_robo testar_inatividade "$banco" "$jogo"
          com_robo testar_fases_jogo "$banco" "$jogo" "$(compor ps -q mu-online-backup)"
          [ -z "$falhas" ] || { echo "FALHARAM:$falhas"; exit 1; }
          echo "ENSAIO TODO OK" ;;
  descer) compor down -v ;;
  *) compor "$@" ;;
esac
