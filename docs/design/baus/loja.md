# O que entra na loja quando a branch dela chegar

Preços só em `launcher/textos/loja.json` (o servidor e o cliente saem dele; nada em `Baus.cs` ou `baus.sql` repete preço). Aprovados pelo David em 23/12/2026.

```json
"bau": {"item": [14, 163], "nome": "Expansão do Baú", "antigo": [282, 350], "opcoes": [[1490]],
        "texto": "Dobra o espaço de um baú (mais 8 x 15), para sempre.#Vale para o próximo baú liberado que ainda não tem, de I a X. Cada compra expande um."},
"bau-extra": {"item": [14, 144], "nome": "Baú Extra", "opcoes": [[1990]],
        "texto": "Libera o próximo baú da conta, na hora e para sempre.#Toda conta tem 2 e pode chegar a 10. Troque de baú pelas abas, sem fechar a janela."}
```

- `categorias.normal.Especial`: pôr `"bau-extra"` logo depois de `"bau"`. A categoria passa de 8 para 9 itens e fecha a página.
- `sem-presente`: pôr `"bau-extra"`. `"bau"` já está lá.
- `MODELOS` em `launcher/loja.py`: falta a entrada `"14-144"`. O encaixe parte do `14-11`, `(.5, .95, 0, 0, .0035, ...)`; o centro precisa ser medido.
- Subir `versao`, rodar `loja.py` e `gerar-pacote.py`.
- Entrega: nada a mudar em `Loja.cs`. `UsoDoBauExtra` e `UsoDaExpansao` (`publico/jogo/trava/Baus.cs`) têm a chave exata do item, que vale antes da do grupo. `baus.sql` desliga a entrega original da expansão, que valia para a conta inteira.
- `baus.sql` só vale na subida seguinte do jogo, como o `preparo.sql`: esperar o "banco preparado" e reiniciar o `mu-online`.
- Depois do merge: `testes/baus-loja.sql` sai, e `testar_baus.py` passa a usar os códigos do catálogo.
