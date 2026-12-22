"""Encaixa no jogo, no site e no launcher a abertura e a barra que o David fez no Gemini (docs/design/origem).

Uso: python docs/design/adaptar-arte.py <pasta do realesrgan-ncnn-vulkan>   (rode depois de gerar-telas.py e ampliar-telas.py)

A barra enviada é uma captura inteira, com poções, números e níveis por cima. Aqui ela volta a ser as peças que o jogo monta:
o que está visível vem da imagem dele; o que fica atrás de número ou poção vem da peça original ampliada, no mesmo tom.
"""
import importlib.util
import io
import subprocess
import sys
import tempfile
from pathlib import Path

import letreiros
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageStat

AQUI = Path(__file__).parent
RAIZ = AQUI.parents[1]
PROGRAMA = Path(sys.argv[1])
ORIGINAIS = RAIZ / "cliente/jogo/Data/Interface"
ESTATICO = RAIZ / "publico/site/app/estatico"
E = 4

spec = importlib.util.spec_from_file_location("gerar_telas", AQUI / "gerar-telas.py")
telas = importlib.util.module_from_spec(spec)
spec.loader.exec_module(telas)


def abrir(nome: str) -> Image.Image:
    return Image.open(io.BytesIO((ORIGINAIS / nome).read_bytes()[24:])).convert("RGB")


def ampliar(imagens: dict[str, Image.Image]) -> dict[str, Image.Image]:
    """4x com o Real-ESRGAN, com 8 pixels de borda repetida para as emendas não marcarem."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as pasta:
        ent, sai = Path(pasta, "e"), Path(pasta, "s")
        ent.mkdir(), sai.mkdir()
        for n, (nome, i) in enumerate(imagens.items()):
            borda = Image.new("RGB", (i.width + 16, i.height + 16))
            borda.paste(i.resize(borda.size), (0, 0))
            borda.paste(i, (8, 8))
            borda.save(ent / f"{n}.png")
        subprocess.run([str(PROGRAMA / "realesrgan-ncnn-vulkan.exe"), "-i", str(ent), "-o", str(sai), "-n", "realesrgan-x4plus", "-f", "png"],
                       check=True, capture_output=True, cwd=PROGRAMA, timeout=100)
        return {nome: Image.open(sai / f"{n}.png").convert("RGB").crop((32, 32, 32 + i.width * 4, 32 + i.height * 4)) for n, (nome, i) in enumerate(imagens.items())}


def abertura(grande: Image.Image) -> None:
    telas.titulo_e_carga(grande, sem_barra(grande))
    # Site: mesma cena, com o nome e o emblema trocados pelo céu, porque a página escreve por cima.
    l, a = grande.size
    cena = grande.crop((0, round(a * .1165), l, round(a * .832)))
    # Céu refeito com as duas margens limpas, à esquerda e à direita do nome.
    alt, meio = cena.height, round(l * .49)
    margens = [cena.crop((round(l * x), 0, round(l * (x + .03)), alt)).resize((meio, alt)).filter(ImageFilter.GaussianBlur(50)) for x in (.005, .492)]
    ceu = cena.copy()
    ceu.paste(Image.composite(margens[1], margens[0], Image.linear_gradient("L").rotate(90).resize((meio, alt))), (0, 0))
    m = Image.new("L", cena.size)
    ImageDraw.Draw(m).rounded_rectangle((l * .04, alt * .07, l * .485, alt * .535), 60, fill=255)
    cena = Image.composite(ceu, cena, m.filter(ImageFilter.GaussianBlur(28)))
    larg = cena.height * 2
    cena.crop((l - larg, 0, l, cena.height)).resize((1800, 900), Image.LANCZOS).save(ESTATICO / "cena.jpg", quality=86, progressive=True)
    # Prévia de links e fundo do launcher: 1200 x 630, com o nome.
    banda = grande.crop((0, round(a * .1165), l, round(a * .832)))
    corte = banda.resize((round(630 * banda.width / banda.height), 630), Image.LANCZOS)
    sobra = corte.width - 1200
    corte = corte.crop((sobra // 3, 0, sobra // 3 + 1200, 630))
    corte.save(ESTATICO / "capa.jpg", quality=88)
    corte.save(RAIZ / "launcher/app/fundo.jpg", quality=90)


def sem_barra(grande: Image.Image) -> Image.Image:
    """Tela de carregamento de mapa: a mesma arte, com pedra no lugar da barra de progresso."""
    l, a = grande.size
    pedra = grande.crop((0, 0, l, round(a * .1))).transpose(Image.FLIP_TOP_BOTTOM).resize((l, round(a * .13)))
    saida, y = grande.copy(), round(a * .855)
    m = Image.new("L", pedra.size)
    ImageDraw.Draw(m).rectangle((0, pedra.height * .12, l, pedra.height * .88), fill=255)
    saida.paste(pedra, (0, y), m.filter(ImageFilter.GaussianBlur(24)))
    return saida


def barra(pecas: dict[str, Image.Image]) -> None:
    # Posição da barra de 640 x 51 dentro da captura, achada por comparação com a tela do jogo.
    dele = Image.open(AQUI / "origem/barra.png").convert("RGB").transform((640 * E, 51 * E), Image.EXTENT, (14, 29.6, 2794, 326), Image.BICUBIC)
    base = Image.new("RGB", dele.size)
    for nome, x in (("newui_menu01.OZJ", 0), ("newui_menu02.OZJ", 256), ("partCharge1/newui_menu03.OZJ", 384)):
        base.paste(pecas[nome], (x * E, 0))
    for n, nome in enumerate(BOTOES):
        base.paste(pecas[nome].crop((0, 0, 30 * E, 41 * E)), ((489 + 30 * n) * E, 0))

    def caixa(*r: float) -> tuple[int, ...]:
        return tuple(round(v * E) for v in r)

    # Tom: ajusta a peça original ao claro e escuro da imagem dele, medido nos espaços numerados, que estão limpos.
    ref = caixa(222, 4, 382, 40)
    mo, md = ImageStat.Stat(base.crop(ref).convert("L")), ImageStat.Stat(dele.crop(ref).convert("L"))
    ganho = md.stddev[0] / mo.stddev[0]

    def tom(i: Image.Image) -> Image.Image:
        return i.point(lambda v: max(0, min(255, round((v - mo.mean[0]) * ganho + md.mean[0]))) if v < 90 else round(v * .6 + .4 * max(0, min(255, (v - mo.mean[0]) * ganho + md.mean[0]))))

    fundo = tom(base)
    m = Image.new("L", dele.size, 255)
    d = ImageDraw.Draw(m)
    for n in range(4):  # poção e quantidade
        d.rectangle(caixa(13 + 37.6 * n, 12, 38.5 + 37.6 * n, 38.5), fill=0)
    d.rectangle(caixa(158, 11.5, 203, 42), fill=0)  # nível de vida e número
    d.rectangle(caixa(172, 31, 234, 46.5), fill=0)  # números de vida e SD
    d.rectangle(caixa(205, 3, 219.5, 41), fill=0)
    d.rectangle(caixa(390, 6, 413, 38), fill=0)     # habilidade escolhida
    d.rectangle(caixa(420, 3, 435.500, 41), fill=0)
    d.rectangle(caixa(438, 2, 481, 42), fill=0)
    d.rectangle(caixa(418, 31, 480, 46.5), fill=0)  # números de AG e mana
    d.rectangle(caixa(630, 40, 640, 51), fill=0)    # número da experiência
    novo = Image.composite(dele, fundo, m.filter(ImageFilter.GaussianBlur(3)))
    # Pedra vazia da vida: o vidro de cima é dele, o resto é a original escurecida.
    gravar = telas.gravar
    gravar("Interface/newui_menu01.OZJ", novo.crop(caixa(0, 0, 256, 51)), (256, 51), E)
    gravar("Interface/newui_menu02.OZJ", novo.crop(caixa(256, 0, 384, 51)), (128, 51), E)
    gravar("Interface/partCharge1/newui_menu03.OZJ", novo.crop(caixa(384, 0, 640, 51)), (256, 51), E)
    gravar("Interface/newui_menu02-03.OZJ", tom(pecas["newui_menu02-03.OZJ"]), (160, 42), E)

    # Botões. Na captura, personagem e inventário estavam abertos e aparecem apertados, mais escuros: voltam ao brilho dos outros.
    # Os quatro estados saem do mesmo desenho: solto, dourado sob o mouse, apertado (mais fundo e escuro) e apertado sob o mouse.
    vistos = [novo.crop(caixa(489 + 30 * n, 0, 519 + 30 * n, 41)) for n in range(5)]
    brilho = [ImageStat.Stat(v.convert("L").crop((5 * E, 7 * E, 25 * E, 36 * E))).mean[0] for v in vistos]
    normal = (brilho[0] + brilho[3] + brilho[4]) / 3
    centro = Image.new("L", vistos[0].size)
    ImageDraw.Draw(centro).ellipse((5 * E, 8 * E, 26 * E, 35 * E), fill=255)
    centro = centro.filter(ImageFilter.GaussianBlur(6))
    for nome, visto, b in zip(BOTOES, vistos, brilho):
        solto = visto
        if nome.endswith(("Bt01.OZJ", "Bt02.OZJ")):
            miolo = Image.new("L", visto.size)
            ImageDraw.Draw(miolo).rectangle((5 * E, 7 * E, 25 * E, 36 * E), fill=255)
            solto = Image.composite(visto.point(lambda v, g=normal / b: min(255, round(v * g))), visto, miolo.filter(ImageFilter.GaussianBlur(4)))
        icone = ImageChops.multiply(centro, solto.convert("L").point(lambda v: min(255, max(0, (v - 62) * 5)))).filter(ImageFilter.GaussianBlur(1))
        ouro = Image.merge("RGB", [solto.convert("L").point(lambda v, k=k: min(255, round(v * k))) for k in (1.55, 1.12, .42)])
        aceso = Image.composite(ouro, solto.point(lambda v: min(255, round(v * 1.18))), icone)
        saida = Image.new("RGB", (30 * E, 164 * E))
        for k, i in enumerate((solto, aceso)):
            saida.paste(i, (0, k * 41 * E))
            fundo_escuro = i.point(lambda v: round(v * .58))
            miolo = fundo_escuro.crop((4 * E, 6 * E, 25 * E, 36 * E))
            fundo_escuro.paste(miolo, (4 * E + 3, 6 * E + 4))
            fundo_escuro.paste(i.crop((0, 0, 30 * E, 3 * E)), (0, 0))  # o filete dourado de cima não escurece
            saida.paste(fundo_escuro, (0, (k + 2) * 41 * E))
        gravar(f"Interface/{nome}", saida, (30, 164), E)

    # Mana: a pedra dele, menos a parte atrás do número. Vida e veneno: a mesma luz sobre as originais.
    mana, m = pecas["newui_menu_blue.OZJ"], Image.new("L", (45 * E, 39 * E), 255)
    ImageDraw.Draw(m).rectangle((0, 28 * E, 45 * E, 39 * E), fill=0)
    gravar("Interface/newui_menu_blue.OZJ", Image.composite(dele.crop(caixa(437, 3, 482, 42)), mana, m.filter(ImageFilter.GaussianBlur(6))), (45, 39), E)
    for nome in ("newui_menu_red.OZJ", "newui_menu_green.OZJ"):
        gravar(f"Interface/{nome}", pecas[nome].point(lambda v: round(255 * (v / 255) ** 1.18)), (45, 39), E)
    # Tubos: uma faixa limpa dele, esticada na altura toda.
    for nome, x, y0, y1 in (("newui_menu_SD.OZJ", 204, 9, 28), ("newui_menu_AG.OZJ", 420, 20, 29)):
        gravar(f"Interface/{nome}", dele.crop(caixa(x, y0, x + 16, y1)).resize((16 * E, 39 * E), Image.BICUBIC), (16, 39), E)


def janela_login() -> None:
    """Troca o "MU ONLINE" escrito na moldura do login. Parte da peça já ampliada por ampliar-telas.py."""
    arquivo = telas.PACOTE / "Interface/login_back.OZT"
    peca = Image.open(io.BytesIO(arquivo.read_bytes()[4:])).convert("RGBA")
    peca.paste(peca.crop((180, 54, 210, 92)).resize((240, 38), Image.BILINEAR), (200, 54))
    letra, sombra = ImageFont.truetype("C:/Windows/Fonts/palab.ttf", 27), Image.new("RGBA", peca.size)
    ImageDraw.Draw(sombra).text((329, 73), "MU FENRIR", font=letra, fill=(0, 0, 0, 255), anchor="mm")
    peca.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(2)))
    ImageDraw.Draw(peca).text((329, 72), "MU FENRIR", font=letra, fill=(214, 217, 222, 255), anchor="mm")
    telas.gravar("Interface/login_back.OZT", peca, (329, 245), 2)


BOTOES = [f"partCharge1/newui_menu_Bt0{n}.OZJ" for n in (5, 1, 2, 3, 4)]

if __name__ == "__main__":
    nomes = ["newui_menu01.OZJ", "newui_menu02.OZJ", "partCharge1/newui_menu03.OZJ", "newui_menu02-03.OZJ", "newui_menu_red.OZJ", "newui_menu_green.OZJ", "newui_menu_blue.OZJ", *BOTOES]
    prontas = ampliar({**{n: abrir(n) for n in nomes}, "abertura": Image.open(AQUI / "origem/abertura.png").convert("RGB")})
    abertura(prontas["abertura"])
    barra(prontas)
    janela_login()
    letreiros.tudo(telas)
