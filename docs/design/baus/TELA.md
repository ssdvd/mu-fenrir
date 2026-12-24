# Roteiro da prova no jogo (baús)

Só na área de trabalho invisível da prova dos eventos (`testes/prova-eventos/jogo.py`). **Nunca na tela do David:** se não funcionar para os baús, parar e avisar. A vez vem depois da tecla H, com a branch dela já junto nesta base.

## Preparar (precisa do Docker)

1. `testes/ensaio-baus.sh compilar` e `subir`: servidor em 127.127.127.129.
2. Cliente à parte, sem tocar em `cliente/jogo`: `montar.py`, da mesma pasta, com `cliente/prova-baus/jogo` e o IP acima. Ele usa o pacote da pasta em que está, então só vale rodar a cópia desta base.
3. Controle do jogo: `jogo.py` com pasta (`cliente/prova-baus`) e área (`provabaus`) próprias, para não esbarrar na prova dos eventos, e três comandos a mais: `aperta`/`solta` (0x201 e 0x202 separados), `direito` (0x204 e 0x205) e `cliques` (vários sem espera). Hoje ele só tem `clique`, que leva 0,65 s.
4. Primeiro teste, antes de tudo: mouse parado sobre um botão e foto. As mensagens não movem o cursor de verdade, e o jogo pode achar que o mouse saiu da janela. Se o destaque não aparecer, mandar o movimento logo antes da foto; se nem assim, parar e avisar.
5. Três contas ao lado do guardião de Lorencia (146, 113), com itens no inventário e no baú 1, e 100.000 W Coin (C):

| Conta | Liberados | Expandidos | Senha do baú |
|---|---|---|---|
| A | 2 | nenhum | sem |
| B | 5 | I e II | 1234 |
| C | 10 | todos | sem |

   `insert into baus.contas select "Id", 5 from data."Account" where "LoginName" = '...' on conflict (conta) do update set liberados = excluded.liberados;` e uma linha por baú em `baus.expandidos (conta, numero)`.

## O que dá para provar assim

Pela leitura do código, os 15 passos dão: o cliente lê mouse, teclado e texto pelos eventos da janela, e é isso que o `jogo.py` manda. Isso ainda não foi visto funcionando. Precisam de cuidado:

- **1:** foto do botão apertado exige `aperta`, foto e `solta`.
- **2:** os números do teclado podem vir embaralhados. Fotografar primeiro e clicar conforme a foto.
- **6:** cada clique é uma mensagem: um pega o item, outro clica na aba. Foto entre os dois, com o item no mouse.
- **7:** só em parte. `cliques` junta as mensagens, mas não é a mão de uma pessoa. A corrida no servidor já foi provada pelo robô (`clique` e `caos`).

Ficam de fora, em qualquer passo: som, tela cheia, a fluidez dos movimentos e a sensação de arrastar.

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
| 8 | B | Tecla H no baú I e no III | No I abre e fecha a parte de baixo. No III não abre, o botão some, e a janela de eventos também não aparece por cima. Com o baú fechado, H abre os eventos | `h-expandido`, `h-comum` |
| 9 | B | Com a parte de baixo aberta no I, trocar para o III e voltar | No III ela fecha; no I os itens de baixo estão iguais | |
| 10 | A | Loja (X), Especial | Baú Extra a 1.990 e Expansão a 1.490, ícone no centro da caixa, texto inteiro, Presente apagado. Ver também a janela de compra | `loja`, `loja-compra` |
| 11 | A | Comprar e usar o Baú Extra, abrir o baú | "Baú 3 liberado!", 1.990 a menos, a aba III perde o cadeado | `extra-usado` |
| 12 | A | Comprar e usar a Expansão, abrir o baú I | "Baú I expandido!", 1.490 a menos, H abre a parte de baixo, nenhum item a mais na mochila | `expansao-usada` |
| 13 | C | Botão do saldo no baú e `/saldo` | Janela com joias e caixas do inventário e de todos os baús; X e Esc fecham | `saldo` |
| 14 | C | Tecla J depois do saldo | A lista de comandos abre normal, sem a linha `/#saldo` | `comandos` |
| 15 | A | Sair, entrar e abrir de novo | Abas, expansão e itens como ficaram | |

Fotos em 1280 x 720 e, de `abas-10`, `h-expandido` e `saldo`, também em 1920 x 1080 (comando `tamanho`).

## Depois

- Janela de saldo certa: `NoChat = false` em `SaldoPlugIn` (`publico/jogo/trava/Baus.cs`) e compilar.
- A tecla H com o baú aberto fica com a conversa dos eventos, que também cuida do `chat_command.rml`. Aqui, conferir nos passos 8, 13 e 14.
