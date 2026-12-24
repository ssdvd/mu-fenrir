# Baús: o que falta

A regra: 2 baús para toda conta, até 10. O Baú Extra (1.990 W Coin) libera o próximo; a Expansão do Baú (1.490 W Coin) dobra um baú por compra, de I a X.

1. ~~Compilar e testar o servidor~~: `ensaio-baus.sh testar` passou em 23/12/2026.
2. ~~Loja~~: os dois itens já estão no catálogo (`loja.md`).
3. **Ver no jogo aberto**, com `TELA.md`. O pacote já foi gerado e conferido fora do repo em 23/12/2026; os blocos do `Main.exe` só rodaram em memória (`testar_telas_do_bau.py`).
4. Depois de ver a janela de saldo funcionando, `NoChat = false` em `SaldoPlugIn`.

Cuidados que custaram a achar:

- Ao fechar o baú, o cliente manda o 0x82 **duas vezes** (grade normal e expandida). Trocar no primeiro sem esperar o segundo fecha o baú novo no servidor.
- `ReceiveStorageExit` (0x1408447E0) existe, mas ninguém a chama. O ponto certo do 0x82 é 0x14081BBB2.
- O `GetByIdAsync` do OpenMU devolve o depósito **sem os itens**. Por isso `LerAsync` confere a contagem.
- Abrir o saldo fecha o baú: a janela de comandos esconde as outras.
