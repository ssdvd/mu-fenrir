#!/bin/bash
# 1) Prepara o banco para ficar público (preparo.sql, mercado.sql, loja.sql, ranking.sql, baus.sql e noticias.sql) e põe os spots (spots.sql), as poções (pocoes.sql), os NPCs (npcs.sql), o VIP (vip.sql), as arenas de x1 (arenas.sql) e a fase de itens (fases.sql). 2) Um pg_dump por dia, com retenção.
# Em versão nova, que muda algum desses arquivos, guarda antes uma cópia do banco como estava e, no fim, pede ao jogo que reinicie.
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

consultar() { psql -q -X -A -t -v ON_ERROR_STOP=1 -c "$1" 2>/dev/null; }

# Os arquivos que mudam o banco. O jogo só lê o resultado na subida.
soma=$(cat /usr/local/share/*.sql /usr/local/share/fases.json | sha256sum | cut -c1-64)

# Versão nova num banco que já tem o preparo de outra: copia antes. Sem a cópia, não mexe em nada e tenta de novo.
# "reiniciar" fica: não = nada mudou ou o banco é novo; sim = o jogo precisa ler o banco outra vez.
copiar_antes() {
  local antigo ultima destino
  reiniciar=nao mudou=nao
  until antigo=$(consultar "select to_regnamespace('site') is not null"); do sleep 5; done
  if [ "$antigo" = t ]; then
    ultima=$(consultar "select soma from site.preparo order by quando desc limit 1") || ultima=""
    [ "$ultima" = "$soma" ] && return 0
    reiniciar=sim
    destino="$DIR_BACKUPS/mu-online-antes-$(date +%F-%H%M%S).dump"
    until pg_dump --format=custom --file="$destino.parcial"; do
      rm -f "$destino.parcial"
      echo "$(date -Iseconds) FALHA na cópia de antes da versão: o banco não foi mudado" >&2
      sleep 15
    done
    mv "$destino.parcial" "$destino"
    echo "$(date -Iseconds) banco de antes da versão guardado em $destino"
  fi
  mudou=sim
}

preparar() {
  copiar_antes
  # Na primeira subida o jogo ainda está criando o banco: tenta até as tabelas existirem.
  tentativas=0
  until psql -q -X -v ON_ERROR_STOP=1 --single-transaction -f /usr/local/share/preparo.sql -f /usr/local/share/mercado.sql \
      -f /usr/local/share/loja.sql -f /usr/local/share/ranking.sql -f /usr/local/share/baus.sql -f /usr/local/share/noticias.sql -f /usr/local/share/spots.sql -f /usr/local/share/pocoes.sql -f /usr/local/share/npcs.sql -f /usr/local/share/vip.sql -f /usr/local/share/cidades.sql -f /usr/local/share/arenas.sql -f /usr/local/share/fases.sql 2>/tmp/erro; do
    tentativas=$((tentativas + 1))
    [ $((tentativas % 12)) -eq 0 ] && { echo "preparo ainda não passou:"; tail -2 /tmp/erro; }
    tocar_api
    sleep 5
  done
  if [ "$mudou" = sim ]; then
    until consultar "insert into site.preparo (soma, reiniciar) values ('$soma', '$reiniciar' = 'sim')"; do sleep 5; done
    [ "$reiniciar" = nao ] || echo "$(date -Iseconds) versão nova no banco: o jogo vai reiniciar"
  fi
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

rm -f /tmp/preparado  # sobra de antes de um restart
while true; do
  preparar
  fazer_backup || [ "${UMA_VEZ:-0}" != 1 ] || exit 1
  [ "${UMA_VEZ:-0}" = 1 ] && exit 0
  sleep 86400
done
