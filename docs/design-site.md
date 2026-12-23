# Estudo de design do site público

Dezembro de 2026. Em 22/12/2026 o David pediu trocar o visual nórdico claro por dark fantasy, junto com o nome MU Fenrir. As seções 4 e 6 já descrevem essa direção.

As capturas em `docs/design/*.jpg` (`cadastro`, `capa-celular`, `capa-desktop` e `ranking`) ainda são do visual anterior e serão trocadas. As telas com ranking usam nomes fictícios do modo de desenvolvimento.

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

Ele também precisa saber, sem letra miúda, que o servidor está em fase de testes e que a senha deve ser só deste jogo.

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

## 4. Direção: MU Fenrir, dark fantasy

**Nome.** Fenrir é o lobo da mitologia nórdica que os deuses acorrentaram. Combina com os servidores Odin e Thor e já é conhecido de quem jogou MU. O domínio não muda.

**Ideia central.** O lobo domina a cena, com noite fechada atrás e uma fortaleza ao longe na névoa. A luz vem de dois lugares: lua fria em cima e brasa embaixo. Cada jogador online é um par de olhos em brasa no escuro da base. Com zero online a cena continua completa. É o único elemento de espetáculo; o resto é quieto.

**Materiais.** Pedra negra no fundo, aço envelhecido em títulos e molduras, névoa para separar os planos, brasa no que está vivo ou se aciona e dourado envelhecido em links e títulos de seção. A página é escura de ponta a ponta. O descanso da vista vem do espaço e do contraste entre planos, não de um bloco claro.

**Paleta.** Variáveis no topo de `estilo.css`, que é a referência se algo divergir daqui.

| Material | Variável e hex | Uso |
|---|---|---|
| Pedra negra | `--breu` `#08090c`, `--pedra` `#101217`, `--pedra-clara` `#1b1e25` | Fundo e painéis, com grão de pedra |
| Aço envelhecido | `--junta` `#2b3039`, `--aco` `#6f7986`, `--prata` `#c3cad3` | Bordas, molduras, subtítulos |
| Névoa | `--texto-cor` `#d9dde2`, `--texto-suave` `#a7afba` | Texto sobre a pedra |
| Dourado envelhecido | `--ouro` `#c9a45c`, `--ouro-claro` `#e8cf98` | Links, títulos de seção |
| Brasa | `--brasa` `#ff7a2a`, `--brasa-clara` `#ffb27a` | Faíscas, olhos, foco do teclado |

Brasa e dourado são acento. Texto corrido fica na cor de névoa.

**Tipografia.** Títulos em Palatino, do próprio sistema, com degradê de metal: prata no título da página, dourado nos de seção. Alegreya Sans 400 e 700 no texto: humanista, de traço caligráfico, clara em formulário e tabela. Corpo de 19 px no desktop. A Grenze Gotisch saiu do site e ficou no nome desenhado nas artes e no tema próprio do jogo. Sem frases em maiúsculas.

**Grade.** Coluna de 72rem alinhada à esquerda, margem mínima de 20 px. Quebras em 64, 54 e 40rem.

**Componentes.** A laje é um painel de pedra com moldura de aço e guarda o que é dado ou ação: fatos, ranking, formulários. O botão é uma chapa de aço com brasa por baixo.

**Voz.** Direta, na segunda pessoa, sem exagero de anúncio. Vazio é convite ("O primeiro lugar está livre"); erro diz o que houve e o que fazer.

**Movimento.** Só na capa: brasas subindo e um par de olhos em brasa por jogador online. Tem botão para parar, pausa fora da tela ou com a aba escondida e não roda com movimento reduzido. Acima de 90 jogadores o desenho para de crescer; o texto traz sempre o número exato.

**Cuidado com símbolos.** Runas, quando aparecem nas artes, são do futhark recente e escrevem só nomes (Fenrir, Odin, Thor). Ficam de fora sinais isolados e runas do futhark antigo apropriados por grupos extremistas.

## 5. Arquitetura e fluxos

Seis páginas num HTML só, com os mesmos endereços de antes: `#inicio`, `#cadastro`, `#baixar`, `#rankings`, `#conta`, `#informacoes`. No desktop, menu no topo com "Criar conta" em destaque. Até 54rem, barra fixa embaixo com as cinco tarefas, ao alcance do polegar, e "Informações" no topo.

- **Visita:** promessa, botões e estado do servidor na primeira dobra; fatos; três passos; ranking e servidores; o que há e o que não há; aviso de projeto de testes.
- **Cadastro:** os avisos da senha ficam ao lado do formulário (abaixo, no celular). O erro aparece junto do campo. Ao terminar, o formulário dá lugar ao próximo passo, baixar o jogo. Cadastro fechado e servidor fora do ar avisam antes de a pessoa preencher.
- **Download:** quatro marcos. No celular, um aviso diz que o jogo é só para Windows e oferece enviar o link para o computador.
- **Jogo:** abrir pelo atalho que o launcher cria, depois escolher Odin ou Thor.
- **Ranking:** no celular, classe, master e guilda descem para baixo do nome, sem rolagem lateral.

Estados cobertos: carregando, vazio, erro com nova tentativa, fora do ar, cadastro fechado, conta sem personagens.

## 6. Arte, fontes e licenças

- **Ilustrações:** a abertura com o lobo e a barra do jogo foram feitas pelo David no Gemini (`docs/design/origem`) e viram as peças do jogo, do site e do launcher em `adaptar-arte.py`. Logo, emblema e faixa das páginas internas são desenhados por código em `telas.html` e fotografados por `gerar-telas.py`.
- **Itens do mercado:** `docs/design/gerar-itens.py` desenha cada item a partir do modelo 3D do cliente, na posição do inventário, e grava em `estatico/itens`, junto com os nomes em português do jogo (`itens.json`). Rodar de novo quando o pacote de dados do cliente mudar (uns 2 minutos).
- **Fontes:** Palatino Linotype, que já vem no Windows, no logo, nos títulos do site, no jogo e no launcher. Em aparelhos sem ela o site usa Palatino, Book Antiqua ou Georgia. [Alegreya Sans](https://github.com/google/fonts/tree/main/ofl/alegreyasans) no texto do site, SIL Open Font License 1.1, servida pelo próprio site com a licença em `estatico/fontes/`.

## 7. Limites

- Desenho e texto não foram testados com jogadores reais. O que mais vale observar é onde param no download.
- O launcher não tem assinatura digital paga, então o Windows pode mostrar um aviso na primeira abertura. O site explica como seguir.
- Ao mudar `estilo.css`, `site.js` ou uma imagem, aumente o `?v=` no `index.html`, senão o navegador pode misturar versão nova e antiga.

Para ver as telas sem banco nem jogo: `python tests/dev.py povoado` dentro de `publico/site` (modos `vazio`, `povoado` e `fora`).
