"""Desenha a engrenagem do MU Helper e o botão da poção automática. Uso: gerar-botoes.py [pasta para ver em PNG]

A engrenagem original era uma chave de boca de 12 pixels, e ampliada virou um borrão: a moldura fica, e o desenho é refeito.
"""
import io
import math
import struct
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

RAIZ = Path(__file__).resolve().parents[2]
PACOTE = RAIZ / "launcher/pacote/Data"
TEXTURAS = PACOTE / "TexturePacks/fenrir/Interface"
Z = 16


def abrir(caminho: Path) -> tuple[bytes, Image.Image]:
    dados = caminho.read_bytes()
    return dados, Image.open(io.BytesIO(dados[4:])).convert("RGBA")


def gravar(im: Image.Image, caminho: Path, escala: int = 0) -> None:
    """No pacote de texturas, os 4 primeiros bytes são "MUX" e quantas vezes a imagem é maior que a original."""
    tga = struct.pack("<3B5x4H2B", 0, 0, 2, 0, 0, *im.size, 32, 8)
    caminho.write_bytes((b"MUX" + bytes([escala]) if escala else tga[:4]) + tga + im.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes("raw", "BGRA"))
    if len(sys.argv) > 1:
        im.resize((im.width * 6, im.height * 6), 0).save(Path(sys.argv[1]) / f"{caminho.stem}.png")


def degrade(tamanho, alto, baixo):
    im = Image.new("RGBA", (1, tamanho[1]))
    for y in range(tamanho[1]):
        k = y / (tamanho[1] - 1)
        im.putpixel((0, y), tuple(round(a + (b - a) * k) for a, b in zip(alto, baixo)) + (255,))
    return im.resize(tamanho)


def engrenagem(alto, baixo) -> Image.Image:
    """36 x 26, transparente, desenhada 16 vezes maior e reduzida."""
    L, A = 36 * Z, 26 * Z
    cx, cy, mascara = 17 * Z, 13.6 * Z, Image.new("L", (L, A))
    d = ImageDraw.Draw(mascara)
    roda = lambda r, v: d.ellipse((cx - r * Z, cy - r * Z, cx + r * Z, cy + r * Z), fill=v)  # noqa: E731
    for i in range(8):
        a = math.tau * (i + .5) / 8
        ponto = lambda r, lado: (cx + Z * (r * math.cos(a) - lado * math.sin(a)), cy + Z * (r * math.sin(a) + lado * math.cos(a)))  # noqa: E731, B023
        d.polygon([ponto(5, -2.1), ponto(8.2, -1.3), ponto(8.2, 1.3), ponto(5, 2.1)], fill=255)
    roda(6.1, 255)
    roda(2.6, 0)
    cor = degrade((L, A), alto, baixo)
    # Luz em cima e sombra embaixo de cada borda, para parecer metal.
    luz = ImageChops.subtract(mascara, ImageChops.offset(mascara, 0, int(.9 * Z)))
    sombra = ImageChops.subtract(mascara, ImageChops.offset(mascara, 0, -int(.9 * Z)))
    cor = Image.composite(Image.new("RGBA", cor.size, (255, 255, 255, 255)), cor, luz.point(lambda v: v * 6 // 10))
    cor = Image.composite(Image.new("RGBA", cor.size, (0, 0, 0, 255)), cor, sombra.point(lambda v: v * 4 // 10))
    cor.putalpha(mascara)
    contorno = Image.new("RGBA", (L, A), (0, 0, 0, 255))
    contorno.putalpha(mascara.filter(ImageFilter.MaxFilter(2 * int(.8 * Z) + 1)))
    contorno.alpha_composite(cor)
    return contorno.resize((36, 26), Image.Resampling.LANCZOS)


def helper() -> None:
    caminho = TEXTURAS / "MacroUI/MacroUI_Setup.OZT"
    _, im = abrir(caminho)
    for i, cores in enumerate((((236, 236, 232), (128, 132, 138)), ((255, 226, 110), (226, 128, 18)), ((170, 170, 168), (92, 94, 98)))):
        topo = 26 * i
        # Por baixo do desenho antigo: cada linha segue de uma borda à outra.
        for y in range(topo + 6, topo + 23):
            a, b = im.getpixel((6, y)), im.getpixel((28, y))
            for x in range(7, 28):
                im.putpixel((x, y), tuple(round(p + (q - p) * (x - 6) / 22) for p, q in zip(a, b)))
        im.alpha_composite(engrenagem(*cores), (0, topo))
    gravar(im, caminho, 2)


def caixas() -> None:
    """Caixa de marcar e opção do painel do MU Helper, vazias e marcadas. 48 x 48 cada, desenhadas 8 vezes maiores."""
    lado, folha = 48 * 8, Image.new("RGBA", (128, 128))
    for linha, redonda in enumerate((False, True)):
        for coluna, marcada in enumerate((False, True)):
            im = Image.new("RGBA", (lado, lado))
            d = ImageDraw.Draw(im)
            forma = (lambda f, cor: d.ellipse((f * 8, f * 8, lado - f * 8, lado - f * 8), fill=cor)) if redonda else (lambda f, cor: d.rounded_rectangle((f * 8, f * 8, lado - f * 8, lado - f * 8), 40, fill=cor))  # noqa: E731
            forma(1, (0, 0, 0, 220))
            forma(3, (200, 164, 100, 255) if marcada else (138, 114, 76, 255))
            forma(6.5, (0, 0, 0, 255))
            forma(8, (34, 26, 18, 255) if marcada else (20, 17, 14, 255))
            if marcada and redonda:
                forma(15, (120, 60, 14, 255)), forma(16.5, (255, 200, 90, 255))
            elif marcada:
                d.line([(13 * 8, 25 * 8), (21 * 8, 33 * 8), (36 * 8, 14 * 8)], fill=(255, 208, 104, 255), width=46, joint="curve")
                for x, y in ((13, 25), (36, 14)):
                    d.ellipse((x * 8 - 22, y * 8 - 22, x * 8 + 22, y * 8 + 22), fill=(255, 208, 104, 255))
            folha.paste(im.resize((48, 48), Image.Resampling.LANCZOS), (48 * coluna, 48 * linha))
    gravar(folha, PACOTE / "Interface/fenrir_helper.OZT")


def pocao() -> None:
    """Dois quadros de 72 x 58, um embaixo do outro: ligada e apagada."""
    _, moldura = abrir(TEXTURAS / "newui_Bt_lock02.OZT")
    b, miolo, mascara = moldura.crop((0, 0, 72, 58)), Image.new("RGBA", (72, 58)), Image.new("L", (72, 58))
    for y in range(58):
        for x in range(72):
            miolo.putpixel((x, y), tuple(int(v * .42) for v in b.getpixel((14 if x < 36 else 57, y))[:3]) + (255,))
    mascara.paste(255, (15, 9, 57, 46))
    b.paste(miolo, (0, 0), mascara.filter(ImageFilter.GaussianBlur(1.5)))
    item = Image.open(RAIZ / "publico/site/app/estatico/itens/14-3.webp").convert("RGBA")
    item = item.crop(item.getbbox())
    item.thumbnail((32, 36), Image.Resampling.LANCZOS)
    b.alpha_composite(item, ((72 - item.width) // 2, (55 - item.height) // 2))
    cinza = b.convert("L").point(lambda v: int(v * .55))
    apagada = Image.blend(b, Image.merge("RGBA", (cinza, cinza, cinza, b.getchannel("A"))), .92)
    folha = Image.new("RGBA", (128, 128))
    folha.paste(b, (0, 0))
    folha.paste(apagada, (0, 58))
    gravar(folha, PACOTE / "Interface/fenrir_pocao.OZT")


helper()
caixas()
pocao()
