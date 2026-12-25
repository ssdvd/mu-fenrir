"""Montagem da dica dos itens de consumir, a partir dos arquivos que o jogo lê. Não é captura do jogo.

Uso: python docs/design/amostra-consumiveis.py <Data/Items do cliente montado> <saida.png>
"""
import html
import json
import subprocess
import sys
import tempfile
from pathlib import Path

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
QUAIS = [("14-3", 0, 255), ("14-8", 0, 40), ("14-85", 0, 1), ("14-14", 0, 1), ("14-9", 0, 1), ("14-11", 10, 1), ("14-46", 0, 3), ("14-39", 0, 20), ("14-16", 0, 1)]
FIXOS = {"@numberOfItems": "Número de itens: {durability}", "@cannotBeSold": "Não pode ser vendido."}

pasta, saida = Path(sys.argv[1]), Path(sys.argv[2]).resolve()
itens = {f"14-{i['number']}": i for i in json.loads((pasta / "Group14_Potion.json").read_text(encoding="utf-8-sig"))["items"]}


def no_nivel(x, nivel):
    a, b = x.get("levels", (0, 15))
    return a <= nivel <= b


def dica(chave, nivel, quantidade):
    i = itens[chave]
    pt = lambda t: FIXOS.get(t, t) if isinstance(t, str) else t.get("pt", t["en"])  # noqa: E731
    nome = pt(i["name"])
    for x in i.get("nameLines", []):
        if no_nivel(x, nivel) and "text" in x:
            nome = pt(x["text"]).replace("{name}", nome)
            break
    s = f'<div class="nome">{html.escape(nome)}</div>'
    for x in i["description"]:
        if no_nivel(x, nivel):
            t = pt(x["text"]).replace("{durability}", str(quantidade))
            classe = "traco" if not t.strip() else {"yellow": "texto", "red": "vermelho"}.get(x.get("color"), "normal")
            s += f'<div class="{classe}">{html.escape(t)}</div>'
    return f'<div class="dica">{s}</div>'


pagina = f"""<meta charset=utf-8><style>
body {{ margin: 0; padding: 26px; width: 1148px; background: #1b1815; display: flex; flex-wrap: wrap; gap: 22px; align-items: flex-start; font: 17px/1.3 'Palatino Linotype'; }}
.dica {{ width: 340px; background: rgba(10,8,7,.94); border: 1px solid #6b4f2a; padding: 8px 10px 10px; text-align: center; color: #fff; }}
.nome {{ font-weight: bold; color: #e8b04a; margin-bottom: 8px; }} .vermelho {{ color: #ff331a; }}
.traco {{ border-top: 1px solid #4a3720; margin: 9px 0; }} .texto {{ text-align: left; color: #dccba6; }}
</style>{''.join(dica(*q) for q in QUAIS)}"""
with tempfile.TemporaryDirectory() as t:
    p = Path(t) / "a.html"
    p.write_text(pagina, encoding="utf-8")
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={t}/perfil", "--force-device-scale-factor=2", "--window-size=1200,640", f"--screenshot={saida}", p.as_uri()], check=True, capture_output=True)
