#!/usr/bin/env bash
# Roteiro único dos baús numa cópia do servidor só deles. Uso, nesta ordem: ensaio-baus.sh compilar | subir | testar | matar | descer
# Projeto, IP, portas e imagens próprios (mu-baus): não mexe no mu-ensaio nem em outra cópia. Ver docs/design/baus/ROTEIRO.md.
# Com outra cópia no ar, defina PROJETO_BAUS, IP_BAUS e PORTA_BAUS.
set -euo pipefail
cd "$(dirname "$0")/.."
export MSYS_NO_PATHCONV=1 PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1
P=${PROJETO_BAUS:-mu-baus} IP=${IP_BAUS:-127.127.127.129} PORTA=${PORTA_BAUS:-8101}
export IP_ESCUTA=$IP IP_PUBLICO=$IP PORTA_ENSAIO=$PORTA PORTA_ENSAIO_PAINEL=$((PORTA + 1)) SITE_ORIGEM=http://127.0.0.1:$PORTA
# Senhas fixas de propósito: só existem no ensaio, que não abre porta para fora da máquina.
export DB_ADMIN_PW=ensaio OPENMU_ADMIN_PASSWORD=ensaio SITE_DB_PW=ensaio SITE_CHAVE_API=omu_ensaio SITE_SEGREDO_SESSAO=ensaio SITE_PIX_CHAVE=ensaio@exemplo.com
PY=$(command -v python3 || command -v python)
compor() { docker compose -p "$P" -f docker-compose.vps.yml -f docker-compose.vps-local.yml "$@"; }
no_banco() { compor exec -T mu-online-db psql -qXAt -v ON_ERROR_STOP=1 -U postgres -d openmu -c "$1"; }
espaco() {
  livre=$(df -Pk . | awk 'NR==2 {print int($4 / 1048576)}')
  [ "$livre" -ge 18 ] || { echo "só $livre GB livres: parei antes de chegar perto dos 15"; exit 1; }
}
no_ar() { compor up -d --wait --wait-timeout 420 mu-online-db mu-online-backup mu-online mu-online-site; }
case "${1:-}" in
  compilar) espaco
            compor build mu-online mu-online-backup mu-online-site
            docker build -q -t "$P-carga" testes/carga ;;
  subir) espaco
         docker network inspect coolify >/dev/null 2>&1 || docker network create coolify >/dev/null
         no_ar
         for _ in $(seq 100); do compor exec -T mu-online-backup test -f /tmp/preparado && pronto=1 && break; sleep 3; done
         [ "${pronto:-}" = 1 ] || { compor logs --tail 20 mu-online-backup; exit 1; }
         # O jogo aceita 3 contas por IP. Aqui todas saem do mesmo, então o limite sai, só nesta cópia.
         no_banco "update config.\"PlugInConfiguration\" set \"IsActive\" = false where \"TypeId\" = '2c779f5e-379e-4ce0-bfcc-ca6455d757b3'"
         # Catálogo, entrega da expansão e limite: o jogo só lê na subida.
         compor restart mu-online && no_ar
         ! compor logs mu-online --since 10m 2>&1 | grep -iE "error.*(baus|Fenrir.Trava)|PlugIn .*already registered" | grep -v "VaultExtensionDeliveryPlugIn" || exit 1 ;;
  testar|matar)
         jogo=$(compor ps -q mu-online) banco=$(compor ps -q mu-online-db)
         IP_BOT=$(docker inspect -f "{{(index .NetworkSettings.Networks \"${P}_default\").IPAddress}}" "$jogo")
         export IP_BOT IMAGEM_BOT="$P-carga" REDE_BOT="--network ${P}_default"
         if [ "$1" = matar ]; then
           # Por último: além de tudo, mata o servidor no meio de uma troca. Outra semente, outros sorteios.
           JUNTOS=4 SEMENTE=23 "$PY" -u testes/testar_baus.py "$banco" "$jogo"
         else
           JUNTOS=4 SEMENTE=11 "$PY" -u testes/testar_baus.py "$banco"
           "$PY" -u testes/testar_loja_jogo.py "$banco" "$SITE_ORIGEM"
         fi ;;
  descer) compor down -v --rmi local; docker image rm "$P-carga" ;;
  *) compor "$@" ;;
esac
