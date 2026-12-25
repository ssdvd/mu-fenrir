# mu-fenrir

Servidor de MU Online (Season 6) para testes, com o [OpenMU](https://github.com/MUnique/OpenMU), que é open source (MIT).
O projeto se chamava `mu-online`. Serviços do compose, volumes, banco, rede `br-mu` e a pasta `/srv/mu-online` mantêm esse nome de propósito: renomear volume ou banco em uso perde os dados. Os endereços `mu-online.*` levam aos novos, e `/atualizacao/` do antigo segue no ar para os launchers já instalados.

Tem duas versões: a do PC (`docker-compose.yml`), em que só este computador acessa, e a **pública** (`docker-compose.vps.yml`), na VPS.

## Servidor público

| O quê | Endereço |
|---|---|
| Site: cadastro, rankings, conta | https://mu-fenrir.ssdvdlab.tech |
| Jogo | pelo launcher **MU Fenrir**, baixado do site. Sem ele o servidor recusa o login |
| Painel de administração 🔒 tailnet | https://mu-fenrir.priv.ssdvdlab.tech, usuário `admin`, senha em `OPENMU_ADMIN_PASSWORD` no Coolify |

```
internet ─► Traefik ─► mu-online-site ──► API do jogo e esquema "site" do banco
    └─────► portas 44406, 45902 (Odin), 45904 (Thor), 45980 ─► mu-online ─► mu-online-db ◄─ mu-online-backup
tailnet ──► Traefik (tailscale-only) ─► mu-online-painel ─► mu-online
```

- **Isolamento:** a rede do jogo (bridge `br-mu`) só responde; não abre conexão para fora, para a tailnet nem para os outros apps. As regras estão no [ssdvdlab-vps](https://github.com/ssdvd/ssdvdlab-vps), e a rede precisa existir antes do primeiro deploy.
- **Servidores:** Odin (ID 0), só para VIP, e Thor (ID 20), aberto a todos, a 400x e com PvP. **Nunca ponha exigência de entrada em um servidor pelo painel:** gravada no banco, o OpenMU 0.10.1 não sobe mais. A do Odin é posta na memória, por código; a equipe entra sempre, e quem perde o VIP lá dentro sai em 5 minutos (`publico/jogo/trava/SoParaVip.cs`). O nome que o jogador vê sai do `ServerList.json`, instalado pelo launcher. Ao renomear, mude no painel e nesse arquivo e publique uma versão.
- **Bônus de novato:** todo personagem criado ganha XP em dobro (800x) nas primeiras 24 horas de jogo; o tempo só corre com ele conectado, e quem já existia não ganha. O jogador vê no chat quanto falta ao entrar e o aviso quando acaba. Multiplicador e horas mudam no painel, no plugin "Bônus de novato". Fica em `publico/jogo/trava/BonusDeNovato.cs`, e `testes/testar_bonus_novato.py` confere.
- **Bônus inicial:** todo personagem, novo ou antigo, recebe uma vez 1.500 pontos, e quem tem menos de 5 resets vai a 5, com os pontos deles (o novo começa com 2.500). Acontece na primeira entrada no jogo, em `publico/jogo/trava/Reset.cs`; a marca de que já recebeu é o atributo "Pontos a mais no reset" do próprio personagem, gravado junto com os pontos.
- **VIP:** 30 dias por 500 Fenrir Coins, na loja do jogo, por conta; comprar de novo soma o prazo. Quem guarda é o OpenMU (`AccountAttributeGrant` com o atributo "Is VIP"), então dá para ver e mudar no painel, na conta. Tem só um tipo de VIP. O que ele dá, com os números: 500x de XP (`XpAMais`, no `Vip.cs`), 40 itens por 100 mortes contra 30 (`ItemAMais`, no `Loja.cs`; os selos somam por fora), o Odin, reset no nível 380 e por `/reset`, 10% a mais de pontos em cada reset, 16 horas de MU Helper, 3 baús a mais, 20 anúncios no mercado contra 10 (`mercado.sql`), chances maiores nas joias (`Joias.cs`) e na máquina do caos (`MaquinaDoCaos.cs`), poção automática (`PocaoAutomatica.cs`) e os comandos `/resetstats`, `/pkclear`, `/pocao`, `/post` e `/world`. A lista para o jogador está no guia, em Mercado e loja. `testes/testar_vip.py` confere tudo, menos o drop.
- **Joias:** Alma 40% (VIP 50%), mais 10 com sorte; Vida 30% (50%); Harmonia 30% (50%); Bênção 100%. As nossas ficam no lugar das do OpenMU, como os comandos.
- **Poção automática:** o VIP bebe das poções comuns da mochila quando a vida ou a mana cai abaixo de 50%, ou do que ele escolher com `/pocao`; o MU Helper já bebia de vida para todos. Não vale em duelo e não usa as poções de elite. O botão fica no inventário: `botao_da_pocao()` em `launcher/gerar-pacote.py` e `pocao.rcss`. O quadro das porcentagens fica por cima da barra de Zen de propósito: por cima das casas, o clique também pegaria o item de baixo.
- **Horas de MU Helper:** 8 por dia e por conta, ou 16 com VIP, contando junto o `/offlevel`. O dia vira à meia-noite de Brasília. O tempo usado fica em `vip.helper`, no banco, e o servidor o lê uma vez por conta: mudou no banco com o jogo no ar, reinicie o jogo. Quem passa dos 15 minutos finais com ele ligado recebe um aviso no chat.
- **Estado na tela:** a poção automática e o tempo do MU Helper vão ao cliente no pacote 0x82 com o código 17 (`publico/jogo/trava/NaTela.cs`), quando mudam e a cada 10 segundos. `launcher/codigo/pocao.c`, no `Main.exe`, põe isso nas telas.
- **Painel do MU Helper:** `painel_do_helper()` em `launcher/gerar-pacote.py` troca os rótulos que não cabiam e para se algum texto passar da largura; as posições ficam em `helper_config.rcss` e `helper_detail.rcss`, e o visual em `helper.rcss`. A engrenagem, as caixinhas e o botão da poção saem de `docs/design/gerar-botoes.py`.
- **Comandos trocados:** os nossos `/reset`, `/resetinfo`, `/resetstats`, `/pkclear`, `/post` e `/world` tomam o lugar dos do OpenMU com o servidor no ar (`ComandosDoFenrir`, no `Vip.cs`). O registro mostra um aviso "already registered" de cada um na subida: é esperado.
- **Chances da máquina do caos:** do +10 ao +15, 60, 55, 50, 45, 40 e 35% no normal e 75, 65, 55, 50, 45 e 40% no VIP; a sorte soma 10, e o tipo do item não muda nada. Nas outras, o normal tem 10 pontos a menos que o de fábrica, e o VIP soma 15. As do normal ficam no `publico/backup/vip.sql` (lote `chances-1`) e, para a janela do jogo, em `CHANCES` e `APRIMORAR`, no `launcher/gerar-pacote.py`; o que o VIP soma, em `MaquinaDoCaos.cs`. Mudou uma? Mude nos três e no guia. A janela mostra "60% + 15%": o segundo número é o servidor que manda, a cada mudança na máquina, no pacote do bônus de Crywolf (`soma_na_janela()`, em `launcher/programa.py`).
- **Confessor:** limpa o PK por 10 milhões de Zen por morte, em Lorencia, Devias, Noria e Elvenland. É o monstro 372, com a aparência trocada em `NPCS_NOVOS`, no `gerar-pacote.py`.
- **Fila de entrada:** até 4 entradas por segundo, Odin e Thor somados; o resto espera a vez. Com pouca gente ninguém espera. Fica em `publico/jogo/trava/Fila.cs`. Com 81 bots entrando juntos logo após ligar, 22 falhavam sem a fila e nenhum falhou com ela; o último esperou 57 s (30 s com o servidor já aquecido).
- **Spots:** 427 pontos em que os monstros nascem todos juntos, com respawn de 6 s. Cada chegada do menu de mover, como as quatro de Devias e os sete andares da Lost Tower, tem quatro pontos ou mais por perto. Os monstros ficam mais fortes aos poucos, conforme se afasta da chegada, e um ponto forte nunca fica ao lado de um fraco. São 10 monstros por ponto, 15 dentro dos cercados da Arena e 8 fora deles. Os lugares seguem, em parte, os de outros servidores Season 6. Os monstros de fábrica continuam. A lista está em `publico/backup/spots.sql` e entra no banco uma vez só: depois disso, mude pelo painel. O respawn é do monstro, então vale também fora do spot; com 1 s ou menos, o item cai no spot e não onde o monstro morreu. O guia mostra 232; os marcados "fora do guia" ficam para o jogador descobrir. `testes/testar_spots.py` confere.
- **Arena:** as portas dos cercados vêm bloqueadas no mapa original; quem abre é `publico/jogo/trava/Arena.cs`, que também faz quem morre ali renascer no mesmo lugar.
- **Arenas de Lorencia:** duas ilhas no fosso, uma de cada lado da ponte sul. A azul é de x1: é a primeira sala do duelo do OpenMU (`publico/backup/arenas.sql`), e as lutas seguintes ao mesmo tempo vão para a Arena de Duelo. Mortes para vencer, Zen e nível mudam no painel, na configuração de duelo. Na dourada se entra andando, por um portão na muralha, de dentro da cidade; lá dentro o PvP é livre, sem PK nem legítima defesa, e ninguém se acerta de um lado para o outro da borda. `publico/jogo/trava/ArenasDeX1.cs` abre o chão, decide quem acerta quem e faz vencer em um minuto o pedido de duelo sem resposta. O cliente (protocolo 0.11) manda o número do desafiante com os bytes trocados em relação ao servidor (0.10.1), então a resposta vale pela sala e pelo nome. O desenho é `launcher/arenas.py` (chão, relevo e objetos): mudou o lugar? Mude também o `.cs` e o `.sql`. `testes/testar_arenas.py` e `testes/testar_arena_livre.py` lutam de verdade, e `testes/testar_mapa_das_arenas.py` confere os arquivos do mapa sem abrir o jogo.
- **Mestre das Arenas:** na ponte sul de Lorencia (`publico/jogo/trava/MestreDasArenas.cs`). O primeiro clique explica; o segundo põe na fila ou começa o duelo com quem já espera. A fila é por servidor e dura 10 minutos. É o monstro 378, com a aparência trocada em `NPCS_NOVOS`.
- **Limites:** 1,2 núcleo e 2 GB para o jogo; por IP, 3 contas em jogo, 20 conexões e 40 conexões novas por minuto.
- **`mu-online-backup`**, ao subir e uma vez por dia: apaga as contas de fábrica do OpenMU (senha pública), refaz a chave e o usuário de banco do site e grava o dump em `/srv/mu-online/backups`.
- **E-mail no cadastro:** obrigatório nas contas novas e gravado na conta do jogo (`Account.EMail`, visível no painel). Não há envio de confirmação. As contas anteriores ficam sem e-mail e entram normalmente.
- **Fechar o cadastro:** `SITE_CADASTRO_ABERTO=0` no Coolify e redeploy.
- **Somar pontos por valor:** na janela de atributos (C), o `+ N` ao lado do `+` abre um campo para digitar quantos pontos somar, com o máximo que cabe. A tela sai de `somar_pontos()` em `launcher/gerar-pacote.py`, e o `Main.exe` alterado (`somar()` em `launcher/programa.py`) manda o `/add` ao servidor, que confere os pontos livres e o limite de 32.767. O texto dos pontos (`"%d pontos"`) tem de começar pelo número: a tela faz conta com ele.
- **Janela de opções:** a aba Interface só tem idioma, nomes dos itens e FPS. Fonte, tema, pacote de texturas e modelos ficam no padrão: o launcher corrige o `config.ini` do jogador ao atualizar e antes de abrir o jogo (`fixos` em `launcher/fontes.json`). A aba Gráficos tem os presets Baixo, Médio (o padrão do jogo), Alto e Máximo; os valores estão em `CHAVES` e `LISTAS`, em `launcher/gerar-pacote.py`, e os nomes por idioma em `launcher/textos/graficos.json`. Nitidez, movimento melhorado e "+Efeito limitado" não entram nos presets.
- **Painel de comandos:** a tecla J abre a lista de comandos no jogo. O personagem game master vê os de admin primeiro, por assunto (`publico/jogo/trava/Painel.cs`); o jogador comum só vê os dele. Os comandos de admin que o OpenMU traz desligados foram ligados uma vez pelo `preparo.sql`. Os títulos dos assuntos são linhas que não fazem nada.
- **Janela de eventos:** a tecla H mostra os horários (em Brasília), o local e a descrição dos eventos. Quem monta a tela é o servidor (`publico/jogo/trava/Eventos.cs`), na hora em que ela abre, com os horários que estão no painel; evento desligado não aparece. Os textos e a ordem ficam em `Grupos`, nesse arquivo; o visual, no fim do `chat_command.rcss`. No cliente, o código é `launcher/codigo/eventos.c`: depois de mudar, rode `python launcher/codigo/montar.py eventos` e `testes/testar_eventos.py`.
- **Guia do jogo:** a tecla F1 abre o guia, com menu lateral e 97 páginas. Os textos ficam em `launcher/textos/ajuda.json`, e os números de mapas, monstros, spots e sets em `launcher/ajuda-dados.json`, refeito por `launcher/extrair-ajuda.py`. `launcher/ajuda.py` mede cada linha, gera a tela do tema e para se algo não couber; `python launcher/ajuda.py previa <captura> <pasta> [categoria]` desenha as páginas no Chrome, sem abrir o jogo. Mudou spot? Rode também `docs/design/ajuda/mapas.py`, que põe os números nos mapas. Mudou drop, combinação, reset ou evento? Reveja o texto. O X fecha pelo `Main.exe` alterado (`guia()` em `launcher/programa.py`, fonte em `launcher/codigo/ajuda.c`). `testes/testar_guia.py` confere a tela e o programa, e `testes/motor-guia/rodar.sh` clica em todas as abas no motor de telas do jogo.
- **Mercado:** em `#mercado`, os jogadores vendem itens por Joia da Bênção, Joia da Alma e Fenrir Coins. As regras, os saldos e o extrato ficam no esquema `mercado` do banco (`publico/backup/mercado.sql`). Item à venda fica em custódia: é a mesma linha do banco que troca de depósito, nunca uma cópia. Comprar e anunciar o que está guardado vale com o jogador online; mexer no baú passa por `publico/jogo/mercado`, que reserva o login da conta, então ela precisa estar fora do jogo. Contas da equipe não compram nem vendem. As imagens dos itens saem dos modelos do cliente (`docs/design/gerar-itens.py`).
- **Baús:** toda conta tem 2 e pode chegar a 10. O Baú Extra da loja do jogo libera o próximo, e a Expansão do Baú, só para quem já tem os 10, dobra um baú por compra, de I a X. O VIP usa 3 a mais; quando vence, os que têm alguma coisa abrem só para retirar; os dois valem na mesma gravação em que o item é usado, por um gatilho de `publico/backup/baus.sql`. Troca pelas abas da janela ou por `/bau 2`, sem fechar. O baú 1 é o do OpenMU; os extras são depósitos criados vazios na primeira abertura e gravados junto com o inventário (`publico/jogo/trava/Baus.cs`). A senha vale para todos, e cada um tem o seu Zen. O mercado do site só enxerga o baú 1. `/saldo` soma joias (pacotes contam 10, 20 ou 30) e caixas do inventário e de todos os baús. As abas e a janela de saldo saem de `janela_do_bau()` em `launcher/gerar-pacote.py`, dos blocos `abas()` e `aviso_do_bau()` em `launcher/programa.py` e de `baus.rcss` e `saldo.rcss`; o rótulo das abas é `ABAS_DO_BAU`.
- **Buffs e debuffs:** `publico/jogo/trava/Efeitos.cs` corrige o gelo e o veneno de monstro que não acabavam na tela e manda ao jogador o tempo que falta de cada efeito dele, que o cliente mostra na dica do ícone. Ao atualizar o OpenMU, confira se ele já faz isso (MUnique/OpenMU#1476). `testes/testar_efeitos.py` confere com monstros batendo. Ao entrar em um mapa, renascer ou se transformar, o cliente apaga os ícones; o mesmo plugin manda todos de novo, com o tempo certo. O tempo dentro do ícone (`0:08`, `12:40` e, com hora, `1h` sobre `05:30`) vem do `Main.exe` alterado (`contador()` em `launcher/programa.py`, fonte em `launcher/codigo/contador.s`) e do tema (`tempo_dos_efeitos.rcss`). O máximo é o do OpenMU, 24 dias; efeito sem fim não mostra tempo.
- **Zen em party:** o OpenMU divide o Zen pelo XP de cada um, e o XP segue o nível. `publico/jogo/trava/ZenEmParty.cs` divide em partes iguais o que cai no chão, entre os membros por perto na hora da morte. Nos eventos, em que nada cai no chão, continua pelo XP. `testes/testar_zen_party.py` confere com três personagens em party.
- **Círculo de subir de nível:** nos gráficos melhorados, ele começava como um quadrado claro em volta do personagem. `anel()` em `launcher/programa.py` tira só essa textura do filtro. `testes/testar_anel.py` confere no `Main.exe` alterado, sem abrir o jogo.
- **Funções novas no `Main.exe`:** entram na lista `CODIGO_NOVO` de `launcher/programa.py`, que monta a seção `.fcodigo` (lê e executa, nunca escreve). `testes/testar_secao.py` e `testes/testar_contador.py` conferem sem abrir o jogo; `testes/prova-contador.sh abrir` abre o jogo com efeitos de várias durações, em servidor próprio.
- **MU Helper no `Main.exe`:** `launcher/codigo/helper.c` impede o helper de lançar sem parar buff que já está ativo e faz o buff em si mesmo sair no lugar, sem andar até o mouse ou o alvo quando há parede no caminho. `lista_de_itens`, em `launcher/programa.py`, guarda os nomes compridos da lista de outros itens, cortados em 15 letras (é o que cabe, em até 12 nomes). `testes/testar_helper.py` roda as funções do jogo no programa original e no corrigido.
- **Entregar Fenrir Coins:** no jogo, com um personagem game master: `/coins personagem quantidade motivo` (negativo corrige um engano), `/coinsmapa quantidade motivo` para todos os jogadores do seu mapa e `/coinsregistro [personagem]` para ver as 10 últimas entregas.
- **Entregar Fenrir Coins pelo painel do OpenMU:** em Contas, botão Moedas da conta, escolha Fenrir Coins em "Conceder moedas". Entram na hora, com o jogador online ou não, seguem as regras do `/coins` (motivo obrigatório, negativo corrige) e aparecem no `/coinsregistro` com o usuário do painel. A tela é a `MoedasDaConta.razor`, em `publico/jogo/mercado`, criada no lugar da original pelo `MoedasNoPainel.cs`. Os W Coin (C) e (P) saíram do formulário porque o jogo não os usa mais. `testes/testar_painel_moedas.py` confere pelo navegador.
- **Loja do jogo (tecla X):** itens, preços, abas e descrições ficam em `launcher/textos/loja.json`. `python launcher/loja.py` refaz o lado do servidor (`publico/backup/loja.sql`), e o `gerar-pacote.py`, o do cliente; ele também para se um texto não couber na caixa. Mudou algo? Suba o último número de `versao`: o servidor troca o catálogo quando a versão muda. O que cada item faz está em `publico/jogo/trava/Loja.cs`; se mudar o efeito, mude a descrição. Selos e pergaminhos contam em dias corridos (`loja.efeitos`), por personagem. `testes/testar_selos.py` mede o que cada um dá (XP, item a mais, atributos) e confere a troca de mapa: o ensaio roda só a troca e a party; mudou um valor, rode tudo com `gh workflow run CI/CD --ref <branch> -f so_testes=testar_selos`. As moedas são duas: Fenrir Coins, as mesmas do mercado do site, e Pontos Goblin, 100 por hora de jogo. O OpenMU não conhece as Fenrir Coins, então a W Coin (C) da conta serve de passagem na hora da compra e fica sempre em zero (`FenrirCoins`, no `Loja.cs`). Os W Coin de antes viram Fenrir Coins na primeira entrada da conta, uma vez só (`loja.convertidas`). Para dar Fenrir Coins use `/coins`: W Coin posto no painel não vale mais.
- **Comprar em quantidade:** item da loja com `"ate": 120` no `loja.json` (as Caixas de Kundun) ganha um campo para digitar quantos comprar. O catálogo tem uma opção por quantidade, e a tela escolhe a certa (`quantidade()` em `launcher/loja.py` e `quantidade.rcss`), sem mexer no `Main.exe`. Ao usar, o que não couber no inventário vai para o Baú 1; se faltar lugar nos dois, nada é entregue nem gasto.
- **Doações:** na página `#doar` o jogador escolhe o valor, vê quantas Fenrir Coins recebe e gera um Pix (QR code e copia e cola) com o valor e o número da doação. O site não fala com banco nenhum: ele avisa que pagou, a equipe confere o recebimento (o Pix chega identificado como `FENRIR<número>`) e confirma no jogo. `/doacoes` lista as que esperam, `/doacao número sim` entrega e `/doacao número nao` recusa. As faixas ficam em `loja.faixas` (até R$ 50 x10, até 100 x11, até 200 x12, acima x14). A chave é `SITE_PIX_CHAVE`, com `SITE_PIX_NOME` e `SITE_PIX_CIDADE`; sem ela e sem o Mercado Pago, a página diz que ainda não abriu. No jogo, o botão Recarregar da loja abre essa página, e a aba Converter troca cada Fenrir Coin por 5 Pontos Goblin (`troca-g-*` no `loja.json`).
- **Doações pelo Mercado Pago:** com `SITE_MP_TOKEN` (Access Token de produção) e `SITE_MP_SEGREDO` (assinatura secreta) definidos, o Pix sai pela API de Orders, vence em 1 hora e a doação se confirma sozinha; a chave Pix manual deixa de aparecer. A aplicação no painel é própria do MU Fenrir, com o evento "Order (Mercado Pago)" apontando para `https://mu-fenrir.ssdvdlab.tech/api/doacao/aviso`. O aviso precisa da assinatura certa e só diz qual pedido olhar: as Fenrir Coins entram depois de consultar o pedido na API (pago, valor exato, referência `mufenrir-<número>` e o mesmo pedido anotado no banco), uma vez só. Se o aviso não chegar, a página confere sozinha enquanto está aberta e quando o jogador volta a ela. Valor diferente vai para `/doacoes`. Devolução ou contestação tira as Fenrir Coins; o que já foi gasto aparece em `/doacoes` por 7 dias. Devolução parcial e contestação ganha não mexem no saldo, só saem no registro do site. O doador digita o e-mail na hora, porque o Mercado Pago exige, e o site não guarda. Token de teste também começa com `APP_USR`, então o site procura outros sinais de teste (Pix no sandbox, quem recebe `TESTUSER`, conta com a marca `test_user`, aviso com `live_mode` falso): não mostra o Pix, não entrega nada e avisa no registro.
- **Poções:** toda cidade com NPC tem quem venda (a lista está em `publico/backup/pocoes.sql`) e a pilha vai até 255. A venda é em pacote de 255; só a Lala, em Noria, vende também o de 3 da Poção Grande de Vida, porque a combinação de poção de escudo pede exatamente 3.
- **Lojas dos vendedores de poção:** todas começam com o mesmo desenho, vida à esquerda, mana à direita e flechas embaixo (`publico/backup/npcs.sql`). Entra uma vez só; loja mudada no painel não é arrumada.
- **Lahap ao lado dos baús:** quem junta e separa joias fica ao lado do baú principal, um por mapa. O lugar está no `npcs.sql` (os que sobravam saem no `cidades.sql`), e o ponto no mapa do TAB, em `launcher/textos/pontos-a-mais.json`.
- **Lojas dos NPCs e vendedores por classe:** o que cada NPC vende está em `launcher/textos/vendedores.json`; `python launcher/vendedores.py previa <arquivo.png>` escolhe a casa de cada item, refaz `publico/backup/cidades.sql` e desenha as janelas, e para se sobrar casa vazia no meio. Entra uma vez só no banco. Os sete vendedores (590 a 596) são nossos: o lugar, a roupa e a classe deles ficam no `vendedores.py`, e o cliente os conhece pelo `Monsters.json` do pacote. Nenhum NPC vende convite de evento: eles caem de monstro ou saem dos bilhetes da loja do jogo.
- **Falas dos guardas:** em `publico/jogo/trava/Guardas.cs`, por NPC e mapa.
- **Caixas:** toda caixa de equipamento dá sempre um item excelente, nunca zen; a Caixa da Sorte e as de joia ou festa não mudam. Item full (sorte e 2 opções excelentes) sai em 2% e com 2 opções sem sorte em 5%; as duas chances mudam no painel, no plugin "Caixas de item excelente" (`publico/jogo/trava/Caixas.cs`). `testes/testar_itens_npcs.py` confere isto, os guardas, o Lahap e as lojas.
- **Reset no Leo:** ele fica em Lorencia, Devias, Noria e Elvenland. O clique abre uma pergunta, e o reset só sai com o sim, em até um minuto e perto dele (`publico/jogo/trava/ResetComPergunta.cs`). O texto da janela fica em `launcher/textos/jogo.json`; número, custo e pontos vão no chat.
- **Janela do Jerint:** o cliente fecha a janela dele sem avisar, e o servidor recusava qualquer NPC depois disso. `publico/jogo/trava/JanelaDoJerint.cs` corrige; `testes/testar_jerint.py` confere.
- **Fases de itens:** o jogo só gera os itens da fase atual e das anteriores, em drops, chefes, eventos, caixas, Chaos Machine, lojas de NPC e missões. A loja de cash não segue as fases. As listas ficam em `publico/backup/fases.json`: mudar um item de fase é mover a linha dele, e vale depois de publicar e reiniciar o jogo. Para mudar a fase, use `/fase 2` no jogo (só a equipe) e reinicie o `mu-online` no Coolify; `/fase` sozinho mostra a atual, que fica em `fases.estado`, no banco. Voltar é igual a avançar. Caixa ou chefe que daria item bloqueado dá o liberado mais parecido. Quem já tem um item bloqueado continua com ele. O `/item` não olha a fase. As regras estão em `publico/backup/fases.sql`.
- **Limite de opções excelentes:** 2 por item e 3 em anéis e pendentes, também no `fases.json`. Vale para o que o jogo gera; o `/item` e o `personagens-admin.sql` não obedecem.
- **Gemstone:** cai de qualquer monstro dos mapas de Kanturu (37, 38 e 39) e de nenhum outro, com 0,2% por item sorteado, cerca de uma a cada 500 mortes. A chance e os mapas ficam em `drops-por-mapa`, no `fases.json`. Quem refina a pedra é a Elphis, no mapa do evento de Kanturu. Para lutar no evento é preciso o Moonstone Pendant, que cai nos mapas 37 e 38, a 0,1%. Quando alguém vence, a torre fica aberta por 23 horas para qualquer personagem do nível 350 em diante, sem pendente.
- **Joias dos monstros:** 0,5% por morte, divididos por igual entre Caos, Bênção, Alma, Vida e Criação, cada uma só de monstro do nível dela para cima. Mude em `joias-dos-monstros`, no `fases.json`. Monstros, mapas e contas em [docs/drop-de-joias.md](docs/drop-de-joias.md).
- **Virar game master:** a conta de jogo `admin`, criada no painel, nasce GM, e os personagens dela também. Para outra conta, mude no painel o estado da conta e do personagem, com ela fora do jogo.
- **Personagens completos da equipe:** `publico/ferramentas/personagens-admin.sql`.
- **Se criar um usuário próprio no painel**, o OpenMU desativa a chave do site; reinicie o serviço `mu-online-backup` para religar.
- **Idioma do painel:** português quando o navegador está em português; dá para trocar no seletor do menu. Os textos ficam em `publico/jogo/trava/idioma`, uma pasta por biblioteca do OpenMU, um arquivo `chave=texto` por grupo; o que faltar sai em inglês. A versão do PC (`docker-compose.yml`) usa a imagem original, sem essa tradução.
- **Variáveis no Coolify:** `DB_ADMIN_PW`, `OPENMU_ADMIN_USER`, `OPENMU_ADMIN_PASSWORD`, `IP_PUBLICO`, `SITE_DB_PW`, `SITE_CHAVE_API`, `SITE_SEGREDO_SESSAO`, `SITE_CADASTRO_ABERTO`, `SITE_PIX_CHAVE`, `SITE_PIX_NOME`, `SITE_PIX_CIDADE`, `SITE_MP_TOKEN`, `SITE_MP_SEGREDO`.
- **Ensaiar antes de publicar:** `bash testes/ensaio-publico.sh subir`, depois `testar` e `descer`. Com outro ensaio no ar, defina `PROJETO_ENSAIO`, `IP_ENSAIO`, `PORTA_ENSAIO` e `PORTA_ENSAIO_PAINEL`. O CI faz o mesmo e, na `main`, publica no Coolify.

### Launcher e trava de versão

`MU-Fenrir.exe` (fontes em `launcher/app`) instala, atualiza e abre o jogo em `%LOCALAPPDATA%\Programs\MU Fenrir`. O cliente original vem do GitHub do MuMain. Do nosso site vêm o launcher, o `ServerList.json`, o manifesto e o `fenrir.tar.gz`.

- **Pacote `fenrir.tar.gz`:** texturas, textos em português (`launcher/textos`) e receitas. As texturas das telas são a arte original ampliada, então derivam da arte da Webzen: o David decidiu publicar assim em 22/12/2026, ciente do risco. O MuMain não tem licença publicada, e os arquivos dele não vão no pacote: cada receita (`launcher/derivar.py`, `programa.py`) diz o que trocar no arquivo que o jogador já baixou, e o launcher aplica no PC dele, conferindo o sha256 antes e depois.
- **Sons e músicas:** o cliente do MuMain vem sem nenhum. O launcher busca 907 arquivos (290 MB) direto no zip do cliente oficial da Webzen, só os trechos listados em `atualizacao/audio.json`, e confere o sha256 de cada um. Nada disso fica no repo nem no nosso site. É a última etapa: se a Webzen tirar o arquivo do ar, o launcher avisa, deixa jogar e tenta de novo na próxima abertura. Três sons do Castle Siege que nenhum cliente traz usam os mais parecidos (`SONS_PARECIDOS` em `gerar-pacote.py`).
- **Telas do jogo:** o tema `fenrir` herda as telas originais (`legacy`) e troca a letra, os números da barra e o tamanho do logo. As texturas ficam em `Data/TexturePacks/fenrir`.
- **Manifesto** `publico/site/app/estatico/atualizacao/versao.json`: assinado com a chave `%USERPROFILE%\.munin\assinatura.pem`, que **não está no repo**. A pasta guarda o nome antigo do projeto de propósito. Sem a chave não dá para publicar atualização que os launchers instalados aceitem: guarde uma cópia.
- **Trava:** cada versão tem um serial novo, que o launcher grava no `Main.exe`. O plugin `Fenrir.Trava.dll` (fontes em `publico/jogo/trava`) recusa no login quem tiver outro serial. O login original do OpenMU fica desligado: se o plugin falhar, ninguém entra.
- É controle de versão, não antitrapaça: quem souber mexer em executáveis consegue copiar o serial da versão atual.

**Novidades** (`publico/site/app/estatico/novidades.json`): fonte única da página Novidades, da faixa na página inicial e do quadro do launcher. Quem termina uma mudança que o jogador percebe escreve uma linha na primeira entrada, em `novo`, `melhorou` ou `corrigido`, com texto para jogador e sem falar de código. Enquanto não tem `versao` e `data`, a entrada é da próxima versão e não aparece em lugar nenhum. Se a primeira já tem data, crie outra acima dela. O `publicar.py` recusa versão sem novidades, e o teste do site confere que a última lançada é a do manifesto. Corrigir o texto de uma versão antiga não exige publicar outra: basta o deploy do site. O `resumo` da última é exceção: também está no manifesto assinado e precisa ficar igual.

**Publicar uma versão nova** (obriga todos a atualizar):

1. Mudou o cliente? Atualize `launcher/fontes.json` (URL, sha256, tamanho) e ponha o `Main.exe` original em `cliente/Main.original.exe`.
2. Mudou a arte? Rode, nesta ordem: `gerar-telas.py` (logo, ícone e faixa do site, precisa do Chrome), `ampliar-telas.py <realesrgan> <parte> <partes>` (todas as telas, em etapas) e `adaptar-arte.py <realesrgan>` (barra que o David fez no Gemini, em `docs/design/origem`). A abertura e a troca de mapa são de `abertura.py <cena ampliada>`, com a pintura do site. Ficam em `docs/design` e usam o [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) ncnn-vulkan.
   Mapas do TAB e do minimapa: `gerar-mapas.py <pasta Data do cliente> docs/design/mapas` desenha os que o cliente não tem (precisa de numpy e Pillow). NPCs e portais deles ficam em `launcher/textos/pontos-dos-mapas.json`.
3. Mudou arte, texto ou tema? `python launcher/gerar-pacote.py <pasta do MuMain v1.51.0>` refaz o `fenrir.tar.gz`. A pasta é o código-fonte do MuMain nessa versão, e o pacote de dados precisa estar em `cliente/downloads`. De outra worktree, aponte a pasta com `CLIENTE_MU`.
   **Descrição das habilidades:** os textos ficam em `launcher/textos/descricoes.json` e aparecem embaixo da dica, na barra e na árvore de mestre. O gerador para se faltar habilidade, se o texto passar de 300 letras ou se a unidade não bater com o servidor. Mudou habilidade no servidor? `python launcher/extrair-habilidades.py <container do Postgres>` relê o banco. Teste sem abrir o jogo: `python testes/testar_descricoes.py`.
   **Descrição dos itens de consumir:** os textos ficam em `launcher/textos/consumiveis.json` (os da loja vêm do `loja.json`, e os orbes e pergaminhos de habilidade, do `descricoes.json`). `launcher/consumiveis.py` põe cada um em `Data/Items`, que o jogo já lê. Mudou uma chance no `Joias.cs` ou um efeito no `Loja.cs`? Mude o texto: `python testes/testar_consumiveis.py cliente/originais` compara os números.
   Mudou a lista de áudios que o jogo pede? `python launcher/gerar-audio.py <pasta de um cliente> <pasta com os áudios já baixados>` refaz o `audio.json`.
4. Mudou o launcher, inclusive o fundo ou o ícone que o passo 2 gera? Suba `launcher_versao` em `launcher/fontes.json` e rode `bash launcher/compilar.sh`.
5. Confira o que mudou para o jogador na primeira entrada de `publico/site/app/estatico/novidades.json` (veja abaixo).
6. Sempre por último: `python launcher/publicar.py 1.1.1`. Ele põe a versão e a data nessa entrada e assina o tamanho e o sha256 do pacote e do launcher. Se um dos dois for refeito depois, o launcher recusa o arquivo até você publicar de novo, com número maior.
7. Commit e push. O deploy troca o site e o servidor juntos e derruba quem estiver jogando.

O que o `preparo.sql`, o `loja.sql`, o `baus.sql`, o `spots.sql`, o `pocoes.sql`, o `npcs.sql`, o `vip.sql` e o `fases.sql` mudam em servidores, itens, limites, plugins e monstros só vale na subida seguinte do jogo. Se um deles mudou, espere o `mu-online-backup` registrar "banco preparado" e reinicie o `mu-online`.

Teste do launcher (Windows): `python testes/testar_launcher.py cliente/teste-launcher`.

O site não distribui o cliente: o launcher baixa do GitHub do MuMain. Direção visual em [docs/design-site.md](docs/design-site.md).

# Versão do PC

## Como funciona

```
cliente ──► connect server (44405 / 44406) ──► lista de servidores
   └──────► game servers (45901 a 45906) e chat (45980)
navegador ► painel (127.0.0.1:8090)
                 └── todos no container mu-online ──► PostgreSQL (sem porta publicada)
```

| Endereço | Para quê |
|---|---|
| `127.127.127.127:44406` | cliente open source ([MuMain](https://github.com/sven-n/MuMain)) |
| `127.127.127.127:44405` | cliente original |
| http://127.0.0.1:8090 | painel de administração |

Use `127.127.127.127`: o cliente bloqueia `127.0.0.1`.

## Rodar

```bash
bash scripts/criar-env.sh   # gera as senhas no .env (só na primeira vez)
docker compose up -d --wait
```

O usuário do painel é `admin` e a senha está em `OPENMU_ADMIN_PASSWORD`, no `.env`.

Parar: `docker compose down`. **Não use `-v`**: apaga contas e personagens.

## Contas de teste

A senha é igual ao usuário: `test0` a `test9` (níveis 1 a 90), `test300`, `test400`, `testgm` (game master),
`ancient`, `socket`, entre outras.

## Testar

```bash
python testes/testar_servidor.py
```

O teste pede a lista de servidores, conecta em cada game server, no chat e confere se o painel exige login.

Quantos jogadores aguenta: veja o [teste de carga](testes/carga/README.md).

## Cliente e atalho

Com o Docker Desktop aberto, `jogar.cmd` liga o servidor e abre o cliente em `cliente/jogo`. Para refazer a pasta:

1. Baixe de [Mutizens/MuMain](https://github.com/Mutizens/MuMain/releases/tag/v1.51.0) o pacote `MuMain-windows-native-x64-release-editor-off-no-data.tar.gz`
   e os dados [`data-1dca1ec64c46e125`](https://github.com/Mutizens/MuMain/releases/tag/data-1dca1ec64c46e125).
2. Extraia os dois em `cliente/jogo`.
3. Em `config.ini.template`, use `Name=mu-online`, `Language=Por`, `Locale=pt` e `ServerIP=127.127.127.127`.

O pacote de dados não traz sons nem músicas, então o jogo roda mudo. O log fica em `%APPDATA%\MuMain\mu-online\MuError.log`.
