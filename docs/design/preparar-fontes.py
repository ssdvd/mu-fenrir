"""Recorta as fontes OFL do google/fonts para o português e troca os algarismos antigos pelos alinhados.

Precisa de fonttools e brotli. Uso: python docs/design/preparar-fontes.py <pasta com os .ttf> publico/site/app/estatico/fontes
"""
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ORIGEM, DESTINO = Path(sys.argv[1]), Path(sys.argv[2])
LETRAS = [*range(0x20, 0x7F), *range(0xA0, 0x100), 0x152, 0x153, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022, 0x2026]


def preparar(arquivo, saida, peso=None):
    fonte = TTFont(ORIGEM / arquivo)
    if peso:
        fonte = instancer.instantiateVariableFont(fonte, {"wght": peso})
    gsub = fonte["GSUB"].table
    alinhados = {}
    for r in gsub.FeatureList.FeatureRecord:
        if r.FeatureTag == "lnum":
            for i in r.Feature.LookupListIndex:
                for sub in gsub.LookupList.Lookup[i].SubTable:
                    alinhados.update(getattr(getattr(sub, "ExtSubTable", sub), "mapping", {}))
    for tabela in fonte["cmap"].tables:
        if tabela.isUnicode():
            for n in range(0x30, 0x3A):
                tabela.cmap[n] = alinhados.get(tabela.cmap[n], tabela.cmap[n])  # tabelas podem dividir o mesmo mapa
    opcoes = subset.Options(flavor="woff2", layout_features=["kern", "liga", "tnum", "ccmp", "mark"])
    recorte = subset.Subsetter(opcoes)
    recorte.populate(unicodes=LETRAS)
    recorte.subset(fonte)
    subset.save_font(fonte, DESTINO / saida, opcoes)


preparar("GrenzeGotisch[wght].ttf", "grenze-gotisch-600.woff2", 600)
preparar("AlegreyaSans-Regular.ttf", "alegreya-sans-400.woff2")
preparar("AlegreyaSans-Bold.ttf", "alegreya-sans-700.woff2")
