"""Remonta as pinturas originais do jogo, que o cliente guarda cortadas em pedaços, e grava as imagens do site e do launcher.

Uso, na raiz do repo: python docs/design/montar-capa.py <pasta Data do cliente>   (precisa de Pillow)
Use um cliente com a arte de fábrica: o gerar-telas.py troca essas mesmas telas pelas nossas no pacote do launcher.
A tela de carregamento tem duas versões da mesma pintura, a do fogo e a do raio, deslocadas em 642 pixels.
Juntas, elas dão a cena inteira: o cavaleiro no meio, o fogo de um lado e o raio do outro.
"""
import io
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

INTERFACE, LOGO = Path(sys.argv[1]) / "Interface", Path(sys.argv[1]) / "Logo"
SAIDA = Path(__file__).resolve().parents[2] / "publico/site/app/estatico"
DESLOCAMENTO, LARGURA, ALTURA, JUNTA = 642, 1280, 735, 240


def abrir(caminho):
    dados = caminho.read_bytes()
    return Image.open(io.BytesIO(dados[dados.index(b"\xff\xd8\xff", 1):])).convert("RGB")


def pintura(nome):
    tela, x = Image.new("RGB", (LARGURA, ALTURA)), 0
    for i in range(6):
        parte = abrir(INTERFACE / nome.format(i + 1))
        if i == 3:
            x = 0
        tela.paste(parte, (x, 0 if i < 3 else 512))
        x += parte.width
    return tela


fogo, raio = pintura("lo_back_im0{}.OZJ"), pintura("lo_back_im0{}_Blue.OZJ")
capa = Image.new("RGB", (DESLOCAMENTO + LARGURA, ALTURA))
capa.paste(fogo, (0, 0))
# As duas cores se misturam aos poucos no meio do cavaleiro.
passagem = Image.new("L", (LARGURA, 1), 255)
inicio = (LARGURA - DESLOCAMENTO - JUNTA) // 2
for x in range(inicio + JUNTA):
    passagem.putpixel((x, 0), max(0, (x - inicio) * 255 // JUNTA))
capa.paste(raio, (DESLOCAMENTO, 0), passagem.resize((LARGURA, ALTURA)))
capa.save(SAIDA / "cena.jpg", quality=86, optimize=True, progressive=True)

# Imagem que aparece quando alguém manda o link: 1200 x 630, com o nome.
previa = Image.new("RGB", (1200, 630), "#07090f")
cena = capa.resize((1500, 1500 * ALTURA // capa.width), Image.LANCZOS)
sombra = Image.new("L", (1, cena.height))
for y in range(cena.height):
    sombra.putpixel((0, y), 255 if y < 230 else max(0, 255 - (y - 230) * 255 // (cena.height - 250)))
previa.paste(cena, (-150, 0), sombra.resize(cena.size))
ImageDraw.Draw(previa).text((600, 505), "MU Fenrir", "#f1ede6", ImageFont.truetype(SAIDA / "fontes/grenze-gotisch.woff2", 170), "mm")
previa.save(SAIDA / "capa.jpg", quality=88, optimize=True)

# Fundo do launcher: 960 x 600, gravado no dobro para telas com escala. O cavaleiro fica à direita; a esquerda escurece para o texto.
L, A = 1920, 1200
fundo = Image.new("RGB", (L, A), "#07090f")
cena = capa.resize((capa.width * 5 // 4, ALTURA * 5 // 4), Image.LANCZOS)
lado = Image.new("L", (L, 1))
for x in range(L):
    lado.putpixel((x, 0), round(255 * min(1, max(0, (x - 480) / 520))))
baixo = Image.new("L", (1, A))
for y in range(A):
    baixo.putpixel((0, y), round(255 * min(1, max(0, (cena.height - 10 - y) / 420))))
fundo.paste(cena.crop((-(1350 - cena.width // 2), 0, L - (1350 - cena.width // 2), A)), (0, 0), ImageChops.multiply(lado.resize((L, A)), baixo.resize((L, A))))
ImageDraw.Draw(fundo).text((80, 122), "MU Fenrir", "#f1ede6", ImageFont.truetype(SAIDA / "fontes/grenze-gotisch.woff2", 128), "lm")
fundo.save(SAIDA.parents[3] / "launcher/app/fundo.jpg", quality=88, optimize=True)

pintura("lo_back_s5_im0{}.OZJ").save(SAIDA / "season6.jpg", quality=84, optimize=True, progressive=True)

ceu = Image.new("RGB", (1024, 512))
for i in (1, 2):
    ceu.paste(abrir(LOGO / f"Login_Back0{i}.OZJ"), ((i - 1) * 512, 0))
ceu.save(SAIDA / "faixa.jpg", quality=84, optimize=True, progressive=True)
