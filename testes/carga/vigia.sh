#!/usr/bin/env bash
# Mede a VPS durante o teste: CPU livre, carga, memória, a cópia do MU e a resposta de um app vizinho.
# Uso: vigia.sh <url do vizinho>. Sai sozinho em 40 min.
docker() { ${DOCKER:-command docker} "$@"; }
fim=$((SECONDS + 2400))
while [ $SECONDS -lt $fim ]; do
  hora=$(date -u +%H:%M:%S)
  read -r livre roubo < <(vmstat 1 6 | tail -5 | awk '{i+=$15; s+=$17} END {print i/NR, s/NR}')
  mem=$(free -m | awk '/^Mem/ {print $7}')
  viz=$(curl -s -o /dev/null -m 10 -w '%{http_code}/%{time_total}' "$1")
  mu=$(docker stats --no-stream --format '{{.Name}}={{.CPUPerc}},{{.MemUsage}}' mu-carga mu-carga-db 2>/dev/null | sed 's# / .*##' | tr '\n' ' ')
  echo "$hora livre=$livre roubo=$roubo mem_disp=$mem vizinho=$viz $mu"
done
