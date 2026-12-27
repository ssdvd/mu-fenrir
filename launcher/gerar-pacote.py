"""Monta o pacote do MU Fenrir: tema das telas, texturas, textos, ajustes das telas e receitas para o launcher aplicar no cliente original.

Uso: python launcher/gerar-pacote.py <pasta do MuMain v1.51.0> [--testar <pasta de um cliente>]

Precisa do pacote de dados e do Main.original.exe em cliente/ (fora do git). O MuMain não tem licença publicada, então
nada dele entra no pacote: só o que é nosso e receitas que partem dos arquivos que o jogador já baixou.
"""
import gzip
import io
import json
import os
import re
import struct
import sys
import tarfile
from pathlib import Path

import ajuda
import arenas
import consumiveis
import derivar
import descricoes
import loja
import programa
import vendedores

AQUI = Path(__file__).parent
CLIENTE = Path(os.environ.get("CLIENTE_MU") or AQUI.parent / "cliente")  # a variável serve a outra worktree
DADOS = CLIENTE / "downloads/MuMain-data-1dca1ec64c46e125.tar.gz"
ORIGINAIS = CLIENTE / "originais"
SAIDA = AQUI.parent / "publico/site/app/estatico/atualizacao/fenrir.tar.gz"
TELAS = "Data/Interface/RmlUi"
CIFRA = bytes((0xFC, 0xCF, 0xAB))

# Mudanças nas telas originais. O tema "fenrir" herda o "legacy" e troca só estes arquivos.
VERTICAL = "left: -11.5dp; top: 11.5dp; width: 39dp; line-height: 16dp; font-size: 10dp; transform-origin: center center; transform: rotate(-90deg);"
TROCAS = {
    **{f"{n}.rml": [(">Quest<", ">Missões<")] for n in ("my_quest_info", "quest_progress", "quest_progress_etc")},
    "hud_status.rml": [("Macro Time", "Tempo de macro")],
    # Tempo que falta no ícone de cada efeito. O Main.exe alterado (contador() em programa.py) entrega o fim desta marcação.
    "buff_strip.rml": [('href="buff_strip.rcss"/>', 'href="buff_strip.rcss"/><link type="text/rcss" href="tempo_dos_efeitos.rcss"/>'),
        ('<div class="buff-icon-art" data-style-decorator="buff.decorator"></div>',
         """<div class="buff-tempo" data-rml="'&lt;i style=&quot;decorator:' + buff.decorator"></div>""")],
    "themes/legacy/char_info_balloon.rcss": [("font-family: Cousine;", "font-family: Palatino Linotype;")],
    # Criação de personagem: "Vitalidade" é mais comprido que o inglês e encostava no número.
    "themes/legacy/char_make.rcss": [("\tleft: 22px;\n}\n.stat-label", "\tleft: 12px;\n}\n.stat-label"),
        ("\tleft: 54px;\n\tcolor: #ffb400;", "\tleft: 68px;\n\tcolor: #ffb400;")],
    # Teclado da senha do baú: o botão tem 18 de altura, mas herdava a linha de 30 dos botões grandes, e o número caía na borda de baixo.
    "themes/legacy/generic_confirm_dialog.rcss": [("\twidth: 26dp;\n\theight: 18dp;\n\tmargin: 1dp;", "\twidth: 26dp;\n\theight: 18dp; line-height: 18dp;\n\tmargin: 1dp;")],
    # O logo original estica com a janela; o nosso mantém a proporção de 2 para 1.
    "themes/legacy/login_scene.rcss": [("left: 34%; top: 5.2083%; width: 32%; height: 21.3333%;", "left: 50%; margin-left: -26vh; top: 4%; width: 52vh; height: 26vh;"),
        # O crédito sai da tela de login; continua na tela de créditos do jogo e na página Informações do site.
        (".line--copyright { width", ".line--copyright, .line--rights { display: none; } .line--copyright { width")],
    # A lista do grupo fica à esquerda do minimapa, alinhada com ele no alto (o minimapa ocupa 101 unidades da borda, ver mini_map.rcss).
    "themes/legacy/party_list.rcss": [
        ("left: calc(var(--world-right, 100%) - 79px * var(--dock-scale, 1));", "left: calc(var(--world-right, 100%) - 104px * var(--overlay-scale-y) - 77px * var(--dock-scale, 1));"),
        ("top: max(calc(var(--workspace-top, 0px) + 14px * var(--dock-scale, 1)), calc(var(--workspace-bottom, 100%) - 418px * var(--dock-scale, 1)));", "top: calc(6px * var(--overlay-scale-y));"),
    ],
    # Cada número fica dentro do próprio medidor. Os tubos são estreitos, então os deles sobem na vertical.
    # A poção sobe um pouco e a quantidade fica embaixo dela, no canto do espaço.
    "themes/legacy/main_frame.rcss": [
        ("#bar_hp .gauge-num { left: -25.25dp; }", "#bar_hp .gauge-num { left: 0dp; top: 14dp; width: 45dp; }"),
        ("#bar_mp .gauge-num { left: -20dp; }", "#bar_mp .gauge-num { left: 0dp; top: 14dp; width: 45dp; }"),
        ("#bar_sd .gauge-num { left: -35dp; top: 31dp; }", "#bar_sd .gauge-num { " + VERTICAL + " }"),
        ("#bar_ag .gauge-num { left: -40.5dp; top: 31dp; }", "#bar_ag .gauge-num { " + VERTICAL + " }"),
        ("\tleft: 19dp;\n\ttop: 14dp;\n\ttransform: translateX(-50%);", "\tright: -4.5dp;\n\ttop: 15.5dp;\n\ttext-align: right;"),
        ("\tfont-size: 12dp;\n\tline-height: 12dp;\n\twhite-space: nowrap;\n\tpointer-events: none;\n}\n\n/* The original's hotkey row",
         "\tfont-size: 10dp;\n\tline-height: 10dp;\n\twhite-space: nowrap;\n\tpointer-events: none;\n}\n\n/* The original's hotkey row"),
        # Letra desenhada no tamanho final, sem encolher depois: encolher borra.
        ("\tfont-size: 11dp;\n\ttransform: scaleX(0.91);\n\ttransform-origin: center top;", "\tfont-size: 11dp;\n\n"),
        (".item-icon { position: absolute; left: 0; top: 0;", ".item-icon { position: absolute; left: 0; top: -4dp;"),
    ],
}


# O jogo pede estes sons do Castle Siege, mas nenhum cliente que achamos traz os arquivos. Usa os mais parecidos que existem.
SONS_PARECIDOS = {
    "SOUND_BC_SHIELD_SPACE_DIS": ("oProtectionDis", "oGuardStoneDis"),
    "SOUND_BC_GUARDIAN_ATTACK": ("mGMercAttack", "mSpearMercAttack"),
    "SOUND_BMS_STUN_REMOVAL": ("sDStunCancel", "sDMagicCancel"),
    "SOUND_BMS_VISIBLE": ("sDStunCancel", "sDTrans"),
}


def sons_parecidos(dados: bytes) -> bytes:
    for som, (falta, parecido) in SONS_PARECIDOS.items():
        inicio = f'"id": "{som}", "file": "Data/Sound/BattleCastle/'
        antes = f"{inicio}{falta}.wav".encode()
        assert dados.count(antes) == 1, som
        dados = dados.replace(antes, f"{inicio}{parecido}.wav".encode())
    json.loads(dados.decode("utf-8-sig"))
    return dados


# O que aparece em cada aba do baú, de 1 a 10. Para usar números comuns: [str(n) for n in range(1, 11)].
ABAS_DO_BAU = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]


def janela_do_bau() -> list[tuple[str, str]]:
    """Abas de 1 a 10, título com o número e botão do saldo. O clique usa o do botão de baú expandido, com um número (abas() em programa.py)."""
    abas = "".join(f"""<div class="aba aba-{chr(96 + n)}" data-event-click="storage_expand_click({n})"><div class="aba-luz"></div>"""
                   f"""<span class="sharp-text sharp-centre t-aba">{nome}</span>"""
                   f"""<div class="aba-cadeado" data-hint="Baú {nome} trancado. O Baú Extra, na loja do jogo (X), e o VIP liberam mais."><div></div></div></div>"""
                   for n, nome in enumerate(ABAS_DO_BAU, 1))
    titulos = "".join(f"""<div class="titulo-bau titulo-{chr(96 + n)}"><span class="sharp-text sharp-centre t-titulo-bau" data-class-trancado="title_locked">"""
                      f"""Baú {n} ({{{{title_locked ? 'Trancado' : 'Aberto'}}}})</span></div>""" for n in range(1, 11))
    saldo = """<div id="btn_saldo" class="stor-btn stor-btn-saldo" data-event-click="storage_expand_click(11)" data-hint="Saldo de joias e caixas"></div>"""
    organizar = """<div class="zen-ponta"></div><div class="stor-btn fo-botao" data-event-click="storage_expand_click(12)" data-hint="Organizar este baú"></div>"""
    return [
        ('href="storage.rcss"/>', 'href="storage.rcss"/><link type="text/rcss" href="baus.rcss"/><link type="text/rcss" href="organizar_bau.rcss"/>'),
        ("""data-style---text-px="text_px + 'px'">""", """data-style---text-px="text_px + 'px'" data-class-com-parte="expand_visible">"""),
        ("<!-- The item_grid grid", f'<div id="abas">{abas}</div>{titulos}<!-- The item_grid grid'),
        ('<div id="btn_expand"', organizar + saldo + '<div id="btn_expand"'),
    ]


def somar_pontos() -> list[tuple[str, str]]:
    """Janela de atributos: ao lado do +, um campo para digitar quantos pontos somar.

    A tela não tem variáveis nossas, então usa duas do jogo que não mudam: cmd_hint guarda o atributo aberto (10 a 14) e
    exit_tooltip, o valor digitado. O jogo entrega os pontos livres como texto; "1200 pontos" * 1 vale 1200. O clique leva
    atributo + 8 * quantidade, e o Main.exe alterado (programa.py) manda o /add. Quem confere de verdade é o servidor.
    """
    limite, atributos = 32767, ("str", "agi", "vit", "ene", "cmd")

    def escolher(valores: list[str]) -> str:
        return "".join(f"cmd_hint == {10 + i} ? {v} : " for i, v in enumerate(valores[:-1])) + valores[-1]

    pontos, valor = "(levelup_point_text * 1)", "(exit_tooltip * 1)"
    # Com item ou poção o número da tela é maior que o do personagem; aí só o servidor sabe quanto cabe, e ele cobra só o que coube.
    cabe = "(" + escolher([f"({a}_value_source == 'base' ? {limite} - {a}_value_text : {limite})" for a in atributos]) + ")"
    maximo = f"({pontos} < {cabe} ? {pontos} : {cabe})"
    inteiro = f"({valor} | format(0))"
    vale = f"({valor} >= 1 && {valor} <= {maximo})"
    passou = f"({valor} > {maximo})"
    enviar = f"cmd_hint - 10 + 8 * {inteiro}"
    aviso = (f"{valor} > {pontos} ? 'Você só tem ' + {pontos} + ' pontos livres' : {passou} ? 'Só cabem mais ' + {cabe} + ' neste atributo' : "
             f"{maximo} < 1 ? 'Este atributo já está no máximo' : 'Você pode somar até ' + {maximo}")
    e = lambda x: x.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")  # noqa: E731
    quadro = (f"""<div class="sp-quadro" data-if="can_level_up &amp;&amp; cmd_hint >= 10"><span class="sharp-text sp-titulo">Somar em {{{{{escolher([a + '_label' for a in atributos])}}}}}</span>"""
              """<div class="sp-fechar" data-event-click="cmd_hint = 2"><span class="sharp-text sharp-centre">×</span></div>"""
              f"""<div class="sp-caixa" data-class-erro="{e(passou)}"></div>"""
              f"""<div class="sp-maximo" data-event-click="exit_tooltip = {e(maximo)}"><span class="sharp-text sharp-centre sharp-middle">Máx.</span></div>"""
              f"""<div class="sp-somar" data-class-travado="{e('!' + vale)}" data-event-click="chainfo_increase_stat({e(f'{vale} ? {enviar} : -1')}); cmd_hint = 2"><span class="sharp-text sharp-centre sharp-middle">Somar</span></div>"""
              f"""<span class="sharp-text sp-aviso" data-class-erro="{e(passou)}">{{{{{e(aviso)}}}}}</span>"""
              """<span class="sharp-text sp-limite">Máximo por atributo: 32.767</span></div>""")
    trocas = [
        ('href="character_info.rcss"/>', 'href="character_info.rcss"/><link type="text/rcss" href="somar_pontos.rcss"/>'),
        ('data-class-vitality-two-lines=', 'data-class-com-pontos="can_level_up" data-class-vitality-two-lines='),
        ('chainfo_line_hover(cmd_hint)', 'chainfo_line_hover(2)'),
        ('data-attr-data-hint="exit_tooltip"', 'data-hint="Fechar (C)"'),
        ('<!-- Bottom action row', quadro + '<!-- Bottom action row'),
    ]
    # O botão manda "/add str 65535", que o quadro de somar nunca manda, e o servidor abre a janela com tudo (publico/jogo/trava/Atributos.cs).
    campos = f"""<div class="sp-tudo" data-event-click="chainfo_increase_stat({8 * 65535})" data-hint="Todos os atributos"><div class="sp-losango"></div><span class="sharp-text sp-tudo-texto">Ver tudo</span></div>"""
    for i, a in enumerate(atributos):
        some = "!can_level_up" + (" || !show_charisma" if a == "cmd" else "")
        aberto = f"cmd_hint == {10 + i} &amp;&amp; can_level_up"
        # O campo vem depois do quadro para ficar por cima dele, e o desenho do botão logo depois do campo, para acender junto. Enter soma e deixa o campo pronto para outro valor.
        campos += (f"""<input type="text" class="text-field sharp-text sp-campo sp-{i}" maxlength="5" data-attr-value="exit_tooltip" data-class-hidden="{some}" data-class-aberto="{aberto}" """
                   f"""data-event-focus="exit_tooltip = cmd_hint == {10 + i} ? exit_tooltip : ''; cmd_hint = {10 + i}" """
                   f"""data-event-change="chainfo_increase_stat({e(f'(ev.linebreak && {vale}) ? {enviar} : -1')}); exit_tooltip = {e(f'(ev.linebreak && {vale})')} ? '' : ev.value"/>"""
                   f"""<div class="sp-n sp-{i}" data-class-hidden="{some}" data-class-aberto="{aberto}"></div>""")
    trocas[4] = (trocas[4][0], quadro + campos + trocas[4][0])
    return trocas


def botao_da_pocao() -> list[tuple[str, str]]:
    """Inventário: o quinto botão, da poção automática, e o quadro para escolher a porcentagem. O clique usa o de abrir o inventário
    expandido, com um número (launcher/codigo/pocao.c), e o visual fica no pocao.rcss. O quadro fica no lugar da barra de Zen: por cima das
    casas, o mesmo clique também pegaria o item de baixo."""
    casas = "".join(f"""<div class="fp-casa fp-{n}{'' if n else ' fp-nao'}" style="left: {2 + 15.4 * ((n - 1) % 10):.1f}px;" """
                    f"""data-event-click="my_inventory_expand_click({10 * n})"><span class="sharp-text sharp-centre sharp-middle">{10 * n or 'Não'}</span></div>"""
                    for n in (1, 2, 3, 4, 5, 6, 7, 8, 9, 0))
    novo = ("""<div class="inv-btn fp-botao fp-com-vip" data-event-click="my_inventory_expand_click(100)" data-hint="Poção automática: clique para escolher"></div>"""
            """<div class="inv-btn fp-botao fp-sem-vip" data-event-click="my_inventory_expand_click(50)" data-hint="Poção automática: só para VIP. O VIP é por Pix, no site mufenrironline.com.br"></div>"""
            """<div class="inv-btn fp-letra"><span id="co-pct" class="sharp-text sharp-right fp-numero fp-com-vip"></span><span class="sharp-text sharp-right fp-numero fp-sem-vip">VIP</span></div>""")
    # Antes do quadro: aberto, ele fica por cima deste botão também.
    organizar = """<div class="zen-ponta"></div><div class="inv-btn fo-botao" data-event-click="my_inventory_expand_click(101)" data-hint="Organizar o inventário"></div>"""
    quadro = ("""<div class="fp-quadro"><span class="sharp-text fp-frase">Bebe com vida ou mana abaixo de (%):</span>"""
              f"""<div class="fp-fechar" data-event-click="my_inventory_expand_click(100)"><span class="sharp-text sharp-centre">×</span></div>{casas}</div>""")
    return [('href="my_inventory.rcss"/>', 'href="my_inventory.rcss"/><link type="text/rcss" href="pocao.rcss"/><link type="text/rcss" href="organizar.rcss"/>'), ('<!-- Set/Socket option header:', organizar + novo + quadro + '<!-- Set/Socket option header:')]


# Rótulos do painel do MU Helper trocados na tela: os do jogo não cabem ou não dizem o que a opção faz. O número é a largura, em unidades.
ROTULOS_DO_HELPER = {
    "tab_other": ("Outras", 50), "basic_skill": ("Básica", 42), "activation_skill1": ("Extra 1", 42), "activation_skill2": ("Extra 2", 42),
    "orig_position": ("Voltar ao lugar após", 82), "seconds": ("s", 6), "condition": ("Condição", 38), "delay": ("Intervalo", 38), "save": ("Salvar", 44),
    "auto_friend": ("Aceitar pedidos de amigos", 137), "auto_guild": ("Aceitar pedidos da guilda", 137),
    "title_recovery": ("Recuperação", 80), "raven_auto": ("Automático", 57), "pane_subcon": ("Monstros por perto", 78), **{f"subcon_{n}": (f"Mais de {i}", 60) for i, n in enumerate(("two", "three", "four", "five"), 2)},
}
# Os que ficam como estão no jogo.json: chave, tamanho da letra e largura.
MEDIDAS_DO_HELPER = {"Hunting": (8.8, 50), "Obtaining": (8.8, 50), "Range": (8.8, 38), "Potion": (8.8, 36), "Auto Heal": (8.8, 75), "Drain Life": (8.8, 75), "Setting": (7.5, 26), "Combo": (8.8, 42),
    "Party": (7.9, 24), "Long-Distance Counter Attack": (8.8, 137), "Use Dark Spirits": (8.8, 137), "Attack Together": (8.8, 125), "Cease Attack": (8.8, 57),
    "Repair Item": (8.8, 76), "Pick All Near Items": (8.8, 138), "Pick Selected Items": (8.8, 138), "Jewel/Gem": (8.8, 40), "Zen": (8.8, 40), "Set Item": (8.8, 72), "Excellent Item": (8.8, 72),
    "Add Extra Item": (8.8, 94), "Add": (7.5, 36), "Delete": (7.5, 36), "Initialization": (8.8, 40), "Pre-con": (8.8, 78), "Auto Potion": (8.8, 78), "Heal Support": (8.8, 78), "Buff Support": (8.8, 78),
    "Monster Within Hunting range": (8.8, 140), "Preference of Party Heal": (8.8, 140), "Buff Duration for All Party Members": (8.8, 140), "Time Space of Casting Buff": (8.8, 90),
    "HP Status of Party Members": (8.8, 124)}


def painel_do_helper(tela: str, qual: str) -> str:
    """Painel do MU Helper: a letra passa a acompanhar o painel (helper.rcss), com rótulos que cabem e o tempo que resta hoje no alto."""
    for texto, largura in ROTULOS_DO_HELPER.values():
        assert ajuda.largura(texto, 8.8) <= largura, (texto, ajuda.largura(texto, 8.8))
    for chave, (letra, largura) in MEDIDAS_DO_HELPER.items():
        texto = textos("jogo").get(chave)
        assert texto is None or ajuda.largura(texto, letra) <= largura, (chave, texto, ajuda.largura(texto, letra))
    tela, n = re.subn(r"""\s+data-style-font-size="text_px \+ 'px'\"""", "", tela)
    assert n > 20, "a tela do MU Helper mudou"
    trocas = [(f'href="mu_helper_{qual}.rcss"/>', f'href="mu_helper_{qual}.rcss"/><link type="text/rcss" href="helper.rcss"/><link type="text/rcss" href="helper_{qual}.rcss"/>')]
    if qual == "config":
        trocas += [('<div id="tab_0"', '<div class="fh-tempo"><span class="sharp-text sharp-centre">Resta hoje: <span id="m-hora"></span></span></div><div id="tab_0"')]
    for a, b in trocas:
        assert tela.count(a) == 1, a
        tela = tela.replace(a, b)
    for nome, (texto, _) in ROTULOS_DO_HELPER.items():
        tela = tela.replace(f"{{{{labels.{nome}}}}}", texto)
    return tela


# Presets de gráficos, do mais leve ao mais bonito: 1 Baixo, 2 Médio (o padrão do jogo), 3 Alto e 4 Máximo.
# Chaves de liga e desliga: variável da tela, clique que a inverte, condição para o clique valer e o valor em cada preset
# (None = não importa, porque o visual clássico ignora ou porque outra chave já decide).
CHAVES = (
    ("render_all_effects", "option_toggle_render_all_effects()", "", (True, True, True, True)),
    ("disable_effects", "option_toggle_disable_effects()", "", (False, False, False, False)),
    ("disable_particles", "option_toggle_disable_particles()", "", (True, False, False, False)),
    ("disable_skill_effect_models", "option_toggle_disable_skill_effect_models()", "!skill_effect_models_locked", (False, False, False, False)),
    ("disable_boids", "option_toggle_disable_boids()", "!boids_locked", (True, False, False, False)),
    ("disable_body_shadows", "option_toggle_disable_body_shadows()", "!body_shadows_locked", (True, False, False, False)),
    ("disable_wing_shadow", "option_toggle_disable_wing_shadow()", "!wing_shadow_locked", (None, False, False, False)),
    ("enhanced_graphics", "option_toggle_enhanced_graphics()", "", (False, False, True, True)),
    ("edge_smoothing", "option_toggle_edge_smoothing()", "", (None, None, False, False)),
    ("look_lighting", "option_toggle_enhanced_feature(0)", "!look_features_locked", (None, None, True, True)),
    ("look_dynamic_lights", "option_toggle_enhanced_feature(1)", "!look_dynamic_lights_locked", (None, None, True, True)),
    ("look_light_mood", "option_toggle_enhanced_feature(2)", "!look_features_locked", (None, None, True, True)),
    ("look_post_processing", "option_toggle_enhanced_feature(3)", "!look_features_locked", (None, None, True, True)),
    # O sol desenha a cena de novo no mapa de sombras: é o que mais pesa.
    ("look_sunlight", "option_toggle_enhanced_feature(4)", "!look_sunlight_locked", (None, None, False, True)),
)
# Listas: variável da tela, número da lista no jogo e a posição escolhida em cada preset.
LISTAS = (
    ("antialiasing_index", 6, (None, None, 1, 3)),  # desligado, 2x, 4x, 8x
    ("render_scale_index", 9, (None, None, 5, 5)),  # 50, 59, 67, 77, 85 e 100%
    ("anisotropy_index", 7, (0, 3, 3, 4)),  # desligado, 2x, 4x, 8x, 16x
)


def opcoes(tela: str) -> str:
    """Janela de opções: presets em Gráficos e só idioma, nomes dos itens e FPS em Interface.

    A tela não tem variáveis nossas, então o preset em andamento fica em root_x, que esta janela não usa. Os cliques do jogo só
    invertem cada chave; por isso cada uma ganha um elemento invisível que, enquanto o valor não é o do preset, recebe a classe
    "vai". Ela roda uma animação curtíssima, e o fim da animação dá o clique uma vez. Quando tudo confere, root_x volta a 0.
    """
    e = lambda x: x.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")  # noqa: E731
    textos_, idiomas = textos("graficos"), ("en", "de", "es", "id", "ja", "pl", "pt", "ru", "tl", "uk", "zh-CN", "zh-TW")
    assert tuple(textos_) == idiomas and all(len(t) == 6 and "'" not in "".join(t) for t in textos_.values())

    def texto(n: int) -> str:
        return "(" + "".join(f"language_index == {i} ? '{textos_[c][n]}' : " for i, c in enumerate(idiomas) if i) + f"'{textos_['en'][n]}')"

    def igual(preset: int) -> str:
        partes = [v if q[preset] else f"!{v}" for v, _, _, q in CHAVES if q[preset] is not None]
        return "(" + " && ".join(partes + [f"({v} == {q[preset]})" for v, _, q in LISTAS if q[preset] is not None]) + ")"

    atual = "(" + "".join(f"{igual(i)} ? {i + 1} : " for i in range(4)) + "0)"
    mostrado = f"(root_x >= 1 ? root_x : {atual})"
    nome = "".join(f"{mostrado} == {i + 1} ? {texto(i + 2)} : " for i in range(4)) + texto(1)
    lista = ""
    for i in range(4):
        cliques = "; ".join(f"option_dropdown_option_click({n}, {q[i]})" for _, n, q in LISTAS if q[i] is not None)
        lista += (f"""<div class="option-dropdown-option" data-class-selected="{e(f'{mostrado} == {i + 1}')}" """
                  f"""data-event-click="root_x = {i + 1}; {cliques}">{{{{{texto(i + 2)}}}}}</div>""")
    # A lista usa o número 4, o da antiga lista de fontes, que saiu da janela.
    linha = (f"""<div class="option-row option-select-row"><span class="option-row-label">{{{{{texto(0)}}}}}</span><div class="option-dropdown">"""
             f"""<div class="option-dropdown-value" data-event-click="option_toggle_dropdown(4)">{{{{{e(nome)}}}}}</div>"""
             f"""<div class="option-dropdown-list" data-class-hidden="open_dropdown != 4">{lista}</div></div></div>""")
    acoes = ""
    for variavel, clique, livre, quer in CHAVES:
        errado = " || ".join(f"(root_x == {i + 1} && {'!' if q else ''}{variavel})" for i, q in enumerate(quer) if q is not None)
        acoes += f"""<div class="pg-acao" data-class-vai="{e(f'({errado})' + (f' && {livre}' if livre else ''))}" data-event-animationend="{clique}"></div>"""
    acoes += f"""<div class="pg-acao" data-class-vai="{e(f'root_x >= 1 && {atual} == root_x')}" data-event-animationend="root_x = 0"></div>"""
    # Se algo não puder ser mudado, desiste: senão o jogo desfaria a próxima escolha do jogador. Um por preset, para a contagem recomeçar na troca.
    acoes += "".join(f"""<div class="pg-acao" data-class-desiste="root_x == {i}" data-event-animationend="root_x = 0"></div>""" for i in range(1, 5))

    def trocar(antes: str, depois: str) -> None:
        nonlocal tela
        assert tela.count(antes) == 1, antes
        tela = tela.replace(antes, depois)

    trocar('href="option_window.rcss"/>', 'href="option_window.rcss"/><link type="text/rcss" href="presets.rcss"/>')
    trocar("{{section_quality_label}}</div>", "{{section_quality_label}}</div>" + linha + acoes)
    # As linhas que saem viram linhas vazias: a receita compara o arquivo linha a linha.
    for variavel in ("font_row_label", "theme_row_label", "texture_pack_row_label", "s6_player_models_label", "show_debug_info_label"):
        meio = tela.index("{{" + variavel + "}}")
        inicio = tela.rindex("\n\t\t<div ", 0, meio) + 1
        fim = tela.index("\n\t\t</div>\n", meio) + len("\n\t\t</div>")
        assert tela[inicio:fim].count('class="option-row ') == 1, variavel
        tela = tela[:inicio] + "\n" * tela[inicio:fim].count("\n") + tela[fim:]
    return tela


def cifrar(dados: bytes) -> bytes:
    return bytes(b ^ CIFRA[i % 3] for i, b in enumerate(dados))


def por_registro(dados: bytes, tamanho: int) -> list[bytes]:
    return [cifrar(dados[i:i + tamanho]) for i in range(0, len(dados), tamanho)]


def acentos(registro: bytes) -> bytes:
    """O cliente lê UTF-8, mas estes arquivos vieram em Latin-1. Converte no lugar, usando os zeros depois do texto."""
    def troca(m: re.Match) -> bytes:
        texto, zeros = m[1], m[2]
        novo = texto.decode("cp1252").encode()
        if len(novo) >= len(texto) + len(zeros):
            novo = novo[:len(texto) + len(zeros) - 1].decode(errors="ignore").encode()
        return novo.ljust(len(texto) + len(zeros), b"\0")
    return re.sub(rb"([A-Z(][\x20-\x7e]*[a-z][\x20-\x7e]*(?:[\xc0-\xff][\x20-\x7e]*)+)(\0+)", troca, registro)


def soma(dados: bytes, chave: int) -> int:
    """GenerateCheckSum2 do cliente."""
    r = chave << 9
    for i in range(0, len(dados) - 3, 4):
        v, = struct.unpack_from("<I", dados, i)
        r = (r ^ v if (i // 4 + chave) % 2 == 0 else r + v) & 0xFFFFFFFF
        if i % 16 == 0:
            r ^= ((chave + r) & 0xFFFFFFFF) >> ((i // 4) % 8 + 1)
    return r


def textos(nome: str) -> dict:
    return json.loads((AQUI / f"textos/{nome}.json").read_text(encoding="utf-8"))


def campo(texto: str, tamanho: int) -> bytes:
    """Texto UTF-8 em um campo de tamanho fixo, sempre com o zero no fim."""
    dados = texto.encode()
    assert len(dados) < tamanho, f"texto maior que {tamanho - 1} bytes: {texto}"
    return dados.ljust(tamanho, b"\0")


def somado(registros: list[bytes], chave: int, sobra: bytes = b"") -> bytes:
    corpo = b"".join(cifrar(r) for r in registros) + sobra
    return corpo + struct.pack("<I", soma(corpo, chave))


def conferir(dados: bytes, chave: int) -> bytes:
    assert soma(dados[:-4], chave) == struct.unpack("<I", dados[-4:])[0]
    return dados[:-4]


def habilidades(dados: bytes, nomes: dict[int, str]) -> bytes:
    """Nomes de habilidade em português: o número é a posição do registro. Registro de 88 bytes, nome nos 32 primeiros."""
    registros = [campo(nomes.get(i, ""), 32) + r[32:] for i, r in enumerate(por_registro(conferir(dados, 0x5A18), 88))]
    # No original, o nome em inglês da 380 (Expansão de Magia de mestre) não coube nos 32 bytes e o "er" do fim caiu em cima do nível
    # exigido. O jogo pedia 138 mil de energia e nunca lançava o buff. O nível certo é o das outras duas versões, 233 e 383.
    assert registros[380][32:34] == b"er" and registros[233][32:34] == registros[383][32:34] == struct.pack("<H", 220)
    registros[380] = registros[380][:32] + registros[233][32:34] + registros[380][34:]
    return somado(registros, 0x5A18)


# Registro da árvore master: posição, classe, grupo, pontos, nível máximo, seta, dois requisitos, habilidade e valor inicial.
ARVORE = "<HHBBBBiiif"


def ler_arvore(dados: bytes) -> dict[int, tuple]:
    return {r[8]: r for r in (struct.unpack(ARVORE, x) for x in por_registro(conferir(dados, 0x2BC1), 24)) if r[8]}


def arvore_master(dados: bytes, d: "descricoes.Descricoes") -> bytes:
    """Antes de aprender, a dica mostra o valor inicial deste arquivo. Vários não batiam com o nível 1 do servidor."""
    saida = []
    for r in por_registro(conferir(dados, 0x2BC1), 24):
        *resto, habilidade, valor = struct.unpack(ARVORE, r)
        if habilidade and valor != -1:  # -1: a dica não tem número
            valor = descricoes.calcular(d.servidor[habilidade]["exibido"], 1)
        saida.append(struct.pack(ARVORE, *resto, habilidade, valor))
    return somado(saida, 0x2BC1)


def dicas_master(dados: bytes) -> bytes:
    """Dicas da árvore master. Registro de 616 bytes: número, classe, sete textos e 2 bytes de sobra."""
    dicas, saida = textos("master"), []
    for r in por_registro(conferir(dados, 0x2BC1), 616):
        novos = dicas.get(str(struct.unpack_from("<i", r)[0]))
        if novos:
            campos = b"".join(campo(t, n) for t, n in zip(novos + [""] * (7 - len(novos)), (64, 256, 32, 64, 64, 64, 64)))
            for i in (6, 70, 326):  # nível, efeito e pontos: o jogo preenche os números, então a quantidade tem que bater
                conta = [len(re.findall(rb"%d|%0\.2", x[i:].split(b"\0")[0])) for x in (r, r[:6] + campos)]
                assert conta[0] == conta[1] or i == 70 and conta[1] == 0, novos
            assert not re.search(rb"%(?!d|0\.2f)", campos.replace(b"%%", b"")), novos
            r = r[:6] + campos + r[614:]
        saida.append(r)
    return somado(saida, 0x2BC1)


def conjuntos(dados: bytes, ingles: bytes) -> bytes:
    """Nome do conjunto antigo, que o jogo põe antes do nome do item. O original traz "de Hyperion, "."""
    nomes = textos("arquivos")["conjuntos"]
    pares = zip(por_registro(conferir(dados, 0xA2F1), 110), por_registro(ingles[:-4], 110), strict=True)
    return somado([campo(nomes[n.decode()], 64) + r[64:] if (n := e[:64].split(b"\0")[0]) else r for r, e in pares], 0xA2F1)


def minimapa(dados: bytes, a_mais: list = ()) -> bytes:
    """Legendas do mapa da região: 100 registros de 116 bytes com o nome nos 100 últimos. Mapas ficam em inglês. a_mais: os NPCs que pusemos."""
    nomes, corpo, saida = textos("arquivos")["minimapa"], conferir(dados, 0x2BC1), []
    for r in por_registro(corpo[:11600], 116):
        nome = r[16:].split(b"\0")[0].decode("cp1252")
        if nome == "Lahap" and any(x[-1] == nome for x in a_mais):
            continue  # um por cidade: o original deu lugar ao que está ao lado do baú
        saida.append(r[:16] + campo(nomes[nome], 100) if r[0] and nome in nomes else r)
    saida += [bytes(116)] * (100 - len(saida))
    for *numeros, nome in a_mais:
        saida[next(i for i, r in enumerate(saida) if not r[0])] = struct.pack("<4i", *numeros) + campo(nome, 100)
    return somado(saida, 0x2BC1, corpo[11600:])


def pontos_do_mapa(pontos: list) -> bytes:
    """NPCs (1) e portais (2) dos mapas que não têm esse arquivo no cliente: tipo, X, Y, rotação e nome."""
    registros = [struct.pack("<4i", *numeros) + campo(nome, 100) for *numeros, nome in pontos]
    assert len(registros) < 100
    return somado(registros + [bytes(116)] * (100 - len(registros)), 0x2BC1, bytes(45))


def imagem_do_mapa(png: Path) -> bytes:
    """Imagem do TAB e do minimapa no formato do jogo (.OZT): 4 bytes e um TGA de 32 bits, de baixo para cima."""
    from PIL import Image
    im = Image.open(png)
    tga = struct.pack("<3B5x4H2B", 0, 0, 2, 0, 0, *im.size, 32, 8)
    return tga[:4] + tga + im.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes("raw", "BGRA")


def painel_de_comandos(tela: bytes) -> bytes:
    """Troca @NOME(x)@ e @VALOR(p)@ por expressões que mostram o nome do comando e do valor em português."""
    def escolher(casos: dict[str, list[str]], senao: str) -> str:
        assert not any(c in t for t in casos for c in "'\"<&")
        return " : ".join(" || ".join(cond) + f" ? '{nome}'" for nome, cond in casos.items()) + f" : {senao}"

    def nome(m: re.Match) -> str:
        x, casos = m[1], {}
        for comando, n in textos("comandos").items():
            # O jogo põe "* " antes dos favoritos e " ..." depois dos que têm campos.
            casos[n] = [f"{x} == '{antes}{comando}{depois}'" for antes in ("", "* ") for depois in ("", " ...")]
        for grupo in re.findall(r'\("([^"]+)", \[|Juntar\(lista, "([^"]+)"', (AQUI.parent / "publico/jogo/trava/Painel.cs").read_text(encoding="utf-8")):
            grupo = grupo[0] or grupo[1]
            casos[grupo] = [f"{x} == '/ --- {grupo} ---'"]
        return escolher(casos, x)

    texto = re.sub(r"@NOME\(([\w.]+)\)@", nome, tela.decode())
    valores = {"Sim": ["p.value == '1' && (p.label == 'Com habilidade' || p.label == 'Com sorte')"], "Não": ["p.value == '0' && (p.label == 'Com habilidade' || p.label == 'Com sorte')"],
               "escolher": ["p.placeholder && p.value != '' && (p.label == 'Com habilidade' || p.label == 'Com sorte' || p.label == 'Atributo' || p.label == 'Atributo *')"],
               **{n: [f"p.value == '{v}' && (p.label == 'Atributo' || p.label == 'Atributo *')"] for v, n in
                  {"str": "Força", "agi": "Agilidade", "vit": "Vitalidade", "ene": "Energia", "cmd": "Comando"}.items()}}
    return texto.replace("@VALOR(p)@", escolher(valores, "p.value")).encode()


def missoes_de_classe(dados: bytes) -> bytes:
    """Registro de 744 bytes com o nome da missão nos 32 a partir do sexto."""
    nomes, regs = textos("arquivos")["missoes_de_classe"], por_registro(dados, 744)
    novos = [r[:6] + campo(n, 32) + r[38:] for r, n in zip(regs, nomes)] + regs[len(nomes):]
    return b"".join(cifrar(acentos(r)) for r in novos)


def soquetes(dados: bytes) -> bytes:
    """Registro de 104 bytes com o nome da opção nos 64 a partir do oitavo."""
    nomes, saida = textos("arquivos")["soquete"], b""
    for r in por_registro(dados, 104):
        novo = nomes.get(r[8:72].split(b"\0")[0].decode("cp1252"))
        saida += cifrar(r[:8] + campo(novo, 64) + r[72:] if novo else acentos(r))
    return saida


def nomes_em_portugues(dados: bytes) -> bytes:
    """Troca o "pt" dos textos que estão em nomes.json, onde a chave é o inglês. Se falta o "pt", entra logo depois do "en"."""
    nomes, texto, en, trocas = textos("nomes"), dados.decode("utf-8-sig"), None, []
    # Pedaços: "en"/"pt" com o valor, outras cadeias (para não confundir chaves dentro delas) e fim de objeto.
    for m in re.finditer(r'"(en|pt)": ("(?:[^"\\]|\\.)*")|"(?:[^"\\]|\\.)*"|\}', texto):
        if m[1] == "en":
            en = (m.end(), nomes.get(json.loads(m[2])))
        elif m[1] == "pt" and en and en[1]:
            trocas.append((m.start(2), m.end(2), json.dumps(en[1], ensure_ascii=False)))
            en = None
        elif m[0] == "}":
            if en and en[1]:
                trocas.append((en[0], en[0], ', "pt": ' + json.dumps(en[1], ensure_ascii=False)))
            en = None
    for inicio, fim, novo in reversed(trocas):
        texto = texto[:inicio] + novo + texto[fim:]
    json.loads(texto)
    return (b"\xef\xbb\xbf" if dados.startswith(b"\xef\xbb\xbf") else b"") + texto.encode()


# Chance de cada combinação para o jogador normal, em %. É a mesma do servidor (chances-1, em publico/backup/vip.sql). O que o VIP tem a mais
# chega do servidor (MaquinaDoCaos.cs), e a janela mostra ao lado. Em APRIMORAR estão as do +10 ao +15, iguais para todo tipo de item. Nelas o
# programa soma 25 quando há sorte, mas a máxima corta em 10 a mais, que é o que a sorte vale.
CHANCES = {5: 60, 6: 80, 7: 80, 13: 50, 14: 50, 24: 80, 25: 60, 26: 40, 27: 20, 38: 50, 39: 30}
APRIMORAR = {3: 60, 4: 55, 22: 50, 23: 45, 49: 40, 50: 35}


def chances_da_maquina(dados: bytes) -> bytes:
    """mix.bmd: 14 contadores e as receitas, cada uma com 656 bytes e cifrada à parte. O número fica no byte 4 e a chance máxima no 324."""
    contadores, inicio, achadas = struct.unpack("<14i", cifrar(dados[:56])), 56, set()
    saida = dados[:56]
    for _ in range(sum(contadores)):
        r = bytearray(cifrar(dados[inicio:inicio + 656]))
        numero, = struct.unpack_from("<i", r, 4)
        if numero in CHANCES:
            struct.pack_into("<i", r, 324, CHANCES[numero])
            achadas.add(numero)
        elif numero in APRIMORAR:
            conta, base = struct.unpack_from("<if", r, 68)  # o primeiro termo da conta: "número", e o número
            maxima, = struct.unpack_from("<i", r, 324)
            assert conta == 0 and maxima == base + 25, "o mix.bmd mudou"
            struct.pack_into("<f", r, 72, APRIMORAR[numero])
            struct.pack_into("<i", r, 324, APRIMORAR[numero] + 10)
            achadas.add(numero)
        saida += cifrar(bytes(r))
        inicio += 656
    assert inicio <= len(dados) and achadas == set(CHANCES) | set(APRIMORAR), "o mix.bmd mudou"
    return saida + dados[inicio:]


# O boneco de treino (publico/backup/arenas.sql) é um "monster" para dar para clicar e bater. O desenho é do docs/design/gerar-boneco.py.
BONECO = json.dumps({"name": {"en": "Training Dummy", "es": "Muñeco de Entrenamiento", "pt": "Boneco de Treino"}, "kind": "monster",
                     "model": "MONSTER_MODEL_CHIEF_SKELETON_WARRIOR_2", "scale": 1, "noTurnOnHit": True, "noBloodPool": True,
                     "numbers": [{"number": 700, "maps": [0]}]}, ensure_ascii=False) + ", "
# Trocas no Models.json: o modelo do boneco, em um lugar da lista que nenhum monstro usa.
MODELOS_NOVOS = [("""      "slot": "MONSTER_MODEL_CHIEF_SKELETON_WARRIOR_2",
      "file": "Data/Monster/Monster91.bmd",
""", """      "slot": "MONSTER_MODEL_CHIEF_SKELETON_WARRIOR_2",
      "file": "Data/Monster/fenrir_boneco.bmd",
""")]


# Trocas no Monsters.json, linha por linha: o Leo também fora de Lorencia, e o Confessor no número 372, antes sem uso, com a aparência do Devin.
NPCS_NOVOS = [
    ('{"number": 371, "maps": [0]}', '{"number": 371, "maps": [0, 2, 3, 51]}'),
    ("""      "name": {"en": "Elite Skull Soldier", "es": "Soldado Calavera de Élite", "pt": "Soldado elite da caveira"},
      "kind": "monster",
      "model": "player",
      "scale": 0.95,
      "subType": 247,
""", """      "name": {"en": "Confessor", "es": "Confessor", "pt": "Confessor"},
      "kind": "npc",
      "model": "MODEL_NPC_DEVIN",


"""),
    ("""      "name": {"en": "GameMaster", "es": "Amo del Juego", "pt": "Mestre do jogo"},
      "kind": "monster",
      "model": "player",
      "scale": 1,
      "subType": 194,
""", """      "name": {"en": "Arena Master", "es": "Maestro de las Arenas", "pt": "Mestre das Arenas"},
      "kind": "npc",
      "model": "MODEL_DUEL_NPC_TITUS",
      "scale": 1.1,

"""),
    # Os sete vendedores de classe (vendedores.py) e o boneco de treino, na mesma linha da estátua: a receita troca linha por linha.
    ("""    {
      "name": {"en": "Cursed Statue"},
""", "    " + vendedores.monstros() + BONECO + """{
      "name": {"en": "Cursed Statue"},
"""),
]


def trocar_linhas(dados: bytes, trocas: list[tuple[str, str]]) -> bytes:
    for antes, depois in trocas:
        fim = "\r\n" if b"\r\n" in dados else "\n"
        antes, depois = (t.replace("\n", fim).encode() for t in (antes, depois))
        assert dados.count(antes) == 1, antes
        dados = dados.replace(antes, depois)
    return dados


def missoes() -> bytes:
    saida = b""
    for numero, texto in json.loads((AQUI / "textos/missoes.json").read_text(encoding="utf-8")).items():
        t = texto.encode() + b"\0"
        assert len(t) < 1024
        saida += cifrar(struct.pack("<ih", int(numero), len(t))) + cifrar(t)
    return saida


def avisos() -> bytes:
    a = json.loads((AQUI / "textos/avisos.json").read_text(encoding="utf-8"))
    d = struct.pack("<if", 60, 2.5)
    for nivel, textos in [*a["por_nivel"], [0, []]]:
        textos = textos + a["gerais"] if textos else []
        assert len(textos) <= 32 and all(len(t.encode()) < 256 for t in textos)
        d += struct.pack("<ii", nivel, len(textos)) + b"".join(t.encode().ljust(256, b"\0") for t in textos).ljust(32 * 256, b"\0")
    return cifrar(d)


def receitas(mumain: Path) -> tuple[list[dict], dict[str, bytes]]:
    lista, prontos = [], {}

    def juntar(origem: str, destino: str, antes: bytes, trocas: list) -> None:
        r, depois = derivar.receita(origem, destino, antes, trocas)
        lista.append(r)
        prontos[destino] = depois

    for nome, mudancas in {**TROCAS, **loja.telas(), "character_info.rml": somar_pontos(), "themes/legacy/storage.rml": janela_do_bau(), "themes/legacy/my_inventory.rml": botao_da_pocao()}.items():
        antes = depois = (ORIGINAIS / TELAS / nome).read_bytes()
        for a, b in mudancas:
            assert depois.count(a.encode()) == 1, (nome, a)
            depois = depois.replace(a.encode(), b.encode())
        destino = f"{TELAS}/themes/fenrir/{nome.rsplit('/', 1)[-1]}"
        juntar(f"{TELAS}/{nome}", destino, antes, derivar.linhas_trocadas(antes, depois))
        assert prontos[destino] == depois

    antes = (ORIGINAIS / TELAS / "option_window.rml").read_bytes()
    juntar(f"{TELAS}/option_window.rml", f"{TELAS}/themes/fenrir/option_window.rml", antes, derivar.linhas_trocadas(antes, opcoes(antes.decode()).encode()))

    for qual in ("config", "detail"):
        nome = f"mu_helper_{qual}.rml"
        antes = (ORIGINAIS / TELAS / nome).read_bytes()
        juntar(f"{TELAS}/{nome}", f"{TELAS}/themes/fenrir/{nome}", antes, derivar.linhas_trocadas(antes, painel_do_helper(antes.decode(), qual).encode()))

    # Descrição das habilidades: textos, nomes, árvore master e a tela da dica.
    arvore = (ORIGINAIS / "Data/Local/MasterSkillTreeData.bmd").read_bytes()
    talentos = ler_arvore(arvore)
    itens = b"".join(nomes_em_portugues(f.read_bytes()) for f in (ORIGINAIS / "Data/Items").rglob("*.json")).decode()
    descritas = descricoes.Descricoes({n: r[4] for n, r in talentos.items()}, {json.loads(x) for x in re.findall(r'"pt": ("(?:[^"\\\\]|\\\\.)*")', itens)})
    descritas.conferir_dicas(textos("master"), {n: [q for q in r[6:8] if q] for n, r in talentos.items()})
    novos = arvore_master(arvore, descritas)
    juntar("Data/Local/MasterSkillTreeData.bmd", "Data/Local/MasterSkillTreeData.bmd", arvore, [(0, len(arvore), novos)])
    tela = "themes/legacy/tooltip.rml"
    antes = depois = (ORIGINAIS / TELAS / tela).read_bytes()
    for a, b in descritas.telas() + consumiveis.telas():
        assert depois.count(a.encode()) == 1, a
        depois = depois.replace(a.encode(), b.encode())
    juntar(f"{TELAS}/{tela}", f"{TELAS}/themes/fenrir/tooltip.rml", antes, derivar.linhas_trocadas(antes, depois))

    # Lista de teleporte: nomes de mapa em inglês, como no resto do jogo.
    lugares = (ORIGINAIS / "Data/Maps/Warps.json").read_bytes()
    novos = re.sub(rb'("en": )("[^"]*")(.*?"pt": )"[^"]*"', rb"\1\2\3\2", lugares)
    juntar("Data/Maps/Warps.json", "Data/Maps/Warps.json", lugares, derivar.linhas_trocadas(lugares, novos))

    sons = (ORIGINAIS / "Data/Audio/SoundFiles.json").read_bytes()
    juntar("Data/Audio/SoundFiles.json", "Data/Audio/SoundFiles.json", sons, derivar.linhas_trocadas(sons, sons_parecidos(sons)))

    combinacoes = (ORIGINAIS / "Data/Local/mix.bmd").read_bytes()
    novas = chances_da_maquina(combinacoes)
    juntar("Data/Local/mix.bmd", "Data/Local/mix.bmd", combinacoes, [(i, 1, novas[i:i + 1]) for i in range(len(novas)) if novas[i] != combinacoes[i]])

    # Arenas de x1 em Lorencia: chão, relevo e objetos.
    for nome, mudar in {"EncTerrain1.map": arenas.piso, "TerrainHeight.OZB": arenas.relevo, "EncTerrain1.obj": arenas.objetos}.items():
        antes = (ORIGINAIS / "Data/World1" / nome).read_bytes()
        juntar(f"Data/World1/{nome}", f"Data/World1/{nome}", antes, mudar(antes))

    # Textos que ficam em arquivo.
    por = lambda n: (ORIGINAIS / f"Data/Local/Por/{n}_por.bmd").read_bytes()  # noqa: E731
    harmonia = acentos(cifrar(por("JewelOfHarmonyOption")))
    for nome, novo in {
        "QuestWords": missoes(), "slide": avisos(),
        "skill": habilidades(por("skill"), descritas.nomes),
        "Quest": missoes_de_classe(por("Quest")), "socketitem": soquetes(por("socketitem")),
        "JewelOfHarmonyOption": cifrar(harmonia),
        "itemsetoption": conjuntos(por("itemsetoption"), (ORIGINAIS / "Data/Local/Eng/itemsetoption_eng.bmd").read_bytes()),
    }.items():
        antes, arquivo = por(nome), f"Data/Local/Por/{nome}_por.bmd"
        if nome in ("QuestWords", "slide"):
            trocas = [(0, len(antes), novo)]
        else:
            assert len(antes) == len(novo)
            trocas = [(m.start(), len(m[0]), novo[m.start():m.end()]) for m in re.finditer(rb"\x01+", bytes(x != y for x, y in zip(antes, novo)))]
        juntar(arquivo, arquivo, antes, trocas)

    # O jogo lê as dicas da árvore master sempre na pasta do inglês.
    dicas = "Data/Local/Eng/MasterSkillTooltip_eng.bmd"
    antes = (ORIGINAIS / dicas).read_bytes()
    juntar(dicas, dicas, antes, [(0, len(antes), dicas_master(antes))])
    for f in sorted((ORIGINAIS / "Data/Local/Por/Minimap").glob("*_por.bmd")):
        nome, antes = f.relative_to(ORIGINAIS).as_posix(), f.read_bytes()
        novo = minimapa(antes, textos("pontos-a-mais").get(re.search(r"World(\d+)", nome)[1], ()))
        if novo != antes:
            juntar(nome, nome, antes, [(0, len(antes), novo)])

    # Itens, monstros e efeitos: o "pt" original é tradução automática.
    for f in sorted(f for padrao in ("Items", "Monsters", "Buffs") for f in (ORIGINAIS / "Data" / padrao).rglob("*.json")):
        nome, antes = f.relative_to(ORIGINAIS).as_posix(), f.read_bytes()
        novo = trocar_linhas(antes, {"Data/Monsters/Monsters.json": NPCS_NOVOS, "Data/Monsters/Models.json": MODELOS_NOVOS}.get(nome, []))
        if grupo := {f"Data/Items/{v}.json": k for k, v in consumiveis.ARQUIVOS.items()}.get(nome):
            novo = consumiveis.descrever(grupo, novo)
        novo = nomes_em_portugues(novo)
        if novo != antes:
            juntar(nome, nome, antes, derivar.linhas_trocadas(antes, novo))

    exe = (CLIENTE / "Main.original.exe").read_bytes()
    juntar("Main.exe", "Main.exe", exe, programa.trocas(exe, mumain / "src/Localization", AQUI / "textos"))
    return lista, prontos


def main() -> None:
    if not all((ORIGINAIS / f).exists() for f in ("Data/Monsters/Monsters.json", "Data/Audio/SoundFiles.json", "Data/Local/mix.bmd", "Data/World1/EncTerrain1.obj")):
        with tarfile.open(DADOS) as t:
            t.extractall(ORIGINAIS, [m for m in t if re.search(r"Data/(Interface/RmlUi|Local/(Por|Eng|MasterSkillTreeData|mix)|Maps/Warps|Audio/SoundFiles|World1/(EncTerrain1\.(map|obj)|TerrainHeight\.OZB)$|(Items|Monsters|Buffs)/.*\.json$)", m.name)], filter="data")
    lista, prontos = receitas(Path(sys.argv[1]))
    arquivos = {str(f.relative_to(AQUI / "pacote")).replace("\\", "/"): f.read_bytes() for f in sorted((AQUI / "pacote").rglob("*")) if f.is_file()}
    for png in sorted((AQUI.parent / "docs/design/mapas").glob("World*.png")):
        arquivos[f"Data/{png.stem}/mini_map.OZT"] = imagem_do_mapa(png)
    for mundo, pontos in textos("pontos-dos-mapas").items():
        arquivos[f"Data/Local/Por/Minimap/Minimap_World{mundo}_por.bmd"] = pontos_do_mapa(pontos)
    painel = "Data/Interface/RmlUi/themes/fenrir/chat_command.rml"
    arquivos[painel] = painel_de_comandos(arquivos[painel])
    arquivos |= loja.arquivos()
    arquivos |= ajuda.arquivos()
    arquivos["fenrir/receitas.json"] = json.dumps(lista, separators=(",", ":")).encode()

    # Datas fixas: o mesmo conteúdo gera sempre o mesmo pacote.
    bruto = io.BytesIO()
    with tarfile.open(fileobj=bruto, mode="w", format=tarfile.USTAR_FORMAT) as t:
        for nome, dados in arquivos.items():
            info = tarfile.TarInfo(nome)
            info.size = len(dados)
            t.addfile(info, io.BytesIO(dados))
    SAIDA.write_bytes(gzip.compress(bruto.getvalue(), 9, mtime=0))
    print(f"{SAIDA.name}: {SAIDA.stat().st_size / 1e6:.1f} MB, {len(arquivos)} arquivos, {len(lista)} receitas")

    if "--testar" in sys.argv:
        pasta = Path(sys.argv[sys.argv.index("--testar") + 1])
        for nome, dados in {**arquivos, **prontos}.items():
            (pasta / nome).parent.mkdir(parents=True, exist_ok=True)
            (pasta / nome).write_bytes(dados)
        print("aplicado em", pasta)


main()
