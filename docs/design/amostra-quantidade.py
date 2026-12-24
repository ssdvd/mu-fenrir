"""Amostra da compra em quantidade na loja (tecla X). Uso: amostra-quantidade.py <Data do cliente pronto>. Usa a arte e as medidas da janela original
(215x346 unidades) e o quantidade.rcss. O texto sai de launcher/textos/loja.json.
"""
import base64
import io
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

raiz = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(raiz / "launcher"))
import loja  # noqa: E402

arte, saida, Z = Path(sys.argv[1]) / "TexturePacks/fenrir/Interface", raiz / "docs/design/loja/quantidade.png", 3
ESCOLHIDAS, caixa = 64, loja.montar()[2]["kundun-5"]


def textura(nome, l, a):
    img = Image.open(io.BytesIO((arte / nome).read_bytes()[4:])).convert("RGBA")
    f = img.width / Image.open(io.BytesIO((arte.parents[2] / "Interface" / nome).read_bytes()[4:])).width  # o tema tem mais resolução que o original
    m = io.BytesIO()
    img.crop((0, 0, round(l * f), round(a * f))).save(m, "PNG")
    return "url(data:image/png;base64," + base64.b64encode(m.getvalue()).decode() + ")"


estilo = (raiz / "launcher/pacote/Data/Interface/RmlUi/themes/fenrir/quantidade.rcss").read_text(encoding="utf-8")
estilo = re.sub(r"@spritesheet[^{]*\{[^}]*\}|/\*.*?\*/", "", estilo, flags=re.S).replace("* var(--root-scale)", "* 1")
estilo = re.sub(r"decorator: image\(qt-botao(-\w+)?\)", lambda m: "" if m[1] else "background: var(--b) 0 0 / 100% 100%", estilo).replace("border: 1px #", "border: 1px solid #")
descricao = "".join(f"<div>{x}</div>" for x in caixa["texto"].split("#"))
botoes = "".join(f'<div class="qt-botao qt-{i}"><span class="sharp-text c" style="line-height:20px">{n}</span></div>' for i, n in enumerate(("1", "10", "64", "Máx.")))
acoes = "".join(f'<div class="a" style="left:{26 + 56 * i}px;{"filter:brightness(.6)" if i == 1 else ""}">{n}</div>' for i, n in enumerate(("Comprar", "Presente", "Cancelar")))
preco = f"{caixa['opcoes'][0]['preco'] * ESCOLHIDAS} Pontos Goblin"
item = "data:image/webp;base64," + base64.b64encode((raiz / "publico/site/app/estatico/itens/14-11.webp").read_bytes()).decode()
pagina = f"""<meta charset=utf-8><style>body{{margin:0;background:#15110d;--b:{textura('newui_btn_empty_small.OZT', 64, 29)}}}
#p{{position:absolute;left:12px;top:12px;width:215px;height:346px;background:{textura('InGameShop/ingame_pack_back03.OZT', 215, 346)} 0 0/100% 100%;font:10px 'Palatino Linotype';color:#fff}}
.sharp-text{{display:block;position:absolute;white-space:nowrap}} .c{{left:0;width:100%;text-align:center}} .n{{position:absolute;left:0;width:215px;text-align:center;font-weight:bold}}
.a{{position:absolute;top:309px;width:52px;height:26px;line-height:25px;text-align:center;font-size:9.5px;background:{textura('InGameShop/ingame_Bt03.OZT', 52, 26)} 0 0/100% 100%}}
{estilo}</style><div id=p><div class=n style="top:8px">Loja</div><img src="{item}" style="position:absolute;left:78px;top:32px;height:62px">
<div class=n style="top:98px;color:#ff0">{caixa['nome']}</div><div style="position:absolute;left:15px;top:117px;width:186px;line-height:10px;font-size:9.5px">{descricao}</div>
<div class=qt-quadro><span class="sharp-text qt-titulo">Quantas você quer?</span><div class=qt-caixa></div><span class="sharp-text qt-campo">{ESCOLHIDAS}</span>{botoes}
<span class="sharp-text qt-limite">De 1 a {caixa['ate']} por compra.</span></div><div style="position:absolute;right:20px;top:286px;font-size:7.2px">{preco}</div>{acoes}</div>"""
with tempfile.TemporaryDirectory() as t:
    (Path(t) / "a.html").write_text(pagina, encoding="utf-8")
    subprocess.run(["C:/Program Files/Google/Chrome/Application/chrome.exe", "--headless=new", "--disable-gpu", f"--user-data-dir={t}/c", f"--force-device-scale-factor={Z}", "--window-size=500,372", f"--screenshot={t}/a.png", (Path(t) / "a.html").as_uri()], check=True, capture_output=True, timeout=60)
    saida.parent.mkdir(parents=True, exist_ok=True)
    Image.open(f"{t}/a.png").crop((0, 0, 239 * Z, 370 * Z)).save(saida)
print(saida)
