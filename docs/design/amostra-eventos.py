"""Amostra da janela de horários (tecla H) sobre uma captura do jogo. Uso: amostra-eventos.py <captura> [HH:MM de Brasília]

Usa a moldura e as medidas da janela de comandos (190x432 unidades, tela de 640x480). Horários do servidor em UTC, mostrados em Brasília.
"""
import base64
import io
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

raiz = Path(__file__).resolve().parents[2]
arte = raiz / "launcher/pacote/Data/TexturePacks/fenrir/Interface"
saida = raiz / "docs/design/eventos"
hora, minuto = map(int, (sys.argv[2] if len(sys.argv) > 2 else "16:40").split(":"))
AGORA = hora * 60 + minuto


def a_cada(horas, passo, resto=0):
    return sorted((h * 60 + resto - 180) % 1440 for h in range(horas, 24, passo))


GRUPOS = [
    ("Arenas", [("Devil Square", a_cada(0, 4)), ("Blood Castle", a_cada(1, 4)), ("Chaos Castle", a_cada(2, 4)), ("Torre de Kanturu", a_cada(3, 8))]),
    ("Invasões", [("Invasão Dourada", a_cada(0, 4, 30)), ("Dragão Vermelho", a_cada(1, 4, 30)), ("Mago Branco", a_cada(2, 4, 30)), ("Crywolf", [17 * 60 + 30])]),
    ("Bônus", [("Hora Feliz", a_cada(0, 6, 5))]),
]


def textura(nome, l, a):
    b = (arte / nome).read_bytes()
    img = Image.open(io.BytesIO(b[24:] if nome.endswith("J") else b[4:])).convert("RGBA")
    img = img.crop((0, 0, l * 2, a * 2))  # o tema tem o dobro da resolução original
    m = io.BytesIO()
    img.save(m, "PNG")
    return "data:image/png;base64," + base64.b64encode(m.getvalue()).decode()


def relogio(m):
    return f"{m // 60:02}:{m % 60:02}"


def falta(m):
    return f"em {m // 60} h {m % 60:02} min" if m >= 60 else f"em {m} min"


eventos = [(n, h, min((x - AGORA) % 1440 for x in h)) for _, g in GRUPOS for n, h in g]
primeiro = min(eventos, key=lambda e: e[2])
linhas = ""
for titulo, grupo in GRUPOS:
    linhas += f'<div class="grupo"><i class="fe"></i><b>{titulo}</b><i class="fd"></i></div>'
    for nome, horas in grupo:
        f = min((x - AGORA) % 1440 for x in horas)
        prox = (AGORA + f) % 1440
        lista = " ".join(f'<span class="{"p" if x == prox else ""}">{relogio(x)}</span>' for x in horas)
        if nome == "Crywolf":  # só às quartas e aos sábados, no Odin; a amostra é de uma quarta
            lista = '<span class="p">17:30</span><span>quarta e sábado, só no Odin</span>'
        elif nome == "Hora Feliz":
            lista += "<span>XP x1,5</span>"
        linhas += f'<div class="ev {"perto" if f <= 30 else ""}"><u></u><b>{nome}</b><em>{falta(f)}</em><div class="h">{lista}</div></div>'

fundo = Path(sys.argv[1]).resolve()
largura, altura = Image.open(fundo).size
e = largura / 640
t = {"topo": textura("newui_item_back01.OZT", 190, 64), "esq": textura("newui_item_back02-L.OZT", 21, 320), "dir": textura("newui_item_back02-R.OZT", 21, 320),
     "pe": textura("newui_item_back03.OZT", 190, 45), "fundo": textura("newui_msgbox_back.OZJ", 190, 429), "sair": textura("newui_exit_00.OZT", 36, 29)}
html = f"""<meta charset=utf-8><style>
*{{margin:0;box-sizing:border-box}} body{{width:{largura}px;height:{altura}px;overflow:hidden;background:url({fundo.as_uri()})}}
#p{{position:absolute;left:450px;top:0;width:190px;height:432px;font:10px 'Palatino Linotype';background:url({t['fundo']}) 0 0/100% 100%}}
#z{{zoom:{e};position:absolute;left:0;top:0}} .m{{position:absolute;background-size:100% 100%}}
.t{{position:absolute;left:0;right:0;top:10px;text-align:center;font-weight:bold;color:#ffdc78;text-shadow:0 0 1px #000,0 1px 1px #000}}
.escuro{{position:absolute;left:8px;right:8px;top:30px;bottom:44px;background:#00000078}}
.dest{{position:absolute;left:14px;right:14px;top:33px;height:41px;background:linear-gradient(90deg,#f07a2800,#f07a2850,#f07a2800);border-top:.6px solid #c88230;border-bottom:.6px solid #c88230;text-align:center;color:#e4dccb;font-size:8.5px;padding-top:2px}}
.dest b{{display:block;font-size:13px;line-height:14px;color:#ffdc78;text-shadow:0 1px 1px #000}} .dest s{{text-decoration:none;color:#ffb060}}
.l{{position:absolute;left:13px;width:164px;top:76px}}
.grupo{{position:relative;height:15px;text-align:center;color:#f0a850;font-size:9.5px;line-height:15px}} .grupo i{{position:absolute;top:8px;width:34px;height:.7px}}
.fe{{left:0;background:linear-gradient(90deg,#c8823000,#c88230)}} .fd{{right:0;background:linear-gradient(90deg,#c88230,#c8823000)}}
.ev{{position:relative;height:29px;color:#e4dccb;border-left:1.5px solid transparent}} .ev u{{position:absolute;left:5px;top:6px;width:4px;height:4px;background:#8a6a3a;transform:rotate(45deg)}}
.ev b{{position:absolute;left:14px;top:0;font-weight:normal;font-size:10.5px}} .ev em{{position:absolute;right:4px;top:1.5px;font-style:normal;font-size:9px;color:#b8a888}}
.h{{position:absolute;left:14px;right:4px;top:14px;font-size:8.6px;color:#8f8573;display:flex;gap:5px}} .h .p{{color:#ffdc78}}
.perto{{border-left-color:#f07a28;background:linear-gradient(90deg,#f07a2850,#f07a2800)}} .perto u{{background:#ffb060}} .perto em{{color:#ffb060}} .perto b{{color:#fff}}
.nota{{position:absolute;left:52px;right:10px;top:396px;text-align:center;font-size:8.5px;line-height:11px;color:#9a907e}}
</style><div id=z><div id=p><div class=escuro></div>
<div class=m style="left:0;top:0;width:190px;height:64px;background-image:url({t['topo']})"></div>
<div class=m style="left:0;top:64px;width:21px;height:323px;background-image:url({t['esq']})"></div>
<div class=m style="right:0;top:64px;width:21px;height:323px;background-image:url({t['dir']})"></div>
<div class=m style="left:0;bottom:0;width:190px;height:45px;background-image:url({t['pe']})"></div>
<div class=t>Eventos</div>
<div class=dest>Próximo evento<b>{primeiro[0]}</b><s>{relogio((AGORA + primeiro[2]) % 1440)}, {falta(primeiro[2])}</s></div>
<div class=l>{linhas}</div>
<div class=m style="left:13px;top:395px;width:36px;height:29px;background-image:url({t['sair']})"></div>
<div class=nota>Horário de Brasília<br>Tecla H abre e fecha</div></div></div>"""
with tempfile.TemporaryDirectory() as pasta:
    pagina, foto = Path(pasta) / "a.html", Path(pasta) / "a.png"
    pagina.write_text(html, encoding="utf-8")
    subprocess.run(["C:/Program Files/Google/Chrome/Application/chrome.exe", "--headless=new", "--hide-scrollbars", "--allow-file-access-from-files", f"--user-data-dir={pasta}/perfil",
                    f"--screenshot={foto}", f"--window-size={largura},{altura}", pagina.as_uri()], check=True, timeout=50, capture_output=True)
    img = Image.open(foto).convert("RGB")
img.save(saida / "amostra-na-tela.jpg", quality=92)
img.crop((round(450 * e), 0, largura, round(434 * e))).save(saida / "amostra-de-perto.png")
