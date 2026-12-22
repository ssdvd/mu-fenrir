# Estudo de design do site público

Dezembro de 2026. Capturas da versão final em [docs/design](design/). As telas com ranking usam nomes fictícios do modo de desenvolvimento.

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

Ele também precisa saber, sem letra miúda, que é um projeto de testes, de fãs, e que a senha deve ser só deste jogo.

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

## 4. Direção: Munin

**Nome.** Munin substitui o provisório "Muralha MU". Na mitologia nórdica é o corvo da memória, um dos dois que voam pelo mundo todo dia e contam a Odin o que viram. O nome junta três coisas deste servidor: Odin, o público que volta por lembrança e a função do site, que é contar quem está online e quem lidera. E começa com "Mu" sem usar a marca. A Muralha não conversava com Odin e Thor. O domínio não muda.

**Ideia central.** Munin pousado na pedra com o próprio nome em runas, sol baixo atrás. Cada jogador online é um corvo voando em volta. Com zero online ele espera sozinho, e a cena continua completa. É o único elemento de espetáculo; o resto é quieto.

**Paleta.** A página começa na noite, passa pela brasa do horizonte e pousa na neve, em vez de ser escura de ponta a ponta.

| Nome | Hex | Uso |
|---|---|---|
| Noite | `#0d1f2b` | Topo, lajes, rodapé |
| Ardósia | `#17323f` | Pedra, marcadores |
| Neve | `#e9f0f1` | Fundo da página, texto sobre escuro |
| Tinta | `#13252f` | Texto sobre neve |
| Ouro de Odin | `#f0b13c` | Botões, primeiro lugar, marca |
| Raio de Thor | `#0d5c82` e `#8fd6f0` | Links sobre neve e sobre noite |

**Tipografia.** Grenze Gotisch 600 nos títulos: tem o corte da letra gótica que o público associa a MU, mas com desenho moderno e legível em português. Alegreya Sans 400 e 700 no texto: humanista, de traço caligráfico, clara em formulário e tabela. Corpo de 19 px no desktop e 18 px no celular, porque ela tem altura-x pequena. Sem frases em maiúsculas.

**Grade.** Coluna de 72rem alinhada à esquerda, margem mínima de 20 px. Quebras em 64, 54 e 40rem.

**Componentes.** A laje, painel escuro de borda lascada como pedra talhada, guarda o que é dado ou ação: fatos, ranking, formulários. O texto fica direto na neve. O botão tem o mesmo corte. Os passos do download são marcos de pedra numerados. A mata fecha a página e vira o rodapé.

**Voz.** Direta, na segunda pessoa, sem exagero de anúncio. Vazio é convite ("O primeiro lugar está livre"); erro diz o que houve e o que fazer.

**Movimento.** Só na capa: neve fina e corvos. Tem botão para parar, pausa fora da tela ou com a aba escondida e não roda com movimento reduzido. Acima de 90 jogadores o desenho para de crescer; o texto traz sempre o número exato.

**Cuidado com símbolos.** As runas são do futhark recente e escrevem só os nomes (Munin, Odin, Thor). Ficaram de fora sinais isolados e runas do futhark antigo apropriados por grupos extremistas, e o raio do martelo é um pictograma, não uma runa.

## 5. Arquitetura e fluxos

Seis páginas num HTML só, com os mesmos endereços de antes: `#inicio`, `#cadastro`, `#baixar`, `#rankings`, `#conta`, `#informacoes`. No desktop, menu no topo com "Criar conta" em destaque. Até 54rem, barra fixa embaixo com as cinco tarefas, ao alcance do polegar, e "Informações" no topo.

- **Visita:** promessa, botões e estado do servidor na primeira dobra; fatos; três passos; ranking e servidores; o que há e o que não há; aviso de projeto de testes.
- **Cadastro:** os avisos da senha ficam ao lado do formulário (abaixo, no celular). O erro aparece junto do campo. Ao terminar, o formulário dá lugar ao próximo passo, baixar o jogo. Cadastro fechado e servidor fora do ar avisam antes de a pessoa preencher.
- **Download:** quatro marcos. No celular, um aviso diz que o jogo é só para Windows e oferece enviar o link para o computador.
- **Jogo:** comando com botão de copiar, depois escolher Odin ou Thor.
- **Ranking:** no celular, classe, master e guilda descem para baixo do nome, sem rolagem lateral.

Estados cobertos: carregando, vazio, erro com nova tentativa, fora do ar, cadastro fechado, conta sem personagens.

## 6. Arte, fontes e licenças

- **Ilustrações:** originais, geradas por [gerar-arte.py](design/gerar-arte.py) em SVG (cena, corvo, mata, pedras e marca). Nada da Webzen. `capa.jpg`, usada só na prévia de links compartilhados, é uma captura da própria página.
- **Fontes:** [Grenze Gotisch](https://github.com/google/fonts/tree/main/ofl/grenzegotisch) e [Alegreya Sans](https://github.com/google/fonts/tree/main/ofl/alegreyasans), SIL Open Font License 1.1, sem nome reservado. Baixadas do repositório `google/fonts` no commit `ba5b6e57`, recortadas para o português por [preparar-fontes.py](design/preparar-fontes.py) e servidas pelo próprio site, com as licenças em `estatico/fontes/`.

## 7. Limites

- Desenho e texto não foram testados com jogadores reais. O que mais vale observar é onde param no download.
- Trocar a linha `jogar.cmd` por um arquivo pronto para baixar reduziria a etapa mais técnica. Ficou de fora porque muda o que o site distribui.
- Ao mudar `estilo.css`, `site.js` ou `favicon.svg`, aumente o `?v=` no `index.html`, senão o navegador pode misturar versão nova e antiga.

Para ver as telas sem banco nem jogo: `python tests/dev.py povoado` dentro de `publico/site` (modos `vazio`, `povoado` e `fora`).
