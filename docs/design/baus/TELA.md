# Roteiro da vez da tela (baús no jogo aberto)

Base: `baus-por-conta` com a próxima versão junto. Tempo de tela previsto só para as fotos e o que elas não mostram; se a prova invisível servir, a tela do David nem é usada.

## Preparar (precisa do Docker)

1. `testes/ensaio-baus.sh compilar` e `subir`: servidor em 127.127.127.129.
2. Cliente à parte, sem tocar em `cliente/jogo`: montar como em `testes/prova-eventos/montar.py` (branch `eventos-tecla-h`), com o pacote **desta** base e o IP acima. O `jogo.py` da mesma pasta abre o jogo numa área de trabalho invisível, clica, digita e fotografa.
3. Três contas ao lado do guardião de Lorencia (146, 113), com itens no inventário e no baú 1, e 100.000 W Coin (C):

| Conta | Liberados | Expandidos | Senha do baú |
|---|---|---|---|
| A | 2 | nenhum | sem |
| B | 5 | I e II | 1234 |
| C | 10 | todos | sem |

   `insert into baus.contas select "Id", 5 from data."Account" where "LoginName" = '...' on conflict (conta) do update set liberados = excluded.liberados;` e uma linha por baú em `baus.expandidos (conta, numero)`.

## Passos

| # | Conta | Fazer | Tem de acontecer | Foto |
|---|---|---|---|---|
| 1 | B | Falar com o guardião | Teclado da senha: número no centro de cada botão, também com o mouse em cima e apertado | `teclado` |
| 2 | B | Digitar 1234 | Abre o baú I. Abas I a V livres, VI a X com cadeado. Título "Baú 1 (Aberto)" | `abas-5` |
| 3 | A | Abrir o baú | I e II livres, III a X com cadeado | `abas-2` |
| 4 | A | Mouse na aba III, depois clicar | Dica "Baú III trancado…"; o clique avisa no chat e o baú I continua aberto | `cadeado` |
| 5 | C | Abrir o baú e clicar em cada aba, de I a X | Dez livres, sem cadeado. A aba acesa e o título acompanham | `abas-10` |
| 6 | C | Pegar um item do baú I e clicar na aba II com ele na mão | O item volta à casa de origem no baú I, o II abre, e nada fica preso no mouse. Repetir com item do inventário | `item-na-mao` |
| 7 | C | Clicar rápido em várias abas | Termina na última que o servidor aceitou, com aba, título e itens do mesmo baú | |
| 8 | B | Tecla H no baú I e no III | No I abre e fecha a parte de baixo. No III não abre, e o botão some | `h-expandido`, `h-comum` |
| 9 | B | Com a parte de baixo aberta no I, trocar para o III e voltar | No III ela fecha; no I os itens de baixo estão iguais | |
| 10 | A | Loja (X), Especial | Baú Extra a 1.990 e Expansão a 1.490, ícone no centro da caixa, texto inteiro, Presente apagado. Ver também a janela de compra | `loja`, `loja-compra` |
| 11 | A | Comprar e usar o Baú Extra, abrir o baú | "Baú 3 liberado!", 1.990 a menos, a aba III perde o cadeado | `extra-usado` |
| 12 | A | Comprar e usar a Expansão, abrir o baú I | "Baú I expandido!", 1.490 a menos, H abre a parte de baixo, nenhum item a mais na mochila | `expansao-usada` |
| 13 | C | Botão do saldo no baú e `/saldo` | Janela com joias e caixas do inventário e de todos os baús; X e Esc fecham | `saldo` |
| 14 | C | Tecla J depois do saldo | A lista de comandos abre normal, sem a linha `/#saldo` | `comandos` |
| 15 | A | Sair, entrar e abrir de novo | Abas, expansão e itens como ficaram | |

Fotos em 1280 x 720 e, de `abas-10`, `h-expandido` e `saldo`, também em 1920 x 1080.

## Depois

- Janela de saldo certa: `NoChat = false` em `SaldoPlugIn` (`publico/jogo/trava/Baus.cs`) e compilar.
- **Tecla H em duas janelas.** A branch `eventos-tecla-h` abre os eventos com H. Pelo código, com baú expandido o jogo atende o H do baú antes e os eventos não abrem. Em baú sem expansão o H passa adiante e abriria os eventos por cima do baú. Decidir ao juntar as duas; as duas também mexem no `chat_command.rml`.
