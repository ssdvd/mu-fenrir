"""Texturas das telas do baú e do saldo, no formato do jogo (.OZT). Uso: python docs/design/baus/gerar-texturas.py [pasta para prévias .png]

fenrir_bau.OZT: o cadeado das abas trancadas, tirado do botão de trancar o baú, e o botão do saldo, com a mesma moldura e a Joia da Bênção.
fenrir_saldo.OZT: um ícone de 48 x 48 por joia ou caixa, das imagens do site (docs/design/gerar-itens.py), na ordem de ICONES.
"""
import io
import struct
import sys
from pathlib import Path

from PIL import Image, ImageFilter

RAIZ = Path(__file__).resolve().parents[3]
PACOTE, ITENS = RAIZ / "launcher/pacote/Data", RAIZ / "publico/site/app/estatico/itens"
ICONES = {"Bênção": "14-13", "Alma": "14-14", "Vida": "14-16", "Criação": "14-22", "Caos": "12-15", "Guardião": "14-31", "Harmonia": "14-42",
          "Pedra Preciosa": "14-41", "Refino Inferior": "14-43", "Refino Superior": "14-44", "Caixa da Sorte": "14-11", "Fita Vermelha": "12-32",
          "Fita Verde": "12-33", "Fita Azul": "12-34", "Chocolate Rosa": "14-32", "Chocolate Vermelha": "14-33", "Chocolate Azul": "14-34",
          "Abóbora da Sorte": "14-45", "Estrela de Natal": "14-51", "Presente do GM": "14-52", "Fogos de Festa": "14-63", "Flor de Cerejeira": "14-84",
          "Fogos de Natal": "14-99", "Estojo Brilhante": "14-141", "Estojo Elegante": "14-142", "Estojo de Aço": "14-143", "Estojo Antigo": "14-144"}
COLUNAS, LADO = 8, 48


def abrir(nome: str) -> Image.Image:
    return Image.open(io.BytesIO((PACOTE / f"TexturePacks/fenrir/Interface/{nome}.OZT").read_bytes()[4:])).convert("RGBA")


def item(codigo: str, lado: int) -> Image.Image:
    # Nos estojos um brilho corre pelo metal. A imagem do site parou no instante em que ele estoura; em icones/ ele está na média.
    proprio = Path(__file__).parent / f"icones/{codigo}.webp"
    im = Image.open(proprio if proprio.exists() else ITENS / f"{codigo}.webp").convert("RGBA")
    im = im.crop(im.getbbox())
    im.thumbnail((lado, lado), Image.Resampling.LANCZOS)
    return im


def cadeado() -> Image.Image:
    """Só o ouro do cadeado: a moldura de prata e a sombra são cinza, então ficam de fora."""
    im = abrir("newui_Bt_lock").crop((22, 10, 50, 44))
    pontos = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = pontos[x, y]
            pontos[x, y] = (r, g, b, int(a * max(0, min(1, (r - b - 25) / 60))))
    return im


def botao(topo: int) -> Image.Image:
    """Um estado do botão: a moldura do cadeado, com o miolo refeito em ferro escuro e a joia por cima."""
    im, miolo = abrir("newui_Bt_lock02").crop((0, topo, 72, topo + 58)), Image.new("RGBA", (72, 58))
    for y in range(58):
        for x in range(72):
            miolo.putpixel((x, y), tuple(int(v * .42) for v in im.getpixel((14 if x < 36 else 57, y))[:3]) + (255,))
    mascara = Image.new("L", (72, 58))
    mascara.paste(255, (15, 9, 57, 46))
    im.paste(miolo, (0, 0), mascara.filter(ImageFilter.GaussianBlur(1.5)))
    joia = item("14-13", 34)
    if topo:  # apertado: mais escuro, como os outros botões
        joia = Image.merge("RGBA", [c.point(lambda v: v * 6 // 10) for c in joia.split()[:3]] + [joia.split()[3]])
    im.alpha_composite(joia, ((72 - joia.width) // 2, (54 - joia.height) // 2))
    return im


def gravar(im: Image.Image, nome: str) -> None:
    tga = struct.pack("<3B5x4H2B", 0, 0, 2, 0, 0, *im.size, 32, 8)
    (PACOTE / f"Interface/{nome}.OZT").write_bytes(tga[:4] + tga + im.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes("raw", "BGRA"))
    if len(sys.argv) > 1:
        im.save(Path(sys.argv[1]) / f"{nome}.png")


def main() -> None:
    bau = Image.new("RGBA", (128, 128))
    bau.paste(cadeado(), (0, 0))
    bau.paste(botao(0), (32, 0))
    bau.paste(botao(58), (32, 58))
    gravar(bau, "fenrir_bau")
    folha = Image.new("RGBA", (COLUNAS * LADO, -(-len(ICONES) // COLUNAS) * LADO))
    for i, codigo in enumerate(ICONES.values()):
        im = item(codigo, LADO - 2)
        folha.paste(im, (i % COLUNAS * LADO + (LADO - im.width) // 2, i // COLUNAS * LADO + (LADO - im.height) // 2))
    gravar(folha, "fenrir_saldo")


if __name__ == "__main__":
    main()
