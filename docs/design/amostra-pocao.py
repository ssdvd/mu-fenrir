"""Amostra do botão da poção automática, no inventário, e do tempo do MU Helper, na barra dele. Uso: amostra-pocao.py <captura> <pasta de saída>

Monta a tela com a arte e as medidas do cliente (640 x 480 unidades). A captura é a docs/design/eventos/amostra-na-tela.jpg.
"""
import base64
import io
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageFilter

raiz = Path(__file__).resolve().parents[2]
arte = raiz / "launcher/pacote/Data/TexturePacks/fenrir/Interface"
itens = raiz / "publico/site/app/estatico/itens"


def imagem(nome):
    b = (arte / nome).read_bytes()
    return Image.open(io.BytesIO(b[24:] if nome.endswith("J") else b[4:])).convert("RGBA")


def uri(im):
    m = io.BytesIO()
    im.save(m, "PNG")
    return "data:image/png;base64," + base64.b64encode(m.getvalue()).decode()


def item(nome, cabe=None):
    im = Image.open(itens / f"{nome}.webp").convert("RGBA")
    im = im.crop(im.getbbox())
    if cabe:
        im.thumbnail(cabe)
    return im


def botao():
    """A moldura do botão do cadeado, com o miolo refeito e a poção por cima, como o botão do saldo."""
    b = imagem("newui_Bt_lock02.OZT").crop((0, 0, 72, 58))
    px, miolo, m = b.load(), Image.new("RGBA", (72, 58)), Image.new("L", (72, 58))
    for y in range(58):
        for x in range(72):
            miolo.putpixel((x, y), tuple(int(v * .42) for v in px[14 if x < 36 else 57, y][:3]) + (255,))
    m.paste(255, (15, 9, 57, 46))
    b.paste(miolo, (0, 0), m.filter(ImageFilter.GaussianBlur(1.5)))
    j = item("14-3", (32, 36))
    b.alpha_composite(j, ((72 - j.width) // 2, (55 - j.height) // 2))
    return b


def p(x, y, w, h, img=None, cls="", dentro="", est=""):
    fundo = f"background:url({uri(img)}) 0 0/100% 100%;" if img else ""
    return f'<div class="m {cls}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;{fundo}{est}">{dentro}</div>'


def parte(nome, x, y, w, h, corte=None):
    return p(x, y, w, h, imagem(nome).crop(tuple(v * 2 for v in corte or (0, 0, w, h))))


BOTAO = botao()
APAGADO = Image.composite(Image.merge("RGBA", [BOTAO.convert("L").point(lambda v: int(v * .55))] * 3 + [BOTAO.getchannel("A")]), BOTAO, Image.new("L", BOTAO.size, 235))
XS = (10, 43.5, 77, 110.5, 144)


def inventario(estado="ligada", aberto=False):
    s = parte("newui_msgbox_back.OZJ", 0, 0, 190, 429) + parte("newui_item_back04.OZT", 0, 0, 190, 64) + parte("newui_item_back02-L.OZT", 0, 64, 21, 320)
    s += parte("newui_item_back02-R.OZT", 169, 64, 21, 320) + parte("newui_item_back03.OZT", 0, 384, 190, 45)
    s += '<div class="titulo">Inventário</div><div class="opcoes">[Opções de Set] [Opções de Encaixe]</div>'
    for nome, x, y, w, h in (("fairy", 15, 44, 46, 46), ("cap", 75, 44, 46, 46), ("wing", 120, 44, 61, 46), ("weapon(R)", 135, 87, 46, 66), ("upper", 75, 87, 46, 66),
                             ("weapon(L)", 15, 87, 46, 66), ("gloves", 15, 150, 46, 46), ("lower", 75, 150, 46, 46), ("boots", 135, 150, 46, 46), ("ring", 114, 150, 28, 28),
                             ("necklace", 54, 87, 28, 28), ("ring", 54, 150, 28, 28)):
        s += parte(f"newui_item_{nome}.OZT", x, y, w, h)
    casa = uri(imagem("newui_item_box.OZT"))
    s += f'<div class="m" style="left:15px;top:200px;width:161px;height:161px;background:url({casa}) 0 0/20px 20px"></div>'
    for i, (n, qtd) in enumerate((("14-3", 255), ("14-3", 255), ("14-6", 255), ("14-6", 180), ("14-13", 5), ("14-14", 8))):
        im = item(n)
        w = min(18, 18 * im.width / im.height)
        s += p(16 + 20 * i + (18 - w) / 2, 201, w, w * im.height / im.width, im) + p(16 + 20 * i, 212, 18, 8, cls="qtd", dentro=str(qtd))
    s += parte("newui_item_money.OZT", 11, 364, 170, 26) + '<div class="zen">12.480.300</div>'
    for x, nome in zip(XS, ("newui_exit_00.OZT", "newui_repair_00.OZT", "newui_Bt_openshop.OZT", "newui_expansion_btn.OZT")):
        s += parte(nome, x, 391, 36, 29)
    numero = {"ligada": "50%", "desligada": "0%", "normal": "VIP"}[estado]
    s += p(XS[4], 391, 36, 29, BOTAO if estado == "ligada" else APAGADO, "aceso" if estado == "ligada" else "") + p(XS[4], 408, 33, 9, cls="pct", dentro=numero)
    if aberto:
        casas = "".join(f'<i class="{"sim" if n == 50 else ""}">{n}%</i>' for n in range(10, 100, 10))
        s += ('<div class="quadro"><b>Poção automática</b><u>×</u><p>Bebe sozinho quando a vida ou<br>a mana fica abaixo de:</p>'
              f'<div class="casas">{casas}<i class="nao">Desligar</i></div></div>')
    return s


def barra(tempo, cor=""):
    return f'<div class="hora {cor}">MU Helper: <b>{tempo}</b></div>'


CSS = """*{margin:0;box-sizing:border-box}body{overflow:hidden;background:#15130f}#z{position:absolute;left:0;top:0;font:9px 'Palatino Linotype';color:#e4dccb}
.m{position:absolute}.jan{position:absolute;width:190px;height:429px}
.titulo{position:absolute;left:0;right:0;top:11px;text-align:center;font-weight:bold;font-size:9.5px;color:#fff;text-shadow:0 1px 1px #000}
.opcoes{position:absolute;left:0;right:0;top:25px;text-align:center;font-weight:bold;font-size:7.5px;color:#777}
.zen{position:absolute;left:50px;top:370px;font-weight:bold;font-size:9.5px;color:#9be86a}
.qtd{text-align:right;font-size:7px;line-height:8px;color:#ffe9b0;text-shadow:0 0 1px #000,0 0 1px #000,0 1px 1px #000}
.pct{text-align:right;font-weight:bold;font-size:7.6px;line-height:9px;color:#ffdc78;text-shadow:0 0 1px #000,0 0 1.5px #000,0 1px 1px #000,0 0 2px #000}
.aceso{filter:brightness(1.12)}
.quadro{position:absolute;left:27px;top:308px;width:153px;height:80px;background:linear-gradient(#1c1712f7,#0d0b09f7);border:.8px solid #a07c48;box-shadow:0 0 0 .8px #000,0 2px 6px #000}
.quadro b{position:absolute;left:0;right:0;top:4px;text-align:center;font-size:9.5px;color:#ffdc78}.quadro u{position:absolute;right:5px;top:1px;text-decoration:none;font-size:11px;color:#c0a878}
.quadro p{position:absolute;left:0;right:0;top:17px;text-align:center;font-size:7.8px;line-height:9px;color:#c9bfa9}
.casas{position:absolute;left:6px;top:40px;width:141px;display:flex;flex-wrap:wrap;gap:3px}
.casas i{width:25.6px;height:15px;font-style:normal;text-align:center;font-size:8px;line-height:14px;color:#d8cdb4;background:#2a231b;border:.7px solid #5d4a30}
.casas .sim{color:#1a1206;font-weight:bold;background:linear-gradient(#ffd98a,#d98a2c);border-color:#ffe2a0}.casas .nao{color:#e09a80;font-size:6.6px}
.hora{position:absolute;left:90px;top:15.5px;width:103px;white-space:nowrap;text-align:right;font-size:7.8px;color:#d8cdb4;text-shadow:0 0 1px #000,0 0 2px #000,0 1px 1px #000}.hora b{color:#ffdc78}
.pouco b{color:#ff9a4a}.acabou b{color:#ff6a5a}
.leg{position:absolute;text-align:center;font:10px 'Palatino Linotype';color:#e4dccb}.leg b{color:#ffdc78}
.dica{position:absolute;background:#000000d8;color:#e4dccb;font-size:8px;line-height:10px;padding:3px 5px;text-align:center;white-space:nowrap}"""


def fotografar(html, larg, alt, para):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as pasta:
        pagina, foto = Path(pasta) / "a.html", Path(pasta) / "a.png"
        pagina.write_text(f"<meta charset=utf-8><style>{CSS}</style>{html}", encoding="utf-8")
        subprocess.run(["C:/Program Files/Google/Chrome/Application/chrome.exe", "--headless=new", "--hide-scrollbars", "--allow-file-access-from-files", f"--user-data-dir={pasta}/perfil",
                        f"--screenshot={foto}", f"--window-size={larg},{alt}", pagina.as_uri()], check=True, timeout=60, capture_output=True)
        Image.open(foto).convert("RGB").save(para, quality=93)


fundo, saida = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
saida.mkdir(parents=True, exist_ok=True)
L, A = Image.open(fundo).size
e = L / 640
fotografar(f'<body style="background:url({fundo.as_uri()})"><div id="z" style="zoom:{e}">{barra("5 h 20 min")}<div class="jan" style="left:450px;top:0">{inventario("ligada", True)}</div></div>', L, A, saida / "pocao-na-tela.jpg")

# De perto: o botão nos três estados e o tempo do helper nos três momentos.
Z, pe = 3, ""
for i, (estado, nome, dica) in enumerate((("ligada", "VIP, ligada em 50%", "Poção automática: bebe abaixo de 50%"), ("desligada", "VIP, desligada", "Poção automática: desligada"),
                                         ("normal", "Conta normal", "Poção automática: só para VIP<br>O VIP está na loja do jogo (X)"))):
    x = 8 + i * 200
    pe += f'<div class="m" style="left:{x}px;top:24px;width:190px;height:72px;overflow:hidden"><div class="jan" style="top:-357px">{inventario(estado)}</div></div>'
    pe += f'<div class="leg" style="left:{x}px;top:6px;width:190px"><b>{nome}</b></div><div class="dica" style="left:{x + 95}px;top:100px;transform:translateX(-50%)">{dica}</div>'
topo = Image.open(fundo).convert("RGB").crop((0, 0, round(200 * e), round(26 * e)))
for i, (tempo, cor, nome) in enumerate((("5 h 20 min", "", "Durante o dia"), ("12 min", "pouco", "Últimos 15 minutos"), ("acabou por hoje", "acabou", "Horas do dia usadas"))):
    x = 8 + i * 200
    pe += f'<div class="leg" style="left:{x}px;top:132px;width:190px"><b>{nome}</b></div><div class="m" style="left:{x}px;top:149px;width:196px;height:26px;background:url({uri(topo)}) 0 0/200px 26px;overflow:hidden">{barra(tempo, cor)}</div>'
fotografar(f'<body><div id="z" style="zoom:{Z}">{pe}</div>', 608 * Z, 184 * Z, saida / "pocao-de-perto.jpg")
