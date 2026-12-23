"""Desenha o botão "+N" da janela de atributos, no estilo do botão + do jogo. Uso: python docs/design/botao-somar.py [previa.png]

Três estados, um embaixo do outro: normal, com o mouse em cima e apertado (ou aberto). Sai no formato do jogo (.OZT).
"""
import struct
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

L, A, E = 100, 60, 8  # tamanho de cada estado e quantas vezes maior ele é desenhado
SAIDA = Path(__file__).resolve().parents[2] / "launcher/pacote/Data/Interface/fenrir_somar.OZT"
LETRA = ImageFont.truetype("C:/Windows/Fonts/palab.ttf", 36 * E)


def degrade(cores: list[tuple[int, int, int]]) -> Image.Image:
    im = Image.new("RGB", (1, len(cores)))
    im.putdata(cores)
    return im.resize((L * E, A * E), Image.Resampling.BICUBIC)


def moldura(folga: int, raio: int) -> Image.Image:
    m = Image.new("L", (L * E, A * E))
    ImageDraw.Draw(m).rounded_rectangle((folga * E, folga * E, (L - folga) * E - 1, (A - folga) * E - 1), raio * E, 255)
    return m


def sinais(engorda: int) -> Image.Image:
    m = Image.new("L", (L * E, A * E))
    d = ImageDraw.Draw(m)
    cx, cy, b, g = 31 * E, 30 * E, 13 * E, 4 * E
    d.rectangle((cx - b - engorda, cy - g - engorda, cx + b + engorda, cy + g + engorda), 255)
    d.rectangle((cx - g - engorda, cy - b - engorda, cx + g + engorda, cy + b + engorda), 255)
    d.text((69 * E, 31 * E), "N", 255, LETRA, "mm", stroke_width=engorda + E // 2)
    return m


def estado(aro: list, fundo: list, ouro: list, brilho: int) -> Image.Image:
    im = Image.new("RGBA", (L * E, A * E))
    luz = moldura(3, 9).filter(ImageFilter.GaussianBlur(3 * E)).point(lambda v: v * brilho // 255)
    im.paste((150, 45, 0), mask=luz)
    im.putalpha(ImageChops.lighter(luz, moldura(3, 9)))
    im.paste(degrade(aro), mask=moldura(3, 9))
    im.paste((60, 12, 0), mask=moldura(8, 5))
    im.paste(degrade(fundo), mask=moldura(10, 4))
    im.paste((50, 6, 0), mask=sinais(3 * E))
    im.paste(degrade(ouro), mask=sinais(0))
    return im.resize((L, A), Image.Resampling.LANCZOS)


def main() -> None:
    folha = Image.new("RGBA", (L, A * 3))
    ouro, brasa = [(255, 250, 170), (255, 214, 50), (255, 160, 20)], [(190, 62, 8), (128, 26, 2), (170, 52, 6)]
    folha.paste(estado([(255, 246, 190), (255, 205, 70), (232, 130, 22)], brasa, ouro, 150), (0, 0))
    folha.paste(estado([(255, 255, 235), (255, 236, 130), (255, 180, 50)], [(240, 110, 24), (190, 56, 6), (225, 96, 18)], [(255, 255, 225), (255, 238, 110), (255, 200, 50)], 230), (0, A))
    folha.paste(estado([(120, 82, 34), (176, 128, 62), (238, 214, 150)], [(52, 24, 8), (34, 14, 4), (62, 32, 10)], [(255, 214, 110), (240, 158, 44), (206, 110, 20)], 60), (0, A * 2))
    tga = struct.pack("<3B5x4H2B", 0, 0, 2, 0, 0, *folha.size, 32, 8)
    SAIDA.write_bytes(tga[:4] + tga + folha.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes("raw", "BGRA"))
    if len(sys.argv) > 1:
        folha.save(sys.argv[1])


main()
