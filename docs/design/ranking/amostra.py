"""Amostra da janela /ranking, com a moldura e as medidas da janela de eventos (190x432 unidades). Uso: amostra.py <pasta de saída>

Os nomes e os números são de exemplo: no jogo, quem monta a tela é o servidor (publico/jogo/trava/RankingSemanal.cs). Precisa do Chrome (CHROME=caminho).
"""
import base64
import io
import os
import subprocess
import sys
from pathlib import Path

from PIL import Image

raiz = Path(__file__).resolve().parents[3]
arte, saida = raiz / "launcher/pacote/Data/TexturePacks/fenrir/Interface", Path(sys.argv[1]).resolve()
CHROME = os.environ.get("CHROME", r"C:\Program Files\Google\Chrome\Application\chrome.exe")


def textura(nome, l, a):
    b, m = (arte / nome).read_bytes(), io.BytesIO()
    Image.open(io.BytesIO(b[24:] if nome.endswith("J") else b[4:])).convert("RGBA").crop((0, 0, l * 2, a * 2)).save(m, "PNG")
    return "data:image/png;base64," + base64.b64encode(m.getvalue()).decode()


RANKINGS = [("Resets", [("Skadi", 34), ("Ulfgar", 29), ("Liv", 25)], ("Você: 7º", 14)), ("PK", [("Sigrun", 21), ("Knut", 18), ("Orm", 16)], ("Você ainda não pontuou", None)),
            ("Herói", [("Fenrir", 9), ("Astrid", 8), None], ("Você está no pódio", None)), ("Monstros de eventos", [("Runa", 1840), ("Yrsa", 1582), ("Vidar", 1361)], ("Você: 12º", 402))]
milhar = lambda n: f"{n:,}".replace(",", ".")  # noqa: E731
item = lambda n, v, c="": f"<div class='l {c}'><q></q><b>{n}</b><em>{'' if v is None else milhar(v)}</em></div>"  # noqa: E731
linhas = "<div class=destaque><p>A semana termina em</p><h2>5 d 4 h</h2><p class=q>domingo, 23:59, em Brasília</p></div>"
for titulo, podio, (seu, pontos) in RANKINGS:
    linhas += f"<div class=grupo><i class=fe></i><b>{titulo}</b><i class=fd></i></div>"
    for lugar, quem in enumerate(podio, 1):
        nome, valor = quem or ("Vago", None)
        linhas += item(f"{lugar}º&nbsp; {nome}", valor, "sobe" if nome == "Fenrir" else "aceso" if nome == "Sigrun" else "")
    linhas += item(seu, pontos, "" if "ainda" in seu else "sobe")
ficha = """<div class=ficha><h3>PK</h3><h4>O que conta</h4><p>Mortes que dão PK. A mesma vítima<br>vale uma vez por dia, e ela precisa<br>ter pelo menos metade dos seus<br>resets.</p>
<h4>1º lugar</h4><p>5.000 Pontos Goblin</p><h4>2º lugar</h4><p>3.000 Pontos Goblin</p><h4>3º lugar</h4><p>1.500 Pontos Goblin</p></div>"""
t = {"topo": textura("newui_item_back01.OZT", 190, 64), "esq": textura("newui_item_back02-L.OZT", 21, 320), "dir": textura("newui_item_back02-R.OZT", 21, 320),
     "pe": textura("newui_item_back03.OZT", 190, 45), "fundo": textura("newui_msgbox_back.OZJ", 190, 429), "sair": textura("newui_exit_00.OZT", 36, 29)}
html = f"""<!DOCTYPE html><meta charset=utf-8><style>
*{{margin:0;padding:0;box-sizing:border-box;font-style:normal;font-weight:normal;quotes:none}} q:before,q:after{{content:none}}
body{{overflow:hidden;background:#0b0b0c}} .z{{position:absolute;left:0;top:0;transform-origin:0 0;transform:scale(3)}}
#p{{position:absolute;left:186px;top:0;width:190px;height:432px;font:10px 'Palatino Linotype','TeX Gyre Pagella';background:url({t['fundo']}) 0 0/100% 100%}}
.m{{position:absolute;background-size:100% 100%}} .escuro{{position:absolute;left:8px;right:8px;top:30px;bottom:44px;background:#00000078}}
.t{{position:absolute;left:0;right:0;top:10px;text-align:center;font-weight:bold;color:#ffdc78;text-shadow:0 0 1px #000,0 1px 1px #000}}
.c{{position:absolute;left:13px;width:164px;top:32px}}
.destaque{{height:40px;text-align:center;border-top:.7px solid #c88230;border-bottom:.7px solid #c88230;background:linear-gradient(90deg,#f07a2800,#f07a2850,#f07a2800)}}
.destaque p{{font-size:8.5px;line-height:11px;color:#e4dccb}} .destaque h2{{font-size:13px;line-height:15px;font-weight:bold;color:#ffdc78}} .destaque .q{{color:#ffb060}}
.grupo{{position:relative;height:13px;text-align:center}} .grupo b{{font-size:9.5px;line-height:13px;font-weight:bold;color:#f0a850}} .grupo i{{position:absolute;top:7px;width:32px;height:.7px}}
.fe{{left:0;background:linear-gradient(90deg,#c8823000,#c88230)}} .fd{{right:0;background:linear-gradient(90deg,#c88230,#c8823000)}}
.l{{position:relative;height:11px;border-left:2px solid transparent}} .l q{{position:absolute;left:3px;top:4px;width:3px;height:3px;background:#8a6a3a;transform:rotate(45deg)}}
.l b{{position:absolute;left:10px;top:0;font-size:9.2px;line-height:11px;color:#e4dccb}} .l em{{position:absolute;right:3px;top:0;font-size:9.2px;line-height:11px;color:#fff}} .l.sobe em{{color:#6fb7ff}}
.aceso{{border-left-color:#ffdc78;background:linear-gradient(90deg,#f07a2870,#f07a2810)}} .aceso b{{color:#fff}}
.nota{{position:absolute;left:52px;right:10px;top:396px;text-align:center;font-size:8.5px;line-height:11px;color:#9a907e}}
.ficha{{position:absolute;left:-180px;top:90px;width:172px;background:#0c0806f4;border:.7px solid #8a6a3a;padding:5px 8px 7px;font-size:9px;line-height:11px;color:#e4dccb;white-space:nowrap}}
.ficha h3{{font-size:11.5px;line-height:14px;font-weight:bold;color:#ffdc78;border-bottom:.7px solid #c88230;padding-bottom:1px}} .ficha h4{{font-size:9px;font-weight:bold;color:#f0a850;margin-top:4px}}
</style><div class=z><div id=p><div class=escuro></div>
<div class=m style="left:0;top:0;width:190px;height:64px;background-image:url({t['topo']})"></div>
<div class=m style="left:0;top:64px;width:21px;height:323px;background-image:url({t['esq']})"></div>
<div class=m style="right:0;top:64px;width:21px;height:323px;background-image:url({t['dir']})"></div>
<div class=m style="left:0;bottom:0;width:190px;height:45px;background-image:url({t['pe']})"></div>
<div class=t>Rankings</div><div class=c>{linhas}</div>
<div class=m style="left:13px;top:395px;width:36px;height:29px;background-image:url({t['sair']})"></div>
<div class=nota>Passe o mouse para ver as regras<br>Os 50 primeiros estão no site</div>{ficha}</div></div>"""
(saida / "janela.html").write_text(html, encoding="utf-8")
subprocess.run([CHROME, "--headless=new", f"--user-data-dir={saida / 'chrome'}", "--hide-scrollbars", "--window-size=1128,1296", f"--screenshot={saida / 'janela.png'}",
                (saida / "janela.html").as_uri()], check=True, capture_output=True, timeout=50)
