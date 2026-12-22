#!/usr/bin/env bash
# Sobe ou remove uma cópia descartável do servidor para o teste de carga, sem tocar no servidor de verdade.
# Uso: copia.sh subir <ip> [cpus] [memória] [bots] | copia.sh descer
# Containers avulsos, sem rótulos do compose: a monitoria não acusa container sumido quando saem.
set -euo pipefail
cd "$(dirname "$0")"
docker() { ${DOCKER:-command docker} "$@"; }
psql() { docker exec -i mu-carga-db psql -q -v ON_ERROR_STOP=1 -U postgres -d openmu "$@"; }

descer() {
  docker rm -f -v mu-carga mu-carga-db >/dev/null 2>&1 || true
  docker network rm mu-carga >/dev/null 2>&1 || true
}

case "${1:-}" in
  descer) descer; echo removido ;;
  subir)
    ip=$2 cpus=${3:-1.5} mem=${4:-2g} bots=${5:-1000}
    descer
    senha=$(openssl rand -hex 24)
    umask 077; arq=.env.carga; trap 'rm -f "$arq"' EXIT
    printf 'DB_ADMIN_PW=%s\nPOSTGRES_PASSWORD=%s\nOPENMU_ADMIN_PASSWORD=%s\n' "$senha" "$senha" "$(openssl rand -hex 16)" > "$arq"
    docker network create mu-carga >/dev/null
    docker run -d --name mu-carga-db --network mu-carga --cpus 1 --cpu-shares 256 --memory 1g --env-file "$arq" \
      -e POSTGRES_DB=openmu postgres:18-alpine -c max_connections=300 >/dev/null
    until docker exec mu-carga-db pg_isready -q -U postgres -d openmu -h 127.0.0.1; do sleep 1; done
    # Só a porta do game server é publicada. cpu-shares baixo: na disputa, os outros apps ganham.
    # nofile: com o padrão de 1024 o servidor cai perto de 500 jogadores (470 arquivos já com ele vazio).
    docker run -d --name mu-carga --network mu-carga --ulimit nofile=65536:65536 --cpus "$cpus" --cpu-shares 256 --memory "$mem" --memory-swap "$mem" \
      --security-opt no-new-privileges:true --env-file "$arq" -e DB_HOST=mu-carga-db -e DB_ADMIN_USER=postgres \
      -e OPENMU_ADMIN_USER=admin -e RESOLVE_IP="$ip" -e ASPNETCORE_URLS=http://127.0.0.1:8080 -p "$ip:45912:45902" \
      munique/openmu:0.10.1@sha256:9df9ec309e6ae3dbeab1695f9923e6890c847db7ec8d4deb888927921599d3ab >/dev/null
    for _ in $(seq 60); do docker exec mu-carga nc -z 127.0.0.1 45902 2>/dev/null && break; sleep 3; done
    docker exec mu-carga nc -z 127.0.0.1 45902
    psql -v total="$bots" < criar-bots.sql
    psql < espalhar.sql
    # Tira as contas de teste, que têm senha pública; as dos bots só existem nesta cópia.
    psql -c "delete from data.\"Account\" where \"LoginName\" !~ '^b[0-9]{4}\$'"
    psql -Atc 'select count(*) || $$ contas$$ from data."Account"' ;;
  psql) shift; psql "$@" ;;
  *) echo "uso: $0 subir <ip> [cpus] [memória] [bots] | descer | psql"; exit 2 ;;
esac
