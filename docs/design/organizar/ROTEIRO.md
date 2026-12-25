# Organizar: a vez do Docker e do jogo

Já provado sem o PC: `testes/organizar/rodar.sh` (sorteios) e `arruma` e `caos`, em `testes/testar_baus.py`, com o robô, no GitHub. Aqui falta ver na tela.

## 1. Servidor

`testes/ensaio-baus.sh compilar`, `subir`, `testar`, `matar`. Um passo por vez, em segundo plano.

## 2. No jogo, em área de trabalho invisível

Cliente montado como em `testes/prova-unica.sh cliente`, com o pacote desta branch. Contas ao lado do guardião de Lorencia: A comum, B com 10 baús, o I expandido, e mochila com 2 extensões. Antes de cada passo e no fim, guardar do banco a lista de itens das contas (Id, tipo, nível, durabilidade, opções) e comparar, sem olhar o lugar.

| # | Fazer | Tem de acontecer |
|---|---|---|
| 1 | Abrir o inventário (V), comum e VIP | Botão ao lado do Zen, barra mais curta sem emenda, 2.000.000.000 de Zen inteiro. Mouse em cima acende e mostra "Organizar o inventário"; apertado escurece |
| 2 | Abrir o baú I e um comum, com 4 e com 5 botões embaixo | O mesmo, com "Organizar este baú". O Zen alinhado à direita não encosta no botão |
| 3 | 800x600, 1280x720 e 1920x1080 | Nada encosta nem some |
| 4 | Abrir o quadro da poção automática | Ele cobre o botão novo, e clicar no quadro não organiza |
| 5 | Mochila com armas, escudos, dois conjuntos misturados, asa, mascote, anéis, joias, caixas, poções e pergaminhos, também nas extensões. Clicar | Agrupa por tipo, na hora. O que está vestido, a loja pessoal, o mascote e a asa não mudam nem piscam |
| 6 | O mesmo no baú I, com a parte de baixo aberta | A janela reabre e a parte de baixo fecha. Itens certos nas duas |
| 7 | Clicar 6 vezes seguidas | Organiza uma vez e avisa para esperar |
| 8 | Item da mochila na mão, e clicar | Volta à mochila, no lugar novo, e nada fica preso no mouse |
| 9 | Item do baú na mão, e clicar no botão da mochila e no do baú | Volta ao baú |
| 10 | Durante troca com outro jogador, com a loja pessoal aberta e na máquina do caos com itens dentro | Recusa com o aviso certo, e nada muda |
| 11 | Clicar em organizar e, na hora, na aba II | Abre o baú II, com título, aba e itens dele |
| 12 | Poções em Q, W, E e R; organizar; apertar cada uma | Bebe a poção certa, e a quantidade na barra não muda ao organizar |
| 13 | VIP com pouca vida, poção automática ligada, organizar | Continua bebendo. Repetir com o MU Helper ligado |
| 14 | Baú lotado, em que não cabe outra ordem | Fica como estava, com aviso |
| 15 | Derrubar o cliente logo depois do clique; entrar de novo | Os mesmos itens |
| 16 | `/organizar` e `/organizar bau` pelo chat e pela lista (J) | Igual aos botões |
