# Mapas do TAB e minimapa: em andamento

- Pronto e testado na cópia de teste (1920x1080, Lorencia e Devias): `mapa()` em `launcher/programa.py` e `mini_map.rml` / `mini_map.rcss` no tema fenrir.
- `docs/design/gerar-mapas.py` ainda NÃO funciona: para em `Mundo.imagem`, ao abrir as texturas .OZJ ("cannot identify image" e "broken data stream"). Nenhum mapa foi gerado.
- Faltam as imagens dos mundos 7 10 12 19 25 31 40 41 43 47 59 63 65 a 73 e 80. O jogo procura `Data/WorldN/mini_map.OZT` (1024x1024, 4 bytes + TGA de 32 bits, de baixo para cima; linha = X, coluna = Y).
- World6 (Exile) não tem texturas de chão no cliente. 55, 56, 74, 75, 78 e 79 são telas de login e de personagem.
- Não testado: nome do ponto ao passar o mouse (não apareceu nas duas tentativas), sair para a seleção de personagem, outras resoluções, desempenho e `gerar-pacote.py` completo.
- Os scripts daqui abrem o jogo em uma área de trabalho invisível, com caminhos do scratchpad da sessão. Apagar esta pasta antes de ir para a main.
