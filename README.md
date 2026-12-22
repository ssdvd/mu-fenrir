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

## Antes de abrir para outras pessoas

1. Apague ou bana as contas de teste: as senhas são públicas e algumas são de game master.
2. Troque `MU_IP` no `.env` pelo IP que os jogadores alcançam (de preferência o do Tailscale).
3. Configure backup do volume `mu-online-db`.

O cliente do jogo não é versionado aqui (pasta `cliente/` ignorada).
