"""Remonta as pinturas originais do jogo, que o cliente guarda cortadas em pedaços, e grava as imagens do site.

Uso, na raiz do repo: python docs/design/montar-capa.py <pasta Data do cliente>   (precisa de Pillow)
A tela de carregamento tem duas versões da mesma pintura, a do fogo e a do raio, deslocadas em 642 pixels.
Juntas, elas dão a cena inteira: o cavaleiro no meio, o fogo de um lado e o raio do outro.
"""
import io
import sys
from pathlib import Path

from PIL import Image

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

pintura("lo_back_s5_im0{}.OZJ").save(SAIDA / "season6.jpg", quality=84, optimize=True, progressive=True)

ceu = Image.new("RGB", (1024, 512))
for i in (1, 2):
    ceu.paste(abrir(LOGO / f"Login_Back0{i}.OZJ"), ((i - 1) * 512, 0))
ceu.save(SAIDA / "faixa.jpg", quality=84, optimize=True, progressive=True)
