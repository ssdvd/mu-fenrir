# Teste de carga

Bots que falam o protocolo do jogo: entram com conta própria, andam, batem em monstros e conversam.
A latência é o tempo entre mandar uma mensagem no chat e recebê-la de volta.

## Resultado na VPS (2026-12-22)

VPS com 2 núcleos (EPYC 9355P) e 7,8 GB, com os outros apps no ar. Cópia limitada a 1,5 núcleo e 2 GB,
um game server, bots no PC de casa pelo Tailscale (7 ms).

**Espalhados caçando em 5 mapas**

| Jogadores | CPU do MU (1 núcleo = 100%) | RAM do MU | Latência p50 / p95 / p99 |
|---|---|---|---|
| 200 | ~30% | 0,8 GB | 12 / 24 / 27 ms |
| 400 | ~46% | 0,9 GB | 10 / 23 / 94 ms |
| 600 | ~55% | 0,9 GB | 9 / 14 / 22 ms |
| 800 | ~65% | 1,0 GB | 11 / 861 / 1495 ms |
| 950 | ~65% | 1,1 GB | 12 / 170 / 494 ms |

**Quase todos no centro de Lorencia** (cada um via uns 70% dos outros)

| Conectados | CPU do MU | Latência p50 / p95 / p99 |
|---|---|---|
| 166 | ~20% | 15 / 37 / 159 ms |
| 266 | ~40% | 21 / 45 / 86 ms |
| 353 | ~45 a 90% | 43 / 258 / 564 ms |

- **O limite padrão de 1024 arquivos abertos derruba o servidor perto de 500 a 570 jogadores.** Corrigido com `ulimits.nofile`.
- **Entrada é o que mais pesa:** 8 logins por segundo já ocupam todo o limite de 1,5 núcleo (conferência da senha).
- **Saída em massa também:** 950 saindo juntos levaram uns 45 s para salvar. Nesse intervalo 34 bots não conseguiram entrar.
- No último degrau da praça 13 bots foram desconectados; o log do servidor não mostra o motivo.
- O app vizinho (hub) seguiu respondendo na faixa de 20 a 60 ms durante os degraus.

Limites do teste: os bots só dão golpe simples (sem magia em área, lojas, trocas, party ou eventos), cada degrau durou
de 30 a 45 s e a rede de jogadores reais é pior. Trate os números como teto, não como meta.

## Rodar de novo

```bash
docker build -t mu-online-carga testes/carga
bash testes/carga/copia.sh subir <ip>          # cópia descartável, porta 45912 nesse IP
docker run --rm mu-online-carga <ip> 45912 50,100,200 45 8
bash testes/carga/copia.sh psql < testes/carga/juntar.sql   # cenário da praça (com todos fora do jogo)
bash testes/carga/copia.sh descer
```

Na VPS, use `DOCKER="sudo -n docker"` antes do `copia.sh` e o IP do Tailscale, nunca o público: as senhas dos bots são conhecidas.
