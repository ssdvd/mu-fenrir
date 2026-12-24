"""Mapas do guia (F1): o mapa do TAB na posição em que o jogo mostra, com o número de cada spot. Em mapa com várias chegadas, um ponto por spot e o número da chegada em cima. Uso: mapas.py <pasta Data do cliente>"""
import struct
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

aqui = Path(__file__).resolve().parent
raiz = aqui.parents[2]
sys.path.insert(0, str(raiz / "launcher"))
import ajuda  # noqa: E402

LADO, FINAL = 1024, 512
for numero in sorted({v[3] for v in ajuda.dados["viagens"]} - {79}):
    nosso = raiz / f"docs/design/mapas/World{numero + 1}.png"
    if nosso.exists():
        im = Image.open(nosso).convert("RGBA")
    else:
        d = (Path(sys.argv[1]) / f"World{numero + 1}/mini_map.OZT").read_bytes()
        (w, h), n = struct.unpack_from("<HH", d, 16), d[20] // 8
        im = Image.frombytes("RGBA" if n == 4 else "RGB", (w, h), d[22:22 + w * h * n], "raw", "BGRA" if n == 4 else "BGR").transpose(Image.FLIP_TOP_BOTTOM).convert("RGBA")
    im = ImageEnhance.Brightness(im.resize((LADO, LADO))).enhance(1.15).rotate(45, Image.BICUBIC, expand=True)
    escala = LADO / 256 * 2 ** -.5  # pixels por casa em cada eixo, depois do giro
    spots = [(im.width / 2 + (y + x - 256) * escala, im.width / 2 + (x - y) * escala) for _, _, x, y, *_ in ajuda.spots_do(numero)]
    # Corta o preto em volta, sem perder nenhum spot.
    fundo = Image.new("RGBA", im.size, "#080605")
    fundo.alpha_composite(im)
    c = Image.eval(fundo.convert("L"), lambda v: 255 if v > 24 else 0).getbbox()
    cx = [c[0], c[2]] + [s[0] for s in spots]
    cy = [c[1], c[3]] + [s[1] for s in spots]
    lado = max(max(cx) - min(cx), max(cy) - min(cy)) + 90
    if numero in (0, 2, 3):  # nas cidades os spots ficam nas saídas: mostra só essa parte
        cx, cy = [s[0] for s in spots], [s[1] for s in spots]
        lado = max(max(cx) - min(cx), max(cy) - min(cy)) * 1.35
    x0, y0 = (max(cx) + min(cx) - lado) / 2, (max(cy) + min(cy) - lado) / 2
    final = Image.new("RGB", (round(lado), round(lado)), "#080605")
    final.paste(fundo.convert("RGB"), (-round(x0), -round(y0)))
    final = final.resize((FINAL * 2, FINAL * 2), Image.LANCZOS)
    pincel, r = ImageDraw.Draw(final), 27 if len(spots) > 20 and numero == 6 else 33
    letra = ImageFont.truetype("C:/Windows/Fonts/palab.ttf", round(r * 1.45))
    marcas = [(str(i), (px - x0) * FINAL * 2 / lado, (py - y0) * FINAL * 2 / lado) for i, (px, py) in enumerate(spots, 1)]
    lugares = [s[5] for s in ajuda.spots_do(numero)]
    if any(lugares):
        for _, px, py in marcas:
            pincel.ellipse((px - 13, py - 13, px + 13, py + 13), fill="#ffb060", outline="#160c06", width=5)
        grupos = {k: [m[1:] for m, g in zip(marcas, lugares) if g == k] for k in lugares}
        marcas = [(str(k), sum(x for x, _ in g) / len(g), max(r + 6, min(y for _, y in g) - r - 18)) for k, g in grupos.items()]
    for i, px, py in marcas:
        pincel.ellipse((px - r, py - r, px + r, py + r), fill="#160c06", outline="#ffb060", width=5)
        pincel.text((px, py - 2), i, font=letra, fill="#ffdc78", anchor="mm")
    (aqui / "mapas").mkdir(exist_ok=True)
    final.resize((FINAL, FINAL), Image.LANCZOS).save(aqui / f"mapas/{numero}.jpg", quality=86)
    print(numero, ajuda.mapas.get(numero), len(spots), "spots")
