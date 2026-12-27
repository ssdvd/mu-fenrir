"""Amostra da janela de atributos do personagem sobre uma captura do jogo. Uso: amostra.py <captura 1920x1080> <captura da janela C> <pasta de saída>

Mesma moldura e medidas da janela de eventos (190x432 unidades, tela de 640x480 na altura). Os números são de exemplo: no jogo, vêm do servidor.
Usa a Palatino do Windows ou, sem ela, a TeX Gyre Pagella. Precisa do Playwright.
"""
import base64
import io
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

raiz = Path(__file__).resolve().parents[3]
arte = raiz / "launcher/pacote/Data/TexturePacks/fenrir/Interface"
captura, janela_c, saida = map(Path, sys.argv[1:4])


def embutir(img, tipo="PNG"):
    m = io.BytesIO()
    img.save(m, tipo)
    return f"data:image/{tipo.lower()};base64," + base64.b64encode(m.getvalue()).decode()


def textura(nome, l, a):
    b = (arte / nome).read_bytes()
    return embutir(Image.open(io.BytesIO(b[24:] if nome.endswith("J") else b[4:])).convert("RGBA").crop((0, 0, l * 2, a * 2)))


TETO = 32767
BASE = [("Força", 18450, 640), ("Agilidade", 12300, 0), ("Vitalidade", 9800, 0), ("Energia", 2100, 200)]
ATAQUE = [("Dano físico", "4.105 a 6.320", "sobe"), ("Acerto em monstros", "71.240", ""), ("Acerto em jogadores", "58.910", ""), ("Velocidade de ataque", "187 de 200", ""),
          ("Chance de crítico", "30%", "sobe"), ("Chance de excelente", "45%", ""), ("Chance de dano dobrado", "10%", ""), ("Chance de ignorar defesa", "5%", ""), ("Bônus do combo", "+14.275", "")]
DEFESA = [("Defesa", "3.180", "sobe"), ("Esquiva de monstros", "4.310", ""), ("Esquiva de jogadores", "3.260", ""), ("Redução de dano", "43%", ""), ("Reflexão de dano", "15%", "")]
RESISTE = [("Gelo", 80), ("Fogo", 0), ("Água", 0), ("Terra", 0), ("Vento", 67), ("Veneno", 80), ("Raio", 50)]
RECUPERA = [("Vida", "+390 a cada 7 s"), ("Mana", "+445 a cada 3 s")]
GANHOS = [("Experiência", "500x", "sobe"), ("Drop de itens", "40%", "sobe"), ("Zen", "+30%", "")]
milhar = lambda n: f"{n:,}".replace(",", ".")  # noqa: E731

linhas = "<div class=base>"
for nome, pontos, mais in BASE:
    linhas += f"<div class=at><b>{nome}</b><em>{milhar(pontos)}{f'<i> +{mais}</i>' if mais else ''}</em><u><s style='width:{100 * pontos / TETO:.1f}%'></s></u></div>"
linhas += "</div>"
grupo = lambda t: f"<div class=grupo><i class=fe></i><b>{t}</b><i class=fd></i></div>"  # noqa: E731
item = lambda n, v, c="": f"<div class='l {c} {'aceso' if n == 'Redução de dano' else ''}'><q></q><b>{n}</b><em>{v}</em></div>"  # noqa: E731
linhas += grupo("Ataque") + "".join(item(*x) for x in ATAQUE) + grupo("Defesa") + "".join(item(*x) for x in DEFESA)
linhas += grupo("Resistências") + "<div class=res>" + "".join(f"<div class='{'' if v else 'zero'}'><b>{n}</b><em>{v}%</em></div>" for n, v in RESISTE) + "</div>"
linhas += grupo("Recuperação") + "".join(item(*x) for x in RECUPERA) + grupo("Ganhos") + "".join(item(*x) for x in GANHOS)
ficha = """<div class=ficha><h3>Redução de dano</h3><h4>O que é</h4><p>Quanto do dano recebido é cortado<br>depois da sua defesa.</p>
<h4>De onde vem</h4><p>Asas, opção excelente do set,<br>mascote e efeitos ativos.</p></div>"""

t = {"topo": textura("newui_item_back01.OZT", 190, 64), "esq": textura("newui_item_back02-L.OZT", 21, 320), "dir": textura("newui_item_back02-R.OZT", 21, 320),
     "pe": textura("newui_item_back03.OZT", 190, 45), "fundo": textura("newui_msgbox_back.OZJ", 190, 429), "sair": textura("newui_exit_00.OZT", 36, 29)}
cena = Image.open(captura).convert("RGB")
e = cena.height / 480
borda = round(cena.width - 190 * e)
mapa = cena.crop((1688, 8, 1912, 232))  # com janela aberta, o jogo passa o minimapa para o lado dela
cena.paste(cena.crop((1688, 300, 1912, 524)), (1688, 8))
cena.paste(mapa, (borda - 232, 8))

estilo = f"""<meta charset=utf-8><style>
*{{margin:0;padding:0;box-sizing:border-box;font-style:normal;text-decoration:none;font-weight:normal;quotes:none}} q:before,q:after{{content:none}}
body{{overflow:hidden;background:#0b0b0c}} .z{{position:absolute;left:0;top:0;transform-origin:0 0}}
#p{{position:absolute;top:0;width:190px;height:432px;font:10px 'Palatino Linotype','TeX Gyre Pagella';background:url({t['fundo']}) 0 0/100% 100%}}
.m{{position:absolute;background-size:100% 100%}} .escuro{{position:absolute;left:8px;right:8px;top:30px;bottom:44px;background:#00000078}}
.t{{position:absolute;left:0;right:0;top:10px;text-align:center;font-weight:bold;color:#ffdc78;text-shadow:0 0 1px #000,0 1px 1px #000}}
.c{{position:absolute;left:13px;width:164px;top:31px}}
.sub{{text-align:center;font-size:8.5px;line-height:11px;color:#c9a56a}}
.base{{display:grid;grid-template-columns:1fr 1fr;gap:0 8px;padding:2px 2px 3px;border-top:.6px solid #c88230;border-bottom:.6px solid #c88230;background:linear-gradient(90deg,#f07a2800,#f07a2838,#f07a2800)}}
.at{{position:relative;height:16.5px}} .at b{{position:absolute;left:0;top:0;font-size:9px;color:#e4dccb}} .at em{{position:absolute;right:0;top:0;font-size:9px;color:#ffdc78}} .at em i{{color:#6fb7ff;font-size:7.5px}}
.at u{{position:absolute;left:0;right:0;top:12.4px;height:2.4px;background:#000000c0;border:.4px solid #5e4a2c}} .at s{{display:block;height:100%;background:linear-gradient(90deg,#8a3a12,#f0a030)}}
.grupo{{position:relative;height:12px;text-align:center}} .grupo b{{font-size:9.3px;line-height:12px;font-weight:bold;color:#f0a850}} .grupo i{{position:absolute;top:6.5px;width:40px;height:.7px}}
.fe{{left:0;background:linear-gradient(90deg,#c8823000,#c88230)}} .fd{{right:0;background:linear-gradient(90deg,#c88230,#c8823000)}}
.l{{position:relative;height:11px;border-left:1.5px solid transparent}} .l q{{position:absolute;left:3px;top:4px;width:3px;height:3px;background:#8a6a3a;transform:rotate(45deg)}}
.l b{{position:absolute;left:11px;top:0;font-size:9.2px;line-height:11px;color:#e4dccb}} .l em{{position:absolute;right:3px;top:0;font-size:9.2px;line-height:11px;color:#ffffff}} .l.sobe em{{color:#6fb7ff}}
.aceso{{border-left-color:#ffdc78;background:linear-gradient(90deg,#f07a2870,#f07a2810)}} .aceso b{{color:#fff}}
.res{{display:flex;justify-content:space-between;padding:0 3px 2px 4px;text-align:center}} .res div{{font-size:8.4px;line-height:10.5px}} .res b{{display:block;color:#c9a56a}} .res em{{color:#fff}} .res .zero em{{color:#7d7464}}
.nota{{position:absolute;left:52px;right:10px;top:396px;text-align:center;font-size:8.5px;line-height:11px;color:#9a907e}} .nota i{{color:#6fb7ff}}
.ficha{{position:absolute;left:-168px;top:193px;width:160px;background:#0c0806f4;border:.7px solid #8a6a3a;padding:5px 8px 7px;font-size:9px;line-height:11px;color:#e4dccb;white-space:nowrap}}
.ficha h3{{font-size:11.5px;line-height:14px;font-weight:bold;color:#ffdc78;border-bottom:.7px solid #c88230;padding-bottom:1px}} .ficha h4{{font-size:9px;font-weight:bold;color:#f0a850;margin-top:4px}}
#b{{position:absolute;white-space:nowrap;left:12px;top:111.5px;height:12px;padding:0 6px 0 5px;font:bold 9px/11.5px 'Palatino Linotype','TeX Gyre Pagella';color:#ffdc78;border:.7px solid #a07c48;background:linear-gradient(#3a2412,#1a0e06)}}
#b i{{display:inline-block;width:3.4px;height:3.4px;margin:0 4px 1.6px 0;background:#ffb060;transform:rotate(45deg)}}
</style>"""
painel = f"""<div id=p style="left:LEFT"><div class=escuro></div>
<div class=m style="left:0;top:0;width:190px;height:64px;background-image:url({t['topo']})"></div>
<div class=m style="left:0;top:64px;width:21px;height:323px;background-image:url({t['esq']})"></div>
<div class=m style="right:0;top:64px;width:21px;height:323px;background-image:url({t['dir']})"></div>
<div class=m style="left:0;bottom:0;width:190px;height:45px;background-image:url({t['pe']})"></div>
<div class=t>Atributos</div>
<div class=c><div class=sub>Mestre das Lâminas, nível 400, 52 resets</div>{linhas}</div>
<div class=m style="left:13px;top:395px;width:36px;height:29px;background-image:url({t['sair']})"></div>
<div class=nota>Barra cheia: 32.767, o máximo<br><i>Azul</i>: com efeito ativo</div>{ficha}</div>"""

ficha_c = Image.open(janela_c).convert("RGB").crop((0, 0, 285, 640))
with sync_playwright() as pw:
    local = Path("/opt/pw-browsers/chromium")  # na nuvem do Claude o navegador já vem instalado
    nav = pw.chromium.launch(executable_path=local if local.exists() else None)

    def foto(html, l, a, nome):
        pagina = nav.new_page(viewport={"width": l, "height": a})
        pagina.set_content(estilo + html)
        pagina.evaluate("document.fonts.ready")
        fim = pagina.evaluate("document.querySelector('.c') ? document.querySelector('.c').offsetHeight + 31 : 0")
        assert fim <= 389, f"não coube: {fim}"
        pagina.screenshot(path=saida / nome)
        print(nome, fim)

    foto(f"<img src='{embutir(cena, 'JPEG')}' style='position:absolute;left:0;top:0'><div class=z style='transform:scale({e})'>{painel.replace('LEFT', f'{cena.width / e - 190}px')}</div>", *cena.size, "na-tela.png")
    foto(f"<div class=z style='transform:scale(3)'>{painel.replace('LEFT', '176px')}</div>", 1098, 1296, "de-perto.png")
    foto(f"<img src='{embutir(ficha_c)}' style='position:absolute;left:0;top:0;width:570px'><div class=z style='transform:scale(3)'><div id=b><i></i>Ver tudo</div></div>", 570, 860, "botao-na-janela-c.png")
