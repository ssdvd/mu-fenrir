# Baús: parado em 23/12/2026, esperando a loja

Pronto e testado: 5 baús com `/bau`, `/saldo` no chat, teclado da senha centralizado, e os blocos do `Main.exe` para 5 baús (só em memória, com `testes/testar_telas_do_bau.py`).

**Não publicar assim.** A regra mudou e o código ainda não acompanha:

- O David quer 2 baús liberados para todos, no máximo 10, e cada compra na loja do jogo (tecla X) libera o próximo. Ele aprovou o visual das três telas, com as abas em números romanos.
- O código ainda libera 5 (`Quantidade` em `publico/jogo/trava/Baus.cs`; `ABAS` e `AVISO` em `launcher/programa.py`).

Falta, nesta ordem:

1. Partir da branch da loja quando ela estiver pronta. `baus.liberar(conta)` no banco soma um baú e recusa no 10, chamada na mesma transação da cobrança. Provar queda no meio, clique duplo e pacote repetido. Decidir o presente e o preço.
2. Baú trancado não abre, com aviso de que é vendido na loja. O `/saldo` soma todos.
3. Blocos do `Main.exe` para 10 baús. O aviso precisa levar também quantos estão liberados.
4. Servidor: mandar o pacote 0x82 com o byte a mais e a linha `/#saldo` no fim da lista de comandos. Hoje nada disso é enviado.
5. Telas do tema (baú com abas e janela de saldo), que ainda não existem. Corrigir a emenda clara no rodapé do saldo e o texto "os 5 baús".
6. Amostra nova: 10 abas (2 liberadas, e outra com 5), as trancadas com cadeado, e o item na loja.
7. Provar no jogo aberto, combinando antes com o David.

Cuidado: `ReceiveStorageExit` (0x1408447E0) existe, mas ninguém a chama. O ponto certo do 0x82 é 0x14081BBB2.

As amostras saem de `decodificar-arte.py` e depois `amostra.py`, rodados em uma pasta temporária com a subpasta `arte`.
