# Prova única no jogo

Um servidor (o do ensaio) e um cliente, em área de trabalho invisível: nada na tela, no mouse ou no teclado de quem usa o PC. Se a área invisível não funcionar, parar e avisar. Olhar cada foto; nenhuma pode mostrar senha.

## Antes

1. `ensaio-publico.sh subir` (compila tudo) e `ensaio-publico.sh testar` (inteiro). Olhar a CPU logo após ligar.
2. `prova-unica.sh cliente`, `prova-unica.sh servidor`, `prova-unica.sh abrir`. Medir a entrada no jogo.
3. Carregar `testes/prova-unica/mouse.js` com o Frida no processo de `cliente/prova-unica/jogo.pid`: sem ele o jogo lê o mouse de verdade. Depois, `passos focar`.
4. Primeira foto, no login. Preta ou parada: tentar a foto do próprio jogo (Print Screen); se também falhar, parar.

## No jogo

| Conta | O que | Tem de acontecer |
|---|---|---|
| Efeito | Contador | Uma linha (`12:40`) e duas (`1h` sobre `05:30`), 24 horas, dias, efeito sem tempo sem número. Duas fotos com 10 s: o tempo diminui. Gelo some e volta. 800x600, 1280x720 e 1920x1080: dá para ler |
| Efeito | Minimapa e grupo (`prova-unica.sh amigo`, aceitar) | Lista ao lado do minimapa. Com o inventário aberto e tela estreita, os ícones de efeito não encostam na lista |
| Efeito | H | Os 9 eventos, horários de Brasília (Devil Square 01, 05, 09, 13, 17, 21h); H fecha. Ficha inteira à esquerda no primeiro e no último; Invasão Dourada não passa da largura |
| Efeito | J depois do H | Lista de comandos normal |
| Efeito | F1 | Um F1 fecha, Esc e X também. Menu e lista trocam a página e o personagem não anda. Lost Tower com números, set do Cavaleiro Negro, Joias e Teclas dentro da moldura. 1024x768 e tela grande sem emenda. Medir a primeira abertura. H e J certos depois |
| BauB, BauA, BauC | Baús | Os 15 passos de `docs/design/baus/TELA.md`. Com o baú aberto, H e F1 não abrem nada por cima |
| BauA | Poções | Pilha de 200 sobre a de 100: 255 e 45, sem passar. Pacote na loja da Amy com o mesmo preço da tela |
| BauA | Subir de nível | Várias vezes, com gráficos melhorados: sem quadrado claro |
| Equipe | Leo (131, 127) | Pergunta antes do reset; Não não faz nada |
| Equipe | Loja (X) | Abas, preços e textos inteiros |
| Equipe | Opções, Gráficos | Baixo, Médio, Alto e Máximo mudam com o personagem no mapa, sem fechar o jogo |
| Equipe | Habilidades | Dica na barra, na árvore de mestre e perto da borda da tela |

## Depois

Fechar o jogo da prova, `ensaio-publico.sh descer`, fotos de cada tela para o David.
