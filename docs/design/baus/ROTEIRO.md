# Roteiro único dos baús (a vez do Docker)

Tudo em `testes/ensaio-baus.sh`, com projeto, IP, portas e imagens próprios (`mu-baus`). Para se restarem menos de 18 GB no disco. Um passo por vez, em segundo plano:

1. `compilar`: trava, rotina do banco, site e robô. O que mudou e nunca foi compilado: `Baus.cs` (expansão por baú, segundo aviso de fechamento) e `Program.cs` (modos `bau` e `loja` juntos).
2. `subir`: espera o "banco preparado" e reinicia o jogo, como na publicação. Sem isso o catálogo e a troca da entrega da expansão não valem.
3. `testar`: baús e depois a loja inteira.
4. `matar`: repete os baús com outros sorteios e mata o servidor no meio de uma troca. O jogo fica parado no fim.
5. `descer`: apaga só o que é do `mu-baus`.

| O que provar | Onde, em `testar_baus.py` |
|---|---|
| 2 baús para toda conta, até 10; o trancado não abre | `loja` |
| Comprar e usar o Baú Extra (1.990) e a Expansão (1.490): um baú por compra | `loja`; preços lidos do catálogo |
| Recusa sem cobrar: presente, 11º baú, expansão sem baú para expandir | `loja` |
| Clique duplo: 5 usos do mesmo item juntos, 6 e 12 compras coladas | `loja`, `clique` |
| Pedidos simultâneos: 12 liberações e 12 expansões ao mesmo tempo no banco | `corrida` |
| Queda no meio: do banco, do jogador e do servidor | `corrida`, `queda`, `matar` |
| Aviso duplo de fechamento: o robô manda os dois 0x82, como o cliente | toda troca e todo fechamento |
| Nenhum item se perde, se repete ou muda | `conferir` em todas as contas; `caos` e `especiais` |
| Todo W Coin gasto virou baú, expansão ou item guardado | `contas_da_loja`, depois de cada passo |
| A entrega de fábrica da expansão está desligada | conferida antes de começar |
| Os outros itens da loja seguem comprando e entregando | `testar_loja_jogo.py` |

Depois, com a tela combinada com o David: gerar o pacote e ver no jogo aberto abas, cadeado, título, tecla H, saldo, teclado da senha e o ícone do Baú Extra na loja.
