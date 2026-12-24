#!/usr/bin/env bash
# Prova de todas as telas novas no jogo, com um servidor (o do ensaio, já no ar) e um cliente em área de trabalho invisível.
# Uso, nesta ordem: ensaio-publico.sh subir, ensaio-publico.sh testar e então prova-unica.sh cliente|servidor|amigo|abrir|passos ...|fechar
#   cliente   monta cliente/prova-unica/jogo com ligações para cliente/jogo e os arquivos desta versão. Não altera o original nem usa Docker.
#   servidor  põe no ensaio a trava com o plugin da prova (efeitos no personagem Efeito) e cria as contas. Senha de todas: prova1234.
#   abrir     abre o jogo. Depois: prova-unica.sh passos foto:login clique:X,Y ... (ver testes/prova-unica/jogo.py)
#   amigo     um robô entra por 4 minutos e chama o personagem Efeito para o grupo.
# O roteiro do que olhar está em testes/prova-unica/ROTEIRO.md. MUMAIN: código do MuMain 1.51.0.
set -euo pipefail
cd "$(dirname "$0")/.."
export MSYS_NO_PATHCONV=1 PYTHONUTF8=1
P=${PROJETO_ENSAIO:-mu-ensaio} ip=${IP_ENSAIO:-127.127.127.128} prova=cliente/prova-unica
jogo=$P-mu-online-1 banco=$P-mu-online-db-1
sql() { docker exec -i "$banco" psql -qXAt -v ON_ERROR_STOP=1 -U postgres -d openmu "$@"; }
no_ar() { for _ in $(seq 60); do docker exec "$jogo" nc -z 127.0.0.1 45902 2>/dev/null && return; sleep 2; done; echo "o jogo não subiu"; exit 1; }
robo() {
  serial=$(python -c "import base64,json;print(json.loads(base64.b64decode(json.load(open('publico/site/app/estatico/atualizacao/versao.json'))['dados']))['serial'])")
  docker run --rm --network "${P}_default" -e SERIAL="$serial" "$P-carga" "$(docker inspect -f "{{(index .NetworkSettings.Networks \"${P}_default\").IPAddress}}" "$jogo")" 45902 "$@"
}
passos() { python testes/prova-unica/jogo.py "$ip" "$@"; }

case "${1:-}" in
  cliente) python testes/prova-unica/montar.py cliente/jogo "$prova/jogo" "${MUMAIN:?defina MUMAIN}" "$ip" ;;
  servidor)
    mkdir -p "$prova"
    docker run -d --rm --name mu-prova-sdk --memory 2g mcr.microsoft.com/dotnet/sdk:10.0 sleep 600 >/dev/null
    trap 'docker stop -t 1 mu-prova-sdk >/dev/null 2>&1 || true' EXIT
    docker exec mu-prova-sdk mkdir -p /openmu /src
    docker exec "$jogo" sh -c 'cd /app && tar c MUnique.OpenMU.*.dll Nito*.dll' | docker exec -i mu-prova-sdk tar x -C /openmu
    tar c -C publico/jogo/trava $(cd publico/jogo/trava && ls *.cs) trava.csproj | docker exec -i mu-prova-sdk tar x -C /src
    tar c -C testes/prova-unica Prova.cs | docker exec -i mu-prova-sdk tar x -C /src
    docker exec -w /src mu-prova-sdk dotnet build -c Release -o /saida trava.csproj | grep -E "error|Elapsed"
    docker cp mu-prova-sdk:/saida/Fenrir.Trava.dll "$prova/Fenrir.Trava.dll"
    docker cp "$prova/Fenrir.Trava.dll" "$jogo:/app/plugins/Fenrir.Trava.dll"
    for c in BauA BauB BauC Efeito Amigo Equipe; do
      sql <<< "insert into data.\"Account\" (\"Id\", \"LoginName\", \"PasswordHash\", \"SecurityCode\", \"EMail\", \"RegistrationDate\", \"State\", \"TimeZone\", \"VaultPassword\", \"IsVaultExtended\")
        select gen_random_uuid(), '$c', public.crypt('prova1234', public.gen_salt('bf', 6)), '', '', now(), 0, 0, '', false where not exists (select from data.\"Account\" where \"LoginName\" = '$c');"
      robo comandos "$c" prova1234 "$c" >/dev/null
    done
    # Parado, o jogo não grava por cima do que muda no banco.
    docker stop -t 20 "$jogo" >/dev/null
    sql < testes/prova-unica/contas.sql
    docker exec -i "$banco" psql -qX -U postgres -d openmu -v ON_ERROR_STOP=1 -v conta=Equipe -v classes=7 < publico/ferramentas/personagens-admin.sql
    docker start "$jogo" >/dev/null; no_ar; echo "servidor da prova no ar em $ip" ;;
  amigo) robo roteiro Amigo prova1234 Amigo esperar:3 convidar:Efeito esperar:240 ;;
  abrir) passos abrir ;;
  passos) shift; passos "$@" ;;
  fechar) passos fechar ;;
  *) echo "uso: $0 cliente|servidor|amigo|abrir|passos|fechar"; exit 2 ;;
esac
