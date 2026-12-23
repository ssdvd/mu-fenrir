#!/usr/bin/env bash
# Prova do contador de tempo no jogo de verdade, com servidor e cliente próprios. Uso: prova-contador.sh servidor|cliente|abrir|descer
#   servidor  sobe banco (em memória) e jogo em 127.127.127.140, sem criar imagem. A primeira vez demora; depois usa a cópia guardada.
#   cliente   monta cliente/prova-contador/jogo com ligações para cliente/jogo e os arquivos desta branch. Não altera o original.
#   abrir     faz o que faltar dos dois e abre o jogo em uma área de trabalho invisível, sem usar a tela, o mouse nem o teclado.
#             Depois, use testes/prova-contador/jogo.py para entrar (prova / prova1234), mexer e fotografar.
#   descer    fecha o jogo da prova e apaga servidor, banco e rede dela. A pasta do cliente fica.
# IMAGEM_JOGO: imagem do jogo público já existente, da mesma versão do versao.json. MUMAIN: código do MuMain 1.51.0.
set -euo pipefail
cd "$(dirname "$0")/.."
export MSYS_NO_PATHCONV=1
raiz=$(pwd -W 2>/dev/null || pwd) prova=cliente/prova-contador ip=127.127.127.140
origem=${JOGO:-../mu-fenrir/cliente/jogo} imagem=${IMAGEM_JOGO:-mu-ensaio-mu-online:latest}
sql() { docker exec -i -e SITE_DB_PW=prova -e SITE_CHAVE_API=omu_prova mu-prova-db psql -qXAt -v ON_ERROR_STOP=1 -U postgres -d openmu "$@"; }
no_ar() { docker exec mu-prova-jogo nc -z 127.0.0.1 45902 2>/dev/null; }
esperar() { for _ in $(seq "$1"); do no_ar && return; sleep 3; done; echo "o servidor da prova não subiu"; exit 1; }

compilar() {
  docker run -d --rm --name mu-prova-sdk --memory 2g --tmpfs /src:exec --tmpfs /openmu --tmpfs /tmp:exec --tmpfs /root:exec --tmpfs /saida mcr.microsoft.com/dotnet/sdk:10.0 sleep 600 >/dev/null
  docker run --rm --entrypoint sh munique/openmu:0.10.1 -c 'cd /app && tar c MUnique.OpenMU.*.dll Nito*.dll' | docker exec -i mu-prova-sdk tar x -C /openmu
  tar c -C publico/jogo/trava $(cd publico/jogo/trava && ls *.cs) trava.csproj | docker exec -i mu-prova-sdk tar x -C /src
  tar c -C testes/prova-contador Prova.cs | docker exec -i mu-prova-sdk tar x -C /src
  docker exec -w /src mu-prova-sdk dotnet build -c Release -o /saida trava.csproj | grep -E "error|Elapsed"
  docker exec mu-prova-sdk cat /saida/Fenrir.Trava.dll > "$prova/Fenrir.Trava.dll"
  docker stop -t 1 mu-prova-sdk >/dev/null
}

servidor() {
  no_ar && return
  descer; mkdir -p "$prova"
  [ -f "$prova/Fenrir.Trava.dll" ] || compilar
  docker network create mu-prova >/dev/null
  docker run -d --name mu-prova-db --network mu-prova --memory 900m --tmpfs /var/lib/postgresql:size=600m -e POSTGRES_PASSWORD=prova -e POSTGRES_DB=openmu \
    postgres:18 -c fsync=off -c max_wal_size=128MB >/dev/null
  until docker exec mu-prova-db pg_isready -q -U postgres -d openmu -h 127.0.0.1; do sleep 1; done
  # Reclama só que o usuário postgres e o banco vazio já existem.
  if [ -f "$prova/banco.sql.gz" ]; then gunzip -c "$prova/banco.sql.gz" | docker exec -i mu-prova-db psql -qX -U postgres -d postgres >/dev/null 2>&1 || true; fi
  docker run -d --name mu-prova-jogo --network mu-prova --cpus 2 --memory 1500m --ulimit nofile=65536 -e DB_HOST=mu-prova-db -e DB_ADMIN_USER=postgres \
    -e DB_ADMIN_PW=prova -e ASPNETCORE_URLS=http://+:8080 -e OPENMU_ADMIN_USER=admin -e OPENMU_ADMIN_PASSWORD=prova -e RESOLVE_IP=$ip \
    --tmpfs /app/data-protection-keys:uid=1000 -v "$raiz/$prova/Fenrir.Trava.dll:/app/plugins/Fenrir.Trava.dll:ro" \
    -v "$raiz/publico/site/app/estatico/atualizacao/versao.json:/app/plugins/versao.json:ro" \
    -p $ip:44406:44406 -p $ip:45902:45902 -p $ip:45904:45904 -p $ip:45980:45980 "$imagem" >/dev/null
  esperar 300
  if [ ! -f "$prova/banco.sql.gz" ]; then
    # Como a rotina.sh: a API cria as tabelas de chaves na primeira chamada, depois entra o preparo.
    until cat publico/backup/{preparo,mercado,spots}.sql | sql --single-transaction 2>/dev/null; do
      docker exec mu-prova-jogo wget -q -T 5 -O /dev/null --header "X-Api-Key: omu_prova" http://127.0.0.1:8080/api/status 2>/dev/null || true; sleep 3; done
    sql <<< "insert into data.\"Account\" (\"Id\", \"LoginName\", \"PasswordHash\", \"SecurityCode\", \"EMail\", \"RegistrationDate\", \"State\", \"TimeZone\", \"VaultPassword\", \"IsVaultExtended\")
      values (gen_random_uuid(), 'prova', public.crypt('prova1234', public.gen_salt('bf', 8)), '', '', now(), 0, 0, '', false);"
    docker restart -t 10 mu-prova-jogo >/dev/null; esperar 60
    # O bot do teste de carga cria o personagem e sai.
    serial=$(python -c "import base64,json;print(json.loads(base64.b64decode(json.load(open('publico/site/app/estatico/atualizacao/versao.json'))['dados']))['serial'])")
    docker run --rm --network mu-prova -e SERIAL="$serial" mu-online-carga "$(docker inspect -f '{{(index .NetworkSettings.Networks "mu-prova").IPAddress}}' mu-prova-jogo)" \
      45902 comandos prova prova1234 Prova >/dev/null
    docker stop -t 10 mu-prova-jogo >/dev/null
    docker exec mu-prova-db pg_dumpall -U postgres | gzip > "$prova/banco.parcial" && mv "$prova/banco.parcial" "$prova/banco.sql.gz"
    docker start mu-prova-jogo >/dev/null; esperar 60
  fi
}

cliente() {
  [ -f "$prova/jogo/Main.exe" ] || PYTHONIOENCODING=utf-8 python testes/prova-contador/montar.py "$origem" "$prova/jogo" "${MUMAIN:?defina MUMAIN}" $ip
}

descer() { docker rm -f mu-prova-jogo mu-prova-db mu-prova-sdk >/dev/null 2>&1 || true; docker network rm mu-prova >/dev/null 2>&1 || true; }

case "${1:-}" in
  servidor) servidor; echo "servidor da prova no ar em $ip" ;;
  cliente) cliente ;;
  abrir) cliente; servidor; PYTHONUTF8=1 python testes/prova-contador/jogo.py $ip abrir ;;
  descer) PYTHONUTF8=1 python testes/prova-contador/jogo.py $ip fechar; descer ;;
  *) echo "uso: $0 servidor|cliente|abrir|descer"; exit 2 ;;
esac
