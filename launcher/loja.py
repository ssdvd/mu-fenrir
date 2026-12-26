"""Loja do jogo: um arquivo só (textos/loja.json) vira o catálogo que o cliente lê e o que o servidor cobra e entrega.

Uso: python launcher/loja.py    refaz publico/backup/loja.sql. O lado do cliente entra no pacote pelo gerar-pacote.py.

Mudou preço, item ou texto? Suba o último número de "versao" no loja.json, rode este script e o gerar-pacote.py. O servidor só troca o
catálogo quando a versão muda, e o cliente abre a pasta da versão que o servidor manda.
"""
import json
import re
from pathlib import Path

AQUI = Path(__file__).parent
SQL = AQUI.parent / "publico/backup/loja.sql"
SITE = "https://mufenrironline.com.br/#doar"
# Número no servidor e no cliente. "C" são as Fenrir Coins, no lugar da W Coin (C): quem cobra é o Loja.cs.
MOEDAS = {"C": (0, 508), "G": (2, 0)}
GUARDADOS = 9000  # pacote fora da venda com os produtos que saíram das abas: quem comprou e ainda não usou precisa deles para receber
QUANTIDADES = 8000  # primeira opção dos itens com "ate" no loja.json: 200 números por item, e o número é 8000 + 200 * item + quantidade

# Onde o jogo desenha cada ícone, medido nos modelos 3D: âncora (x, y), deslocamento (x, y), escala e centro do modelo (x, y).
# Os números saem de Data/Items/Models e do contorno do modelo; o jogo encosta cada item na base da caixa, e aqui ele volta ao meio.
MODELOS = {
    "13-43": (.5, .7, .005, -.027, .0021, 0, 25.2), "13-44": (.5, .7, .005, -.03, .0021, 0, 25.7), "13-46": (.5, .7, 0, -.04, .0018, 0, 36.1),
    "13-47": (.5, .7, 0, -.04, .0018, 0, 36.1), "13-54": (.5, .7, 0, -.02, .004, .1, 16.4), "13-55": (.5, .7, 0, -.02, .004, .1, 16.4),
    "13-56": (.5, .7, 0, -.02, .004, .1, 16.4), "13-57": (.5, .7, 0, -.02, .004, .1, 16.4), "13-58": (.5, .7, 0, -.02, .004, .1, 16.4),
    "13-62": (.5, .7, .01, -.03, .002, 0, 26.5), "13-63": (.5, .7, .01, .082, .002, -.9, -36.6), "13-64": (.5, .7, 0, -.05, .0005, 23.8, 156),
    "13-65": (.5, .7, 0, -.02, .0016, 8.6, 42.2), "13-76": (.5, .7, 0, -.02, .0026, 0, 21.6), "13-80": (.5, .7, 0, -.05, .002, 9.5, 23.7),
    "13-93": (.5, .7, .005, 0, .002, 0, 28.6), "13-94": (.5, .7, .005, 0, .0021, 0, 26.1), "13-104": (.5, .7, .01, -.03, .0025, .1, 27),
    "13-105": (.5, .7, .01, -.03, .002, 0, 37.6), "13-106": (.5, .7, .01, -.05, .0015, -14.3, 64.9), "13-121": (.5, .7, 0, -.04, .0018, 0, 36.1), "13-122": (.5, .7, .01, -.035, .0033, -2, 16.6),
    "13-123": (.5, .7, 0, -.05, .0009, 5.2, 84.9), "13-124": (.5, .7, 0, -.04, .0018, 0, 49.8), "14-11": (.5, .95, 0, 0, .0035, .3, 13.6), "14-70": (.5, .95, .01, 0, .0028, 0, 25.2),
    "14-71": (.5, .95, .01, 0, .0028, 0, 25.2), "14-72": (.5, .95, 0, .08, .0025, 0, .1), "14-73": (.5, .95, 0, .08, .0025, 0, .1),
    "14-74": (.5, .95, 0, .08, .0025, 0, .1), "14-75": (.5, .95, 0, .08, .0025, 0, .1), "14-76": (.5, .95, 0, .08, .0025, 0, .1),
    "14-77": (.5, .95, 0, .08, .0025, 0, .1), "14-85": (.5, .95, 0, -.01, .0044, .1, 26.4), "14-86": (.5, .95, 0, .01, .0031, .6, 12.1),
    "14-87": (.5, .95, 0, .01, .0061, 0, 7.9), "14-97": (.5, .95, 0, .09, .003, 0, .1), "14-98": (.5, .95, 0, .09, .003, 0, .1),
    "14-120": (.5, .95, .01, .05, .0035, 0, 0), "14-133": (.5, .95, .01, 0, .003, 0, 26.3), "14-162": (.5, .5, 0, 0, .006, 0, 17.9),
    "14-144": (.5, .95, 0, 0, .0035, 0, 16.3), "14-163": (.5, .5, 0, 0, .003, 0, 0), "14-169": (.5, .7, .002, -.04, .0028, 0, 24.5), "12-30": (.55, .8, 0, 0, .004, 0, 12.6),
    "12-31": (.55, .8, 0, 0, .004, .1, 11.1), "12-136": (.55, .82, 0, -.025, .0035, -.4, 15.1), "12-140": (.55, .82, 0, 0, .005, 0, 10.4),
    "12-141": (.55, .82, 0, .025, .002, 0, 1),
}
# Uma unidade do mundo em pixels de referência da tela. A vitrine usa uma lente própria, então nela o ícone sai menor que nas janelas.
VITRINE, JANELA = 116, 200


def ler() -> dict:
    return json.loads((AQUI / "textos/loja.json").read_text(encoding="utf-8"))


def montar() -> tuple[dict, list[dict], dict[str, dict]]:
    """Devolve o loja.json, os pacotes na ordem da tela e os produtos. Um produto vale em várias abas; o número dele não pode mudar.

    O número sai da posição em "itens": item novo entra sempre no fim, ou quem comprou e ainda não usou perde o que comprou.
    """
    loja, pacotes, produtos = ler(), [], {}
    for n, (chave, item) in enumerate(loja["itens"].items()):
        antigo = item.get("antigo")
        texto = loja["textos"].get(item["texto"], item["texto"])
        if texto.startswith("@como:"):  # o mesmo item em outra moeda; o preço do kit separado muda junto
            outro = loja["itens"][texto[6:]]
            texto, vezes = outro["texto"], item["opcoes"][0][0] // outro["opcoes"][0][0]
            texto = re.sub(r"(Separados, custam )(\d+)", lambda m: m[1] + f"{int(m[2]) * vezes:,}".replace(",", "."), texto)
        assert "@" not in item["nome"] + texto and "|" not in texto, chave
        opcoes = [{"preco": o[0], "dias": o[1] if len(o) > 1 else 0, "qtd": o[2] if len(o) > 2 else 1,
                   "seq": antigo[1] if antigo else 3000 + 10 * n + i} for i, o in enumerate(item["opcoes"])]
        # Prazos que saíram da venda: quem comprou e ainda não usou precisa deles. O número continua depois do das opções à venda.
        guardadas = [{"preco": o[0], "dias": o[1], "qtd": 1, "seq": 3000 + 10 * n + len(opcoes) + i} for i, o in enumerate(item.get("guardadas", []))]
        assert (not antigo or len(opcoes) == 1) and len(opcoes) <= 3, "a janela mostra três opções sem rolar"
        if "ate" in item:  # quantidade à escolha: uma opção por quantidade, e a tela (telas) escolhe pelo número digitado
            faixa, um = QUANTIDADES + 200 * sum("ate" in x for x in list(loja["itens"].values())[:n]), opcoes[0]
            assert item["ate"] <= 199 and faixa + 199 < 10000
            opcoes += [{"preco": um["preco"] * q, "dias": 0, "qtd": q, "seq": faixa + q} for q in range(2, item["ate"] + 1)]
        produtos[chave] = {**item, "texto": texto, "opcoes": opcoes, "guardadas": guardadas, "seq": antigo[0] if antigo else 3000 + n, "nivel": item.get("nivel", 0)}
    for a, aba in enumerate(loja["abas"]):
        ordem = 0
        for c, (nome, chaves) in enumerate(loja["categorias"][aba["usa"]].items()):
            for i, chave in enumerate(chaves):
                pacotes.append({"aba": a, "categoria": 100 + 10 * a + c, "nome_categoria": nome, "lugar": i + 1, "seq": aba["serie"] + ordem, "chave": chave,
                                "presente": aba["presente"] and chave not in loja["sem-presente"]})
                ordem += 1
    return loja, pacotes, produtos


# ---------- cliente ----------
def arquivos() -> dict[str, bytes]:
    loja, pacotes, produtos = montar()
    categorias, linhas, itens = [], [], []
    for a, aba in enumerate(loja["abas"]):
        categorias.append([10 + a, aba["nome"], 200, 201, 10 + a, a + 1, 1])
        for c, nome in enumerate(loja["categorias"][aba["usa"]]):
            categorias.append([100 + 10 * a + c, nome, 200, 201, 10 + a, c + 1, 0])
    for p in pacotes:
        aba, x = loja["abas"][p["aba"]], produtos[p["chave"]]
        codigo = x["item"][0] * 512 + x["item"][1]
        precos = "".join(f"{o['seq']}|" for o in reversed(x["opcoes"]))  # o jogo marca a última: que seja a mais barata
        linhas.append([p["categoria"], p["lugar"], p["seq"], x["nome"], 170, x["opcoes"][0]["preco"], x["texto"], "", 182, 184 if p["presente"] else 185,
                       "20260101000000", "20991231000000", 177, 1, aba["unidade"], aba["unidade"], 181, 200, 0, f"{x['seq']}|", codigo, 2, len(x["opcoes"]), precos,
                       0, MOEDAS[aba["moeda"]][1], 669])
    for x in produtos.values():
        codigo = x["item"][0] * 512 + x["item"][1]
        for o in x["opcoes"] + x["guardadas"]:
            propriedades = [("Prazo", o["dias"] * 86400, "s", 10, 140, 386)] if o["dias"] else []
            propriedades.append(("Quantidade", o["qtd"], "un.", 7, 138, 680))
            # A escolha do prazo só mostra o nome do produto.
            prazo = f", {o['dias']} dia{'s' * (o['dias'] > 1)}" if o["dias"] else f", {o['qtd']} un." if "ate" in x or len(x["opcoes"]) > 1 else ""
            for nome, valor, unidade, numero, tipo, medida in propriedades:
                itens.append([x["seq"], x["nome"] + prazo, nome, valor, unidade, o["preco"], o["seq"], 142, 145, 1, 144, 673, 518, codigo, numero, tipo, medida])
    conferir_larguras()
    pasta = "Data/InGameShopScript/{}.{}.{:03d}/".format(*loja["versao"])
    saida = {}
    for nome, campos in (("IBSCategory", categorias), ("IBSPackage", linhas), ("IBSProduct", itens)):
        textos = ["@".join(map(str, linha)) for linha in campos]
        assert max(len(t.encode()) for t in textos) < 1000, "o cliente lê no máximo 1.023 bytes por linha"
        saida[f"{pasta}{nome}.txt"] = ("\ufeff" + "\r\n".join(textos) + "\r\n").encode()
    # O jogo só abre o endereço se a imagem do banner existir. A tela não a mostra: quem clica é o botão Recarregar.
    banner = "Data/InGameShopBanner/{}.{}.{:03d}/".format(583, *loja["versao"][1:])
    saida[banner + "IBSBanner.txt"] = f"1@Doar@https://mufenrironline.com.br/doar.jpg@1@66@20260101@20991231@{SITE}".encode("ascii")
    saida[banner + "doar.jpg"] = (AQUI / "textos/loja-banner.jpg").read_bytes()
    return saida


def lugar(item: list[int], lente: int, x: int, y: int, largura: int, altura: int) -> tuple[float, float]:
    """Canto da caixa em que o jogo deve desenhar para o ícone cair no meio da caixa original."""
    ax, ay, dx, dy, escala, cx, cy = MODELOS[f"{item[0]}-{item[1]}"]
    return round(x - (ax - .5) * largura - lente * (dx + escala * cx), 1), round(y - (ay - .5) * altura + lente * (dy + escala * cy), 1)


def centralizar(nome: str, lente: int, caixa: tuple[int, int, int, int]) -> str:
    """Atributos da tela que movem a caixa do ícone conforme o item. A tela só conhece o item pelo nome."""
    lugares: dict[tuple[float, float], list[str]] = {}
    for x in montar()[2].values():
        assert not set(x["nome"]) & set("'\"<&")
        lugares.setdefault(lugar(x["item"], lente, *caixa), []).append(x["nome"])
    atributos = ""
    for i, lado in enumerate(("left", "top")):
        casos = "".join(" || ".join(f"{nome} == '{n}'" for n in dict.fromkeys(nomes)) + f" ? '{p[i]}px' : " for p, nomes in lugares.items())
        atributos += f' data-style-{lado}="{casos}\'{caixa[i]}px\'"'
    return atributos


def telas() -> dict[str, list[tuple[str, str]]]:
    """Mudanças nas telas da loja, sem quebra de linha: as receitas do launcher trocam linha por linha."""
    loja, pacotes, produtos = montar()
    explica = ""
    for linha in range(5):
        casos = "".join(f"zones[{a}].selected ? '{aba['explica'][linha]}' : " for a, aba in enumerate(loja["abas"]))
        explica += (f"""<span class="sharp-text loja-linha loja-linha-{linha}" data-style-font-size="text_px + 'px'">"""
                    f"{{{{zones.size == {len(loja['abas'])} ? ({casos}'') : ''}}}}</span>")
    enviar = " || ".join(f"name == '{produtos[c]['nome']}'" for c in loja["categorias"]["enviar"]["Valores"])
    aba_enviar = next(a for a, aba in enumerate(loja["abas"]) if aba["usa"] == "enviar")
    trocar, depurar = (f"zones.size == {len(loja['abas'])} && zones[{a}].selected" for a in (aba_enviar, len(loja["abas"]) - 1)), ('<div class="igs-debug">', '<div class="igs-debug" style="display: none;">')
    enviando, convertendo = trocar
    preco = ('<span id="igs_price" class="sharp-text sharp-right" data-style-font-size="text_px + \'px\'">', '<span id="igs_price" class="sharp-text sharp-right" data-style-font-size="text_px * 0.85 + \'px\'">')
    ligado = 'data-class-disabled="!b.enabled"'
    return {
        "in_game_shop.rml": [
            ('<div class="igs-package-item"></div>', f'<div class="igs-package-item"{centralizar("p.name", VITRINE, (102, 51, 108, 58))}></div>'),
            ("{{buy_label}}", f"{{{{{enviando} ? 'Enviar' : {convertendo} ? 'Trocar' : buy_label}}}}".replace("&&", "&amp;&amp;")),
            ('data-event-click="igs_gift"', f'data-event-click="igs_zone({aba_enviar})"'),
            ('data-event-click="igs_charge"', 'data-event-click="igs_banner"'),
            ('<img id="igs_banner" data-if="banner_src != \'\'"', f'<div id="loja_explica">{explica}</div><img id="igs_banner" data-if="false"'),
            # O desenho do fundo traz três bolinhas de saldo; a de baixo fica coberta.
            ('<div class="igs-wallet-row"', '<div id="loja_tampa"></div><div class="igs-wallet-row"'),
            # Eram três saldos; o do meio, a W Coin (P), saiu.
            ('<div class="igs-wallet-row" data-for="w : wallet">', '<div class="igs-wallet-row" data-for="w, i : wallet" data-if="i != 1">'),
            ('<div id="igs_versions" data-if="script_version != \'\'">', '<div id="igs_versions" data-if="false">'),
        ],
        "themes/legacy/in_game_shop.rcss": [
            ("/* The storage and gift tabs:", "#loja_tampa { position: absolute; left: 487px; top: 28.5px; width: 8px; height: 9px; background-color: #161817; } #loja_explica { position: absolute; left: 487px; top: 134px; width: 146px; height: 62px; pointer-events: none; } "
             ".loja-linha { left: 0; color: #d9cfc0; } .loja-linha-0 { top: 0; color: #ffeea1; font-weight: bold; } "
             + " ".join(f".loja-linha-{n} {{ top: {2 + 11 * n}px; }}" for n in range(1, 5)) + " /* The storage and gift tabs:"),
            (".igs-cell-name   { left: 0; width: 74.809%; }", ".igs-cell-name { left: 0; width: 74.809%; overflow: hidden; }"),
        ],
        "igs_buy_package.rml": [
            depurar, preco,
            ('<div id="igs_item_box"></div>', f'<div id="igs_item_box"{centralizar("name", JANELA, (50, 34, 96, 60))}></div>'),
            # Enviar só vale como presente: nesses pacotes o Comprar fica apagado.
            (ligado, f'data-class-disabled="!b.enabled || (i == 0 &amp;&amp; ({enviar}))"'),
        ],
        "igs_send_gift.rml": [depurar],
        "igs_buy_select.rml": [depurar, preco, *quantidade(produtos), ('<div id="igs_item_box"></div>', f'<div id="igs_item_box"{centralizar("name", JANELA, (60, 33, 96, 60))}></div>')],
    }


def quantidade(produtos: dict[str, dict]) -> list[tuple[str, str]]:
    """Itens com "ate": no lugar da lista de opções, um campo para digitar quantos comprar. Cada quantidade é uma opção do catálogo, da maior
    para a menor, então a de número q é a linha total - q. O campo mostra a que está marcada, procurando linha por linha: o preço não serve,
    porque o jogo o escreve com vírgula (10,000) e a tela leria 10. Estilo em quantidade.rcss.
    """
    e = lambda x: x.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")  # noqa: E731
    muitas, digitado = "options.size > 3", "(ev.value * 1)"
    totais = {x["ate"] for x in produtos.values() if "ate" in x}
    assert len(totais) == 1, "a tela conta com o mesmo máximo em todos os itens"
    total = totais.pop()
    marcada = "options.size != %d ? '' : " % total + "".join(f"options[{i}].selected ? '{total - i}' : " for i in range(total)) + "''"
    escolher = f"{digitado} > options.size ? 0 : {digitado} < 1 ? -1 : options.size - {digitado}"
    atalhos = "".join(f"""<div class="qt-botao qt-{i}" data-event-click="igs_select_option({linha})"><span class="sharp-text sharp-centre sharp-middle">{nome}</span></div>"""
                      for i, (nome, linha) in enumerate((("1", "options.size - 1"), ("10", "options.size - 10"), ("64", "options.size - 64"), ("Máx.", "0"))))
    quadro = (f"""<div class="qt-quadro" data-if="{e(muitas)}"><span class="sharp-text qt-titulo">Quantas você quer?</span><div class="qt-caixa"></div>"""
              f"""<input type="text" class="text-field sharp-text qt-campo" maxlength="3" data-attr-value="{marcada}" """
              f"""data-event-change="igs_select_option({e(escolher)})"/>{atalhos}"""
              """<span class="sharp-text qt-limite">De 1 a {{options.size}} por compra.</span></div>""")
    return [("text_px * 0.85 + 'px'", f"text_px * ({e(muitas)} ? 0.72 : 0.85) + 'px'"),  # seis algarismos sem encostar no desenho da moeda
            ('href="igs_buy_select.rcss"/>', 'href="igs_buy_select.rcss"/><link type="text/rcss" href="quantidade.rcss"/>'),
            ('<div id="igs_option_list" class="scroll-pane igs-pane counter-scaled"', f'{quadro}<div id="igs_option_list" class="scroll-pane igs-pane counter-scaled" data-class-qt-some="{e(muitas)}"')]


def conferir_larguras() -> None:
    """Barra texto maior que a caixa na menor janela do jogo (1280 x 720), em que a letra é maior em relação à tela. Só onde há a fonte (Windows)."""
    fontes = Path("C:/Windows/Fonts")
    if not (fontes / "pala.ttf").exists():
        return
    from PIL import ImageFont
    normal, negrito = (ImageFont.truetype(str(fontes / f), 15) for f in ("pala.ttf", "palab.ttf"))
    loja, _, produtos = montar()
    textos = [(x["nome"], normal, 156) for x in produtos.values()]
    textos += [(f"{x['nome']}, {o['dias']} dias", negrito, 218) for x in produtos.values() for o in x["opcoes"] if o["dias"]]
    textos += [(aba["nome"], negrito, 96) for aba in loja["abas"]] + [(c, negrito, 94) for lista in loja["categorias"].values() for c in lista]
    textos += [(linha, negrito if n == 0 else normal, 214) for aba in loja["abas"] for n, linha in enumerate(aba["explica"])]
    grandes = [f"{t!r}: {f.getlength(t):.0f} de {cabe}" for t, f, cabe in textos if f.getlength(t) > cabe]
    for x in produtos.values():  # na janela com prazos a descrição tem lugar para cinco linhas
        if len(x["opcoes"]) > 1:
            linhas = 0
            for trecho in x["texto"].split("#"):
                atual, linhas = "", linhas + 1
                for palavra in trecho.split():
                    if normal.getlength(f"{atual} {palavra}") > 232:
                        atual, linhas = "", linhas + 1
                    atual = f"{atual} {palavra}".strip()
            if linhas > 5:
                grandes.append(f"descrição de {x['nome']}: {linhas} linhas")
    assert not grandes, "não cabe na caixa: " + "; ".join(grandes)


# ---------- servidor ----------
def sql() -> str:
    loja, pacotes, produtos = montar()
    aspas = lambda t: "'" + t.replace("'", "''") + "'"  # noqa: E731
    linhas_p = [f"  ({p['seq']}, {aspas(produtos[p['chave']]['nome'])}, {MOEDAS[loja['abas'][p['aba']]['moeda']][0]}, {str(p['presente']).lower()})" for p in pacotes]
    linhas_i = []
    for p in pacotes:
        x = produtos[p["chave"]]
        for o in x["opcoes"]:
            linhas_i.append(f"  ({p['seq']}, {x['seq']}, {o['seq']}, {o['preco']}, {x['item'][0]}, {x['item'][1]}, {x['nivel']}, {o['qtd']}, {o['dias']})")
    linhas_p.append(f"  ({GUARDADOS}, 'Fora da venda', 0, false)")
    a_venda = {p["chave"] for p in pacotes}
    for chave, x in produtos.items():
        linhas_i += [f"  ({GUARDADOS}, {x['seq']}, {o['seq']}, {o['preco']}, {x['item'][0]}, {x['item'][1]}, {x['nivel']}, {o['qtd']}, {o['dias']})"
                     for o in x["guardadas"] + ([] if chave in a_venda else x["opcoes"])]
    linhas_i.sort(key=lambda linha: [int(n) for n in linha.strip(" ()").split(", ")])
    novos = {tuple(x["item"]): x["nome"] for x in reversed(produtos.values()) if x["item"][0] in (13, 14)}  # em kit e avulso, o nome é o do avulso, que vem antes
    novos[14, 120] = "Moeda da loja"
    linhas_n = [f"  ({g}, {n}, {aspas(nome)}, {255 if (g, n) in ((14, 70), (14, 71), (14, 133)) else 1})" for (g, n), nome in sorted(novos.items())]
    modelo = (AQUI / "loja.modelo.sql").read_text(encoding="utf-8")
    zona, ano, numero = loja["versao"]
    for marca, valor in {"@ZONA@": zona, "@ANO@": ano, "@NUMERO@": numero, "@ITENS@": ",\n".join(linhas_n), "@PACOTES@": ",\n".join(linhas_p),
                         "@PRODUTOS@": ",\n".join(linhas_i)}.items():
        modelo = modelo.replace(marca, str(valor))
    return modelo


if __name__ == "__main__":
    SQL.write_text(sql(), encoding="utf-8", newline="\n")
    _, pacotes, produtos = montar()
    print(f"{SQL.name}: {len(pacotes)} pacotes de {len(produtos)} itens")
