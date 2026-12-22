"""Palavras que fazem parte das imagens do jogo, refeitas em português e com letra nítida. Usado por adaptar-arte.py."""
import io

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

FONTES = "C:/Windows/Fonts/"
E = 4
# Arquivo: palavra e tipo de placa. "cinza" tem três estados (solto, sob o mouse, apertado); "unico" é um estado por arquivo.
BOTOES = {
    "b_connect.OZT": ("Entrar", "laranja"), "b_create.OZT": ("Criar", "laranja"), "b_delete.OZT": ("Excluir", "cinza4"),
    "loding_cancel_b_all.OZT": ("Cancelar", "cinza"), "newui_button_cancel.OZT": ("Cancelar", "cinza"),
    "message_close_b_all.OZT": ("Fechar", "cinza"), "newui_button_close.OZT": ("Fechar", "cinza"),
    "message_ok_b_all.OZT": ("OK", "cinza"), "newui_button_ok.OZT": ("OK", "cinza"), "newui_button_max.OZT": ("Máx.", "cinza"),
    "server_credit_b_all.OZT": ("Créditos", "cinza"), "server_menu_b_all.OZT": ("Menu", "cinza"), "movie_b_all.OZT": ("Vídeo", "cinza"),
    **{f"m_b_{p}{n}.OZT": (t, f"unico{n - 1}") for p, t in (("no", "Não"), ("ok", "OK"), ("yes", "Sim")) for n in (1, 2, 3)},
}
# Faixas de vitória e derrota: área da palavra em inglês, no tamanho original, e cores de cima para baixo.
FAIXAS = {
    "illusion_success.OZT": ((351, 115), (100, 39, 322, 80), "VITÓRIA", ("#fffbe0", "#f4e39a", "#8a6a1e")),
    "illusion_failure.OZT": ((351, 115), (100, 39, 322, 80), "DERROTA", ("#f4f0e4", "#b9b09a", "#4b463a")),
    "Success_kantru.OZT": ((372, 99), (95, 31, 318, 70), "VITÓRIA", ("#e0ffff", "#36dfe8", "#0b6f7c")),
    "Failure_kantru.OZT": ((372, 99), (95, 31, 318, 70), "DERROTA", ("#eefaff", "#9fc4cf", "#3b545c")),
    "icon_success.OZT": ((329, 94), (86, 27, 311, 65), "VITÓRIA", ("#ffeccd", "#e0a263", "#6b3a12")),
    "icon_failure.OZT": ((329, 94), (86, 27, 311, 65), "DERROTA", ("#e9dccb", "#a98d6c", "#46331f")),
    "icon_Rank_rank.OZT": ((110, 28), (0, 0, 110, 28), "POSTO", ("#ffeccd", "#d8924c", "#6b3a12")),
}


def placa(folha: Image.Image, linha: int) -> Image.Image:
    """Placa de 54 x 30 a partir do botão largo e vazio (108 x 30): cantos inteiros, só o meio encolhe."""
    q, canto = folha.crop((0, linha * 30 * E, 108 * E, (linha + 1) * 30 * E)), 13 * E
    p = Image.new("RGBA", (54 * E, 30 * E))
    p.paste(q.crop((canto, 0, 108 * E - canto, 30 * E)).resize((54 * E - 2 * canto, 30 * E), Image.LANCZOS), (canto, 0))
    p.paste(q.crop((0, 0, canto, 30 * E)), (0, 0))
    p.paste(q.crop((108 * E - canto, 0, 108 * E, 30 * E)), (54 * E - canto, 0))
    return p


def escrever(p: Image.Image, texto: str, cor: tuple[int, int, int]) -> Image.Image:
    corpo = 15 * E
    while (f := ImageFont.truetype(FONTES + "palab.ttf", corpo)).getlength(texto) > 43 * E:
        corpo -= 1
    camada = Image.new("RGBA", p.size)
    ImageDraw.Draw(camada).text((27 * E, 15.6 * E), texto, font=f, fill=(0, 0, 0, 255), anchor="mm", stroke_width=E // 2 + 1, stroke_fill=(0, 0, 0, 255))
    p.alpha_composite(camada.filter(ImageFilter.GaussianBlur(1.5)))
    ImageDraw.Draw(p).text((27 * E, 15.2 * E), texto, font=f, fill=(*cor, 255), anchor="mm")
    return p


def botoes(telas) -> None:
    larga = ler(telas, "op1_b_all.OZT").resize((108 * E, 120 * E), Image.LANCZOS)
    ouro, claro, fosco = (226, 190, 118), (255, 232, 176), (142, 122, 82)
    laranja = placa(larga, 3)
    tons = [laranja, Image.blend(laranja, Image.new("RGBA", laranja.size, "white"), .18), laranja.point(lambda v: v)]
    tons[1].putalpha(laranja.getchannel("A"))
    tons[2] = Image.merge("RGBA", [c.point(lambda v: round(v * .68)) for c in laranja.split()[:3]] + [laranja.getchannel("A")])
    for nome, (texto, tipo) in BOTOES.items():
        cinza = [(placa(larga, k), c) for k, c in enumerate((ouro, claro, fosco))]
        if tipo == "laranja":
            estados = [(t, c) for t, c in zip(tons, ((255, 246, 224), (255, 255, 255), (240, 214, 170)))] + [(placa(larga, 2), (120, 120, 120))]
        elif tipo.startswith("unico"):
            estados = [cinza[int(tipo[-1])]]
        else:
            estados = cinza + ([(placa(larga, 2), (110, 110, 110))] if tipo == "cinza4" else [])
        folha = Image.new("RGBA", (54 * E, 30 * E * len(estados)))
        for k, (p, cor) in enumerate(estados):
            folha.paste(escrever(p.copy(), texto, cor), (0, k * 30 * E))
        telas.gravar("Interface/" + nome, folha, (54, 30 * len(estados)), E)


def ler(telas, nome: str) -> Image.Image:
    return Image.open(io.BytesIO((telas.PACOTE / "Interface" / nome).read_bytes()[4:])).convert("RGBA")


def metal(tamanho: tuple[int, int], texto: str, cores: tuple[str, str, str], ocupa: float = .96) -> Image.Image:
    """Palavra em itálico com degradê de metal, contorno preto e brilho no alto."""
    l, a = tamanho
    corpo = a * 2
    while True:
        f = ImageFont.truetype(FONTES + "palabi.ttf", corpo)
        x0, y0, x1, y1 = f.getbbox(texto, stroke_width=3)
        if x1 - x0 <= l * ocupa and y1 - y0 <= a * ocupa:
            break
        corpo -= 1
    pos = ((l - (x1 - x0)) // 2 - x0, (a - (y1 - y0)) // 2 - y0)
    m = Image.new("L", tamanho)
    ImageDraw.Draw(m).text(pos, texto, font=f, fill=255)
    c1, c2, c3 = (Image.new("RGB", tamanho, c) for c in cores)
    g = Image.linear_gradient("L").resize(tamanho)
    degrade = Image.composite(c3, Image.composite(c2, c1, g.point(lambda v: min(255, v * 2))), g.point(lambda v: max(0, v * 2 - 255)))
    saida = Image.new("RGBA", tamanho)
    ImageDraw.Draw(saida).text(pos, texto, font=f, fill=(0, 0, 0, 255), stroke_width=3, stroke_fill=(0, 0, 0, 255))
    saida.paste(degrade, (0, 0), m)
    brilho = ImageChops.subtract(m, ImageChops.offset(m, 0, 2)).point(lambda v: v // 2)
    saida.paste(Image.new("RGB", tamanho, "white"), (0, 0), brilho)
    return saida


def esticar(texto: str, cores: tuple[str, str, str], l: int, a: int, sobe: int) -> Image.Image:
    grande = metal((l * 3, (a + sobe) * 2), texto, cores, 1)
    return grande.crop(grande.getbbox()).resize((l, a + sobe), Image.LANCZOS)


def faixas(telas) -> None:
    for nome, (original, caixa, texto, cores) in FAIXAS.items():
        i, c = ler(telas, nome), tuple(v * 2 for v in caixa)
        i.paste((0, 0, 0, 0), c)
        l, a = c[2] - c[0], c[3] - c[1]
        # A palavra ocupa a caixa toda, para cobrir o recorte; o acento passa por cima dela.
        f = ImageFont.truetype(FONTES + "palabi.ttf", 100)
        base, total = f.getbbox(texto.replace("Ó", "O"), stroke_width=5), f.getbbox(texto, stroke_width=5)
        sobe = min(c[1], round((base[1] - total[1]) * a / (base[3] - base[1])))
        i.alpha_composite(esticar(texto, cores, l, a, sobe), (c[0], c[1] - sobe))
        telas.gravar("Interface/" + nome, i, original, 2)
    i = ler(telas, "m_main_rank.OZT")
    i.paste(i.crop((90, 200, 410, 250)), (90, 54))
    i.alpha_composite(metal((280, 44), "LISTA DE HERÓIS", ("#ffeccd", "#d8924c", "#6b3a12")), (112, 58))
    telas.gravar("Interface/m_main_rank.OZT", i, (252, 329), 2)


def tudo(telas) -> None:
    botoes(telas)
    faixas(telas)
