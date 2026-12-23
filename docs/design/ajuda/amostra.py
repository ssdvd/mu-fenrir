"""Amostra da tela de ajuda (F1) sobre uma captura do jogo. Uso: amostra.py <captura> <pasta Data do cliente>

Medidas em unidades da tela de 640x480. Os números saem de dados.json (extrair.py), e as peças são as do tema fenrir.
"""
import base64
import io
import json
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

aqui = Path(__file__).resolve().parent
raiz = aqui.parents[2]
arte = raiz / "launcher/pacote/Data/TexturePacks/fenrir/Interface"
itens = raiz / "publico/site/app/estatico/itens"
captura, cliente = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
dados = json.loads((aqui / "dados.json").read_text(encoding="utf-8"))
monstros = {int(n): m for n, m in dados["monstros"].items()}
mapas = {int(n): m for n, m in dados["mapas"].items()}
L, A, X, Y = 548, 414, 46, 9  # janela


def url(img, tipo="PNG"):
    m = io.BytesIO()
    img.save(m, tipo, quality=88)
    return f"data:image/{tipo.lower()};base64," + base64.b64encode(m.getvalue()).decode()


def peca(nome, caixa=None):
    b = (arte / nome).read_bytes()
    img = Image.open(io.BytesIO(b[24:] if nome.endswith("J") else b[4:])).convert("RGBA")
    return url(img.crop(caixa) if caixa else img)


def item(n):
    return url(Image.open(itens / f"{n}.webp").convert("RGBA"))


def mapa(numero, marcas):
    """O mapa do TAB, na mesma posição em que o jogo mostra, com o número de cada spot."""
    d = (cliente / f"World{numero + 1}/mini_map.OZT").read_bytes()
    w, h = struct.unpack_from("<HH", d, 16)
    n = d[20] // 8
    img = Image.frombytes("RGBA" if n == 4 else "RGB", (w, h), d[22:22 + w * h * n], "raw", "BGRA" if n == 4 else "BGR").transpose(Image.FLIP_TOP_BOTTOM).convert("RGBA").resize((1024, 1024))
    img = ImageEnhance.Brightness(img).enhance(1.15).rotate(45, Image.BICUBIC, expand=True)
    img, meio, r = img.resize((960, 960), Image.LANCZOS), 480, 960 / (1024 * 2 ** .5) * 4 * 2 ** -.5
    pincel, letra = ImageDraw.Draw(img), ImageFont.truetype("C:/Windows/Fonts/palab.ttf", 40)
    for i, (x, y) in enumerate(marcas, 1):
        col, lin = y - 128, x - 128  # linha = X, coluna = Y; gira 45 graus para a esquerda
        px, py = meio + (col + lin) * r, meio + (lin - col) * r
        pincel.ellipse((px - 27, py - 27, px + 27, py + 27), fill="#160c06", outline="#ffb060", width=5)
        pincel.text((px, py - 2), str(i), font=letra, fill="#ffdc78", anchor="mm")
    return url(img)


def joias(nivel):
    return [n for n, minimo in (("12-15", 12), ("14-13", 25), ("14-14", 30), ("14-16", 72), ("14-22", 72)) if nivel >= minimo]


ICONES = {n: item(n) for n in ("0-0", "14-23", "14-101", "13-14", "14-28", "14-17", "14-19", "14-3", "14-13", "12-15", "14-11", "14-18", "6-0", "14-14", "14-16", "14-22", "13-18", "13-29", "13-38", "13-4", "13-3", "13-0", "14-53")}
MENU = [("Começo", [("Primeiros passos", "0-0"), ("Teclas", "14-23"), ("Comandos", "14-101"), ("Reset e pontos", "13-14")]),
        ("Mundo", [("Mapas", "14-28"), ("Monstros", "14-17"), ("Eventos", "14-19"), ("NPCs e lojas", "14-3")]),
        ("Itens", [("Joias", "14-13"), ("Combinações", "12-15"), ("Drops", "14-11"), ("Mercado", "14-18")]),
        ("Jogadores", [("Grupo e PvP", "6-0")])]


def ico(n, classe="ic"):
    return f'<i class="{classe}" style="background-image:url({ICONES[n]})"></i>'


def milhar(n):
    return f"{n:,}".replace(",", ".")


def colunas(linhas, escolhida):
    return '<div class="sub">' + "".join(f'<div class="s {"on" if n == escolhida else ""}"><b{' style="letter-spacing:-.45px"' if len(n) > 16 else ''}>{n}</b><em>{d}</em></div>' for n, d in linhas) + "</div>"


def pagina_mapas():
    lista, vistos = [], set()
    for _, _, nivel, m in sorted(dados["viagens"], key=lambda v: v[2]):
        if m not in vistos and m != 79:
            vistos.add(m)
            lista.append((mapas[m], nivel))
    n = 4
    spots = sorted((s for s in dados["spots"] if s[0] == n), key=lambda s: monstros[s[1]]["nivel"])
    entradas = {}
    for nome, zen, nivel, m in dados["viagens"]:
        if m == n:
            entradas.setdefault(nivel, []).append((nome[9:] or "1", zen))
    linhas = "".join(f'<tr><td class="n"><span>{i}</span><td class="nome">{monstros[s[1]]["nome"]}<td>{monstros[s[1]]["nivel"]}<td>{milhar(monstros[s[1]]["vida"])}<td>{s[2]}, {s[3]}'
                     for i, s in enumerate(spots, 1))
    andares = "".join(f'<div class="par"><b>Nível {k}</b>andar {", ".join(a for a, _ in v[:-1])}{" e " if len(v) > 1 else ""}{v[-1][0]}</div>' for k, v in sorted(entradas.items()))
    zen = [z for v in entradas.values() for _, z in v]
    return colunas(lista, "Lost Tower") + f"""<div class="pg"><h1>Lost Tower</h1><p class="leve">Torre de sete andares, com monstros do nível 47 ao 66.</p>
<div class="mapa" style="background-image:url({mapa(n, [(s[2], s[3]) for s in spots])})"></div>
<div class="lado"><h2>Para entrar</h2>{andares}<div class="par"><b>Custo</b>{milhar(min(zen))} a {milhar(max(zen))} Zen</div>
<h2>Como chegar</h2><p>Tecla M e escolha o andar.</p>
<h2>Joias que caem</h2><div class="joias">{"".join(ico(j, "jo") for j in joias(47))}</div><p>Caos, Bênção e Alma</p></div>
<div class="tab" style="top:207px"><h2>Spots</h2><table><tr><th><th class="nome">Monstro<th>Nível<th>Vida<th>Posição{linhas}</table></div></div>"""


def pagina_monstros():
    faixas = [(1, 19), (20, 39), (40, 59), (60, 79), (80, 99), (100, 119), (120, 150)]
    comuns = {m for *_, m in dados["viagens"]} | {31}
    por = {f: sorted((m["nivel"], m["nome"], m["vida"], [mapas[x] for x in m["mapas"] if x in comuns]) for m in monstros.values() if f[0] <= m["nivel"] <= f[1] and set(m["mapas"]) & comuns) for f in faixas}
    nome = lambda f: f"Nível {f[0]} a {f[1]}"  # noqa: E731
    certa = (60, 79)
    linhas = "".join(f'<tr><td class="nome">{n}<td>{nv}<td>{milhar(v)}<td class="onde">{", ".join(o)}<td class="js">{"".join(ico(j, "jp") for j in joias(nv))}' for nv, n, v, o in por[certa])
    return colunas([(nome(f), len(por[f])) for f in faixas], nome(certa)) + f"""<div class="pg"><h1>Monstros do nível 60 ao 79</h1><p class="leve">Onde cada um aparece e quais joias pode deixar.</p>
<div class="tab" style="top:34px"><table><tr><th class="nome">Monstro<th>Nível<th>Vida<th class="onde">Onde<th>Joias{linhas}</table></div>
<div class="aviso">{ico("14-53")}<span>A partir do nível 72, todas as cinco joias podem cair.</span></div></div>"""


def pagina_eventos():
    lista = [("Devil Square", "arena"), ("Blood Castle", "arena"), ("Chaos Castle", "arena"), ("Torre de Kanturu", "arena"), ("Invasão Dourada", "invasão"), ("Dragão Vermelho", "invasão"), ("Mago Branco", "invasão"), ("Crywolf", "invasão"), ("Hora Feliz", "bônus")]
    niveis = [("15 a 80", "10 a 60"), ("81 a 130", "61 a 110"), ("131 a 180", "111 a 160"), ("181 a 230", "161 a 210"), ("231 a 280", "211 a 260"), ("281 a 330", "261 a 310"), ("331 a 400", "311 a 400"), ("nível master", "nível master")]
    linhas = "".join(f'<tr><td class="nome">Blood Castle {i}<td>{a}<td>{b}<td>+{i}' for i, (a, b) in enumerate(niveis, 1))
    return colunas([(n, "") for n, _ in lista], "Blood Castle") + f"""<div class="pg"><h1>Blood Castle</h1><p class="leve">Arena em grupo, com até 10 jogadores e 20 minutos de batalha.</p>
<div class="passos"><h2>Como funciona</h2>
<div class="passo"><u>1</u><span>Fale com o Mensageiro do Arcanjo, em Devias, com a <b>Capa da Invisibilidade</b> do seu nível. A entrada fica aberta por 5 minutos.</span></div>
<div class="passo"><u>2</u><span>Derrote os monstros da ponte e quebre o <b>Portão do Castelo</b>.</span></div>
<div class="passo"><u>3</u><span>Derrote os servos de Kundun, derrube a <b>Estátua de Cristal</b> e pegue a arma do Arcanjo.</span></div>
<div class="passo"><u>4</u><span>Devolva a arma ao <b>Arcanjo</b> antes do fim do tempo.</span></div></div>
<div class="premio"><h2>Prêmio</h2><div class="joias">{ico("12-15", "jo")}</div><p>Experiência, Zen e um item</p></div>
<div class="tab" style="top:176px"><h2>Qual é o seu</h2><table><tr><th class="nome">Castelo<th>Seu nível<th>Gladiador, Lorde e Lutador<th>Capa{linhas}</table></div>
<div class="aviso">{ico("14-19")}<span>Os horários de hoje estão na <b>tecla H</b>.</span></div></div>"""


def pagina_comandos():
    grupos = [("Personagem", [("/add str 100", "Coloca 100 pontos em Força. Os outros são agi, vit, ene e cmd."), ("/reset", "Faz o reset. Também dá para fazer com o Leo, em Lorencia."), ("/resetinfo", "Mostra o custo e os pontos do próximo reset."), ("/resetstats", "Devolve os pontos para distribuir de novo. Custa 1 milhão de Zen."), ("/pkclear", "Limpa o PK. Custa 10 milhões de Zen por morte."), ("/offlevel", "Segue caçando com o jogo fechado. Ligue antes o MU Helper.")]),
              ("Viagem", [("/move Lorencia", "Leva você ao mapa, com o mesmo nível e custo da tecla M.")]),
              ("Conversa", [("/post Olá!", "Fala com todos os jogadores do servidor."), ("/world Olá!", "Fala com quem está no Odin e no Thor."), ("/language pt", "Muda o idioma das mensagens até você sair.")]),
              ("Guilda", [("/war Nome", "Declara guerra a outra guilda."), ("/battlesoccer Nome", "Chama outra guilda para uma partida de futebol.")])]
    corpo = "".join(f'<h2>{t}</h2>' + "".join(f'<div class="cmd"><code>{c}</code><span>{d}</span></div>' for c, d in g) for t, g in grupos)
    return f"""<div class="pg larga"><h1>Comandos</h1><p class="leve">Escreva no chat (Enter) ou escolha na lista da tecla J.</p><div class="tab" style="top:36px">{corpo}</div></div>"""


pecas = {"cte": peca("newui_item_back01.OZT", (0, 0, 126, 128)), "ct": peca("newui_item_back01.OZT", (150, 0, 200, 128)), "ctd": peca("newui_item_back01.OZT", (254, 0, 380, 128)),
         "e": peca("newui_item_back02-L.OZT"), "d": peca("newui_item_back02-R.OZT"), "cbe": peca("newui_item_back03.OZT", (0, 0, 100, 90)), "cb": peca("newui_item_back03.OZT", (150, 0, 200, 90)),
         "cbd": peca("newui_item_back03.OZT", (280, 0, 380, 90)), "fundo": peca("newui_msgbox_back.OZJ")}
largura, altura = Image.open(captura).size
CSS = f"""*{{margin:0;padding:0;box-sizing:border-box}} body{{width:{largura}px;height:{altura}px;overflow:hidden;background:url({url(Image.open(captura).convert("RGB"), "JPEG")})}}
#z{{zoom:{largura / 640};position:absolute;left:0;top:0}} #j{{position:absolute;left:{X}px;top:{Y}px;width:{L}px;height:{A}px;font:9.4px/12px 'Palatino Linotype';color:#e4dccb;background:url({pecas["fundo"]}) 0 0/190px 432px}}
.m{{position:absolute;background-size:100% 100%}} .esc{{position:absolute;inset:28px 8px 10px 8px;background:#00000070}}
.t{{position:absolute;left:0;right:0;top:9px;text-align:center;font-weight:bold;font-size:12px;color:#ffdc78;text-shadow:0 1px 1px #000}}
.menu{{position:absolute;left:14px;top:35px;width:116px;bottom:22px}} .g{{position:relative;height:16px;text-align:center;color:#f0a850;font-weight:bold;font-size:9.4px;line-height:16px}}
.g i{{position:absolute;top:8px;width:26px;height:.7px}} .fe{{left:0;background:linear-gradient(90deg,#c8823000,#c88230)}} .fd{{right:0;background:linear-gradient(90deg,#c88230,#c8823000)}}
.op{{position:relative;height:20.5px;line-height:20px;padding-left:27px;border-left:1.6px solid transparent;font-size:10.4px;white-space:nowrap}} .ic{{position:absolute;left:6px;top:2.5px;width:15px;height:15px;background:center/contain no-repeat}}
.on{{border-left-color:#f07a28!important;background:linear-gradient(90deg,#f07a2868,#f07a2800);color:#fff}}
.div{{position:absolute;left:136px;top:36px;bottom:24px;width:.7px;background:linear-gradient(#c8823000,#c88230 12%,#c88230 88%,#c8823000)}}
.sub{{position:absolute;left:141px;top:37px;width:106px;bottom:22px;overflow:hidden}} .s{{position:relative;height:17px;line-height:16px;padding-left:8px;border-left:1.6px solid transparent;border-bottom:.5px solid #c8823022}}
.s b{{font-weight:normal;font-size:9.4px;letter-spacing:-.1px}} .s em{{position:absolute;right:5px;font-style:normal;font-size:8.6px;color:#a8987c}} .s.on em{{color:#ffb060}}
.pg{{position:absolute;left:254px;right:20px;top:36px;bottom:20px;overflow:hidden}} .pg.larga{{left:150px}} h1{{font-size:15px;line-height:17px;color:#ffdc78;text-shadow:0 1px 1px #000}} .leve{{color:#a8987c}}
h2{{font-size:10px;line-height:13px;color:#f0a850;border-bottom:.6px solid #c8823055;margin-bottom:2px}}
.mapa{{position:absolute;left:0;top:35px;width:166px;height:166px;background:#080605 center/cover;border:.8px solid #8a6a3a}} .lado{{position:absolute;left:176px;right:0;top:35px}} .lado h2{{margin-top:5px}} .lado h2:first-child{{margin-top:0}}
.par{{font-size:9px}} .par b{{font-weight:normal;color:#ffdc78;margin-right:4px}} .joias{{display:flex;gap:4px;margin:3px 0 1px}} .jo{{width:19px;height:19px;background:center/contain no-repeat}}
.tab{{position:absolute;left:0;right:0}} table{{width:100%;border-collapse:collapse;font-size:9.4px;line-height:14.6px}} th{{font-weight:normal;font-size:8.6px;color:#a8987c;text-align:center;line-height:12px}} td{{text-align:center;border-top:.5px solid #c8823022}}
th.nome,td.nome,th.onde,td.onde{{text-align:left;white-space:nowrap}} td.nome{{color:#fff}} td.n{{width:17px}} td.n span{{display:inline-block;width:11px;height:11px;line-height:10.6px;border-radius:50%;border:.8px solid #ffb060;color:#ffdc78;font-size:7.8px;font-weight:bold;background:#160c06}}
td.onde{{color:#c9a56a;font-size:9px}} th.onde,td.onde{{padding-left:7px}} .js{{white-space:nowrap}} .jp{{display:inline-block;width:9.5px;height:9.5px;margin:0 .3px;background:center/contain no-repeat;vertical-align:-1.5px}}
.aviso{{position:absolute;left:0;right:0;bottom:0;height:20px;line-height:20px;padding-left:27px;border-left:1.6px solid #f07a28;background:linear-gradient(90deg,#3a1d0c,#1a100a00)}} .aviso b,.passo b{{color:#ffdc78;font-weight:normal}}
.passos{{position:absolute;left:0;top:34px;width:204px}} .passo{{position:relative;padding-left:17px;margin-top:3px;font-size:9.2px;line-height:11.4px}} .passo u{{position:absolute;left:0;top:0;width:12px;height:12px;line-height:11.4px;text-align:center;text-decoration:none;border:.8px solid #c88230;border-radius:50%;color:#ffdc78;font-size:8.4px;font-weight:bold}}
.premio{{position:absolute;left:212px;right:0;top:34px}} .larga h2{{margin-top:6px}} .larga h2:first-child{{margin-top:0}} .cmd{{display:flex;border-top:.5px solid #c8823018;line-height:16px}} code{{flex:0 0 92px;font:bold 9.4px/16px 'Palatino Linotype';color:#ffdc78}}
.pe{{position:absolute;left:0;right:0;bottom:7px;text-align:center;font-size:8.4px;color:#9a907e}}"""


def moldura():
    caixas = {"cte": f"left:0;top:0;width:63px;height:64px", "ct": f"left:63px;top:0;width:{L - 126}px;height:64px", "ctd": "right:0;top:0;width:63px;height:64px", "e": f"left:0;top:64px;width:21px;height:{A - 109}px", "d": f"right:0;top:64px;width:21px;height:{A - 109}px",
              "cbe": "left:0;bottom:0;width:50px;height:45px", "cb": f"left:50px;bottom:0;width:{L - 100}px;height:45px", "cbd": "right:0;bottom:0;width:50px;height:45px"}
    return "".join(f'<div class="m" style="{c};background-image:url({pecas[n]})"></div>' for n, c in caixas.items())


def gerar(tela):
    nome, conteudo = tela
    menu = "".join(f'<div class="g"><i class="fe"></i>{t}<i class="fd"></i></div>' + "".join(f'<div class="op {"on" if o == nome else ""}">{ico(i)}{o}</div>' for o, i in ops) for t, ops in MENU)
    html = f'<!doctype html><meta charset=utf-8><style>{CSS}</style><div id=z><div id=j><div class=esc></div>{moldura()}<div class=t>Ajuda</div><div class=menu>{menu}</div><div class=div></div>{conteudo()}<div class=pe>F1 abre e fecha</div></div></div>'
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as pasta:
        pagina, foto = Path(pasta) / "a.html", Path(pasta) / "a.png"
        pagina.write_text(html, encoding="utf-8")
        subprocess.run(["C:/Program Files/Google/Chrome/Application/chrome.exe", "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={pasta}/perfil", f"--screenshot={foto}", f"--window-size={largura},{altura}", pagina.as_uri()], check=True, timeout=50, capture_output=True)
        Image.open(foto).convert("RGB").save(aqui / f"amostra-{nome.lower()}.jpg", quality=92)


# Duas por vez, para não pesar no PC.
with ThreadPoolExecutor(2) as fila:
    list(fila.map(gerar, [("Mapas", pagina_mapas), ("Monstros", pagina_monstros), ("Eventos", pagina_eventos), ("Comandos", pagina_comandos)]))
