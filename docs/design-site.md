# Estudo de design do site público

Dezembro de 2026. Em 22/12/2026 o David pediu trocar o visual nórdico claro por dark fantasy, junto com o nome MU Fenrir. As seções 4 e 6 já descrevem essa direção.

Em 24/12/2026 ele achou o resultado amador e pediu um visual moderno. A amostra foi aprovada no mesmo dia, sem os nomes coloridos dos servidores na capa. As seções 4 a 7 descrevem essa versão; as capturas em `docs/design/*.jpg` são dela, com dados fictícios.

## 1. Diagnóstico da primeira versão

Vista no ar em 1440 e 375 px:

- **A arte não carregava o tema.** A capa era texto sobre degradê, com metade da tela vazia no desktop e uma parede de retângulos lisos embaixo. Com zero jogadores, os nichos apagados pareciam imagem que não carregou.
- **Uma cor só.** Índigo no fundo, índigo na pedra, índigo na borda. Sem luz, sem profundidade e sem contraste entre seções.
- **Fontes do sistema.** Palatino e Trebuchet mudam conforme o aparelho e não dizem "jogo".
- **Promessa trocada.** O título explicava a brincadeira das chamas antes de dizer o que é o servidor. Odin, Thor e os 400x, que são o que o jogador procura, só apareciam rolando.
- **Formulários soltos.** Um campo sobre o fundo, sem moldura. O erro aparecia embaixo do botão, longe do campo.
- **Celular.** Marca e menu ocupavam três linhas, perto de 150 px. Nada avisava que o jogo só roda em Windows, e a tabela de ranking precisava de rolagem lateral.

## 2. Quem usa e para quê

Jogador brasileiro que jogou MU há anos, muitas vezes chegando pelo celular por um link de conversa. Em ordem:

1. Decidir em segundos se vale a pena: versão, taxa, se está no ar, se tem gente, se é pago.
2. Criar a conta, inclusive pelo celular.
3. Baixar e configurar no computador, a etapa em que mais se desiste.
4. Voltar para ver o ranking e quem está online.

Ele também precisa saber, sem letra miúda, que a senha deve ser só deste jogo. O aviso de fase de testes saiu em 24/12/2026, quando o David decidiu que o progresso vale de vez.

## 3. Referências

Só estrutura, densidade e acabamento. Nenhum texto, marca, arte ou código foi copiado.

| Site | O que funciona | O que evitar |
|---|---|---|
| [MU GAME Hard](https://hard.mugame.net/index.html) (indicado pelo David) | Estado do servidor, chamada e dois botões na primeira dobra. Faixa de fatos logo abaixo. Página clara com blocos escuros, que descansa a vista. Cantos cortados repetidos em tudo dão unidade | Onze itens de menu, muitos blocos competindo, tudo em maiúsculas. Funciona porque há eventos, loja e mercado reais; aqui ficaria vazio |
| [Mystic Universe](https://www.mysticuniverse.com.br/) | Uma figura grande domina a capa e dá o clima na hora | Texto dentro de caixas sobre a arte, estatística genérica, arte que depende de personagem do jogo |
| [Valheim](https://www.valheimgame.com/pt/) | Ilustração nórdica com céu quente e neve fria. Letra própria e botões com textura do mundo do jogo | Capa que só vende e não informa |
| [Path of Exile](https://www.pathofexile.com/) | Moldura e navegação parecem objeto do jogo | Texto pequeno, colunas apertadas, promoção em volta do conteúdo |
| [Albion Online](https://albiononline.com/home) | Um botão impossível de errar, plataformas visíveis | Vídeo e aviso de cookies cobrindo a primeira dobra |

O mudream.online também foi tentado, mas responde com verificação antirrobô e não foi avaliado.

## 4. Direção: a pintura do jogo, e o resto quieto

**Ideia central.** A capa é a pintura original da tela de carregamento do MU: o cavaleiro entre o fogo e o raio. O cliente a guarda cortada em pedaços e em duas versões de cor; `montar-capa.py` junta tudo de novo. A pintura da Season 6 aparece no meio da página inicial e em Baixar, e o céu da tela de login fica atrás dos títulos das outras páginas.

**O que saiu.** Molduras de metal, cantoneiras, letras em degradê, grão de pedra e o lobo ilustrado da capa. O lobo ficou no ícone ao lado do nome.

**Paleta.** Variáveis no topo de `estilo.css`, que é a referência se algo divergir daqui. Fundo noturno (`--noite`), painel liso (`--painel`), texto cor de osso (`--osso`). Vermelho (`--fogo`) é ação, ouro é destaque e primeiro lugar, azul (`--raio`) é foco do teclado e conjunto antigo, verde (`--vivo`) é item excelente e servidor no ar.

**Tipografia.** Figtree em tudo, de 400 a 900. Grenze Gotisch só no nome MU Fenrir. Sem frases em maiúsculas.

**Mercado.** O item é o protagonista: imagem grande, brilho atrás na cor da raridade, nível no canto. O filtro de tipo usa itens do jogo como ícone. Os botões da vitrine só ficam vermelhos ao passar ou focar, para não brigar com os itens.

**Grade.** Coluna de 76rem alinhada à esquerda, margem mínima de 20 px. Quebras em 70, 54 e 40rem. No celular a vitrine tem duas colunas, e os tipos rolam de lado.

**Voz.** Direta, na segunda pessoa, sem exagero de anúncio. Vazio é convite ("O primeiro lugar está livre"); erro diz o que houve e o que fazer.

**Movimento.** Só na capa: brasas de um lado e faíscas azuis do outro. Tem botão para parar, pausa fora da tela ou com a aba escondida e não roda com movimento reduzido.

## 5. Arquitetura e fluxos

Páginas num HTML só, cada uma com o seu endereço: `#inicio`, `#cadastro`, `#baixar`, `#rankings`, `#noticias`, `#conta`, `#informacoes` e outras. No desktop, menu no topo com "Criar conta" em destaque. Até 54rem, barra fixa embaixo com as cinco tarefas, ao alcance do polegar, e Baixar, Novidades e Doar no topo. "Informações" fica no rodapé.

- **Visita:** promessa, botões e jogadores online na primeira dobra; fatos; itens à venda, que somem se não houver nenhum; ranking e as três últimas notícias; Season 6; três passos; link para as regras.
- **Cadastro:** os avisos da senha ficam ao lado do formulário (abaixo, no celular). O erro aparece junto do campo. Ao terminar, o formulário dá lugar ao próximo passo, baixar o jogo. Cadastro fechado e servidor fora do ar avisam antes de a pessoa preencher.
- **Download:** quatro marcos. No celular, um aviso diz que o jogo é só para Windows e oferece enviar o link para o computador.
- **Jogo:** abrir pelo atalho que o launcher cria, depois entrar no Thor, ou no Odin com VIP.
- **Notícias:** a mais recente, ou a fixada, ocupa a largura toda sobre a pintura; as outras vêm em linhas. A versão do jogo mostra o número no lugar da pintura. Evento diz quando começa e termina, e o verde é só para o que está acontecendo agora. `#novidades`, o endereço de antes, abre na aba Atualizações.
- **Ranking:** no celular, classe, master e guilda descem para baixo do nome, sem rolagem lateral.

Estados cobertos: carregando, vazio, erro com nova tentativa, fora do ar, cadastro fechado, conta sem personagens.

## 6. Arte, fontes e licenças

- **Ilustrações:** a capa, a Season 6, o céu e a prévia do link saem do cliente do jogo por `docs/design/montar-capa.py`. Use um cliente com a arte de fábrica, porque o pacote do launcher troca essas telas. O lobo do ícone e do jogo continua saindo de `gerar-telas.py` e `adaptar-arte.py`.
- **Itens do mercado:** `docs/design/gerar-itens.py` desenha cada item a partir do modelo 3D do cliente, na posição do inventário, e grava em `estatico/itens`, junto com os nomes em português do jogo (`itens.json`). Rodar de novo quando o pacote de dados do cliente mudar (uns 2 minutos).
- **Launcher:** o mesmo visual, em `launcher/app/Janela.cs`. O fundo sai de `montar-capa.py`, e a Figtree vai dentro do programa (`figtree-400.ttf` e `figtree-700.ttf`).
- **Fontes:** Figtree e Grenze Gotisch, as duas com SIL Open Font License 1.1, servidas pelo próprio site com as licenças em `estatico/fontes/`. A Alegreya Sans continua na pasta porque `telas.html` a usa nas artes do jogo.

## 7. Limites

- Desenho e texto não foram testados com jogadores reais. O que mais vale observar é onde param no download.
- O launcher não tem assinatura digital paga, então o Windows pode mostrar um aviso na primeira abertura. O site explica como seguir.
- Ao mudar `estilo.css`, `site.js` ou uma imagem, aumente o `?v=` no `index.html`, senão o navegador pode misturar versão nova e antiga.

Para ver as telas sem banco nem jogo: `python tests/dev.py povoado` dentro de `publico/site` (modos `vazio`, `povoado` e `fora`).
