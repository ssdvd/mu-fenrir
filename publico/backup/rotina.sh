#!/bin/bash
# 1) Prepara o banco para ficar público (preparo.sql, mercado.sql, equipe.sql, loja.sql e baus.sql) e põe os spots (spots.sql), as poções (pocoes.sql), os NPCs (npcs.sql), o VIP (vip.sql), as arenas de x1 (arenas.sql) e a fase de itens (fases.sql). 2) Um pg_dump por dia, com retenção.
# UMA_VEZ=1 faz os dois uma vez e sai.
set -u
umask 077
DIR_BACKUPS="${DIR_BACKUPS:-/backups}"
RETENCAO_DIAS="${RETENCAO_DIAS:-30}"

# O OpenMU só cria as tabelas de chaves quando a API recebe a primeira chave.
tocar_api() {
  (exec 3<>/dev/tcp/mu-online/8080 \
    && printf 'GET /api/status HTTP/1.0\r\nHost: mu-online\r\nX-Api-Key: %s\r\n\r\n' "$SITE_CHAVE_API" >&3 \
    && timeout 10 cat <&3 >/dev/null) 2>/dev/null || true
}

preparar() {
  # Na primeira subida o jogo ainda está criando o banco: tenta até as tabelas existirem.
  tentativas=0
  until psql -q -X -v ON_ERROR_STOP=1 --single-transaction -f /usr/local/share/preparo.sql -f /usr/local/share/mercado.sql -f /usr/local/share/equipe.sql \
      -f /usr/local/share/loja.sql -f /usr/local/share/baus.sql -f /usr/local/share/spots.sql -f /usr/local/share/pocoes.sql -f /usr/local/share/npcs.sql -f /usr/local/share/vip.sql -f /usr/local/share/arenas.sql -f /usr/local/share/fases.sql 2>/tmp/erro; do
    tentativas=$((tentativas + 1))
    [ $((tentativas % 12)) -eq 0 ] && { echo "preparo ainda não passou:"; tail -2 /tmp/erro; }
    tocar_api
    sleep 5
  done
  touch /tmp/preparado
  echo "$(date -Iseconds) banco preparado"
}

fazer_backup() {
  destino="$DIR_BACKUPS/mu-online-$(date +%F).dump"
  if pg_dump --format=custom --file="$destino.parcial"; then
    mv "$destino.parcial" "$destino"
    echo "$(date -Iseconds) backup gravado em $destino"
    find "$DIR_BACKUPS" -name 'mu-online-*.dump' -mtime +"$RETENCAO_DIAS" -delete
  else
    rm -f "$destino.parcial"
    echo "$(date -Iseconds) FALHA no backup" >&2
    return 1
  fi
}

while true; do
  preparar
  fazer_backup || [ "${UMA_VEZ:-0}" != 1 ] || exit 1
  [ "${UMA_VEZ:-0}" = 1 ] && exit 0
  sleep 86400
done
