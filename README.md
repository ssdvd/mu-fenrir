# mu-online

Servidor de MU Online (Season 6) para testes, com o [OpenMU](https://github.com/MUnique/OpenMU), que é open source (MIT).
Roda em Docker e, por padrão, **só este computador acessa**.

## Como funciona

```
cliente ──► connect server (44405 / 44406) ──► lista de servidores
   └──────► game servers (45901 a 45906) e chat (45980)
navegador ► painel (127.0.0.1:8090)
                 └── todos no container mu-online ──► PostgreSQL (sem porta publicada)
```

| Endereço | Para quê |
|---|---|
| `127.127.127.127:44406` | cliente open source ([MuMain](https://github.com/sven-n/MuMain)) |
| `127.127.127.127:44405` | cliente original |
| http://127.0.0.1:8090 | painel de administração |

Use `127.127.127.127`: o cliente bloqueia `127.0.0.1`.

## Rodar

```bash
bash scripts/criar-env.sh   # gera as senhas no .env (só na primeira vez)
docker compose up -d --wait
```

O usuário do painel é `admin` e a senha está em `OPENMU_ADMIN_PASSWORD`, no `.env`.

Parar: `docker compose down`. **Não use `-v`**: apaga contas e personagens.

## Contas de teste

A senha é igual ao usuário: `test0` a `test9` (níveis 1 a 90), `test300`, `test400`, `testgm` (game master),
`ancient`, `socket`, entre outras.

## Testar

```bash
python testes/testar_servidor.py
```

O teste pede a lista de servidores, conecta em cada game server, no chat e confere se o painel exige login.

Quantos jogadores aguenta: veja o [teste de carga](testes/carga/README.md).

## Antes de abrir para outras pessoas

1. Apague ou bana as contas de teste: as senhas são públicas e algumas são de game master.
2. Troque `MU_IP` no `.env` pelo IP que os jogadores alcançam (de preferência o do Tailscale).
3. Configure backup do volume `mu-online-db`.

O cliente do jogo não é versionado aqui (pasta `cliente/` ignorada).

## Cliente e atalho

Com o Docker Desktop aberto, `jogar.cmd` liga o servidor e abre o cliente em `cliente/jogo`. Para refazer a pasta:

1. Baixe de [Mutizens/MuMain](https://github.com/Mutizens/MuMain/releases/tag/v1.51.0) o pacote `MuMain-windows-native-x64-release-editor-off-no-data.tar.gz`
   e os dados [`data-1dca1ec64c46e125`](https://github.com/Mutizens/MuMain/releases/tag/data-1dca1ec64c46e125).
2. Extraia os dois em `cliente/jogo`.
3. Em `config.ini.template`, use `Name=mu-online`, `Language=Por`, `Locale=pt` e `ServerIP=127.127.127.127`.

O pacote de dados não traz sons nem músicas, então o jogo roda mudo. O log fica em `%APPDATA%\MuMain\mu-online\MuError.log`.
