# Baús: o que falta

A regra: 2 baús para toda conta, até 10. O Baú Extra (1.990 W Coin) libera o próximo; a Expansão do Baú (1.490 W Coin) dobra um baú por compra, de I a X.

1. **Compilar e testar o servidor**, com `ROTEIRO.md`. `Baus.cs`, `baus.sql`, o robô e `testar_baus.py` mudaram depois da última compilação e nunca rodaram assim. Precisa da vez do Docker.
2. ~~Loja~~: os dois itens já estão no catálogo (`loja.md`).
3. **Gerar o pacote** e ver no jogo aberto: abas, cadeado, título, botões com e sem a parte de baixo, tecla H ao trocar de baú, janela de saldo, teclado da senha. Nada disso rodou no jogo ainda; os blocos do `Main.exe` só rodaram em memória (`testar_telas_do_bau.py`).
4. Depois de ver a janela de saldo funcionando, `NoChat = false` em `SaldoPlugIn`.

Cuidados que custaram a achar:

- Ao fechar o baú, o cliente manda o 0x82 **duas vezes** (grade normal e expandida). Trocar no primeiro sem esperar o segundo fecha o baú novo no servidor.
- `ReceiveStorageExit` (0x1408447E0) existe, mas ninguém a chama. O ponto certo do 0x82 é 0x14081BBB2.
- O `GetByIdAsync` do OpenMU devolve o depósito **sem os itens**. Por isso `LerAsync` confere a contagem.
- Abrir o saldo fecha o baú: a janela de comandos esconde as outras.
