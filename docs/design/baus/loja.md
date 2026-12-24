# Os dois itens da loja

Aplicado em 23/12/2026, no merge da branch da loja (catálogo 512.2026.2).

Preços só em `launcher/textos/loja.json` (o servidor e o cliente saem dele; nada em `Baus.cs` ou `baus.sql` repete preço). Aprovados pelo David em 23/12/2026.

```json
"bau": {"item": [14, 163], "nome": "Expansão do Baú", "antigo": [282, 350], "opcoes": [[1490]],
        "texto": "Dobra o espaço de um baú (mais 8 x 15), para sempre.#Vale para o próximo baú liberado que ainda não tem, de I a X. Cada compra expande um."},
"bau-extra": {"item": [14, 144], "nome": "Baú Extra", "opcoes": [[1990]],
        "texto": "Libera o próximo baú da conta, na hora e para sempre.#Toda conta tem 2 e pode chegar a 10. Troque de baú pelas abas, sem fechar a janela."}
```

- `categorias.normal.Especial`: pôr `"bau-extra"` logo depois de `"bau"`. A categoria passa de 8 para 9 itens e fecha a página.
- `sem-presente`: pôr `"bau-extra"`. `"bau"` já está lá.
- `MODELOS` em `launcher/loja.py`: entrada `"14-144"`, com o centro medido no modelo 3D.
- Subir `versao`, rodar `loja.py` e `gerar-pacote.py`.
- O número de cada item sai da posição em `itens`: item novo entra sempre no fim da lista.
- Entrega do Baú Extra: `UsoDoBauExtra` (`Baus.cs`), pela chave exata do item. A da Expansão passa pela do grupo 14 (`Loja.cs`), que chama `UsoDaExpansao`: um plugin com a mesma chave do de fábrica fica de fora mesmo com o de fábrica desligado, porque o OpenMU registra todos antes de ler quem está desligado. `baus.sql` desliga o de fábrica, que valia para a conta inteira.
- `baus.sql` só vale na subida seguinte do jogo, como o `preparo.sql`: esperar o "banco preparado" e reiniciar o `mu-online`.
- Depois do merge: `testes/baus-loja.sql` saiu, e `testar_baus.py` usa os códigos do catálogo.
