"""Leva todas as telas originais do jogo para o estilo da barra que o David fez no Gemini: nítidas, lisas e com mais contraste.

Uso: python docs/design/ampliar-telas.py <pasta do realesrgan-ncnn-vulkan> <parte> <partes>
As partes dividem a lista, para rodar em etapas curtas. Rode adaptar-arte.py depois: a barra e a abertura são dele.
"""
import importlib.util
import io
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter

AQUI = Path(__file__).parent
RAIZ = AQUI.parents[1]
ORIGINAIS = RAIZ / "cliente/jogo/Data/Interface"
PROGRAMA = Path(sys.argv[1])
BORDA, ESCALA = 8, 2
# Arte própria (abertura, carregamento), peças que o jogo escreve em cima e o tema antigo 0.97.
FORA = re.compile(r"^(classic/|lo_|new_lo_|lsbg|cr_mu|guild\.)", re.I)
# Letras e números desenhados: ampliar sem mudar o contraste.
SEM_TOM = re.compile(r"font|number|icon|skill|minimap|flag|npc|banner", re.I)

spec = importlib.util.spec_from_file_location("gerar_telas", AQUI / "gerar-telas.py")
telas = importlib.util.module_from_spec(spec)
spec.loader.exec_module(telas)


def abrir(f: Path) -> Image.Image:
    return Image.open(io.BytesIO(f.read_bytes()[24 if f.suffix.lower() == ".ozj" else 4:]))


def sem_halo(cor: Image.Image, alfa: Image.Image) -> Image.Image:
    """Espalha a cor visível para a parte transparente; senão o preto escondido vira contorno."""
    m = alfa.point(lambda v: 255 if v > 24 else 0)
    saida = cor
    for raio in (12, 6, 3, 1.5):  # do mais espalhado ao mais próximo
        peso = m.filter(ImageFilter.GaussianBlur(raio))
        borrada = Image.composite(cor, Image.new("RGB", cor.size), m).filter(ImageFilter.GaussianBlur(raio))
        dados = [tuple(min(255, c * 255 // p) for c in b) if p > 3 else s for b, p, s in zip(borrada.get_flattened_data(), peso.get_flattened_data(), saida.get_flattened_data())]
        camada = Image.new("RGB", cor.size)
        camada.putdata(dados)
        saida = camada
    return Image.composite(cor, saida, m)


def estilo(i: Image.Image) -> Image.Image:
    """Curva medida entre a barra original e a do Gemini: fundo mais escuro, metal mais claro. Cor viva quase não muda."""
    curva = i.point(lambda v: round(255 * ((v / 255) ** 1.22 if v < 96 else (v / 255) ** 1.22 + (v - 96) / 159 * .075)) if v < 250 else v)
    return curva.filter(ImageFilter.UnsharpMask(1.2, 45, 2))


def main() -> None:
    parte, partes = int(sys.argv[2]), int(sys.argv[3])
    todos = sorted(f for f in ORIGINAIS.rglob("*") if f.suffix.lower() in (".ozj", ".ozt") and not FORA.match(f.relative_to(ORIGINAIS).as_posix()))
    meus = todos[parte::partes]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as pasta:
        ent, sai = Path(pasta, "e"), Path(pasta, "s")
        ent.mkdir(), sai.mkdir()
        alfas = {}
        for n, f in enumerate(meus):
            i = abrir(f)
            if max(i.size) > 1024 or min(i.size) < 2:
                continue
            alfa = i.convert("RGBA").getchannel("A") if i.mode in ("RGBA", "LA", "P") else None
            cor = i.convert("RGB")
            if alfa and alfa.getextrema()[0] < 25:
                cor = sem_halo(cor, alfa)
            q = Image.new("RGB", (cor.width + 2 * BORDA, cor.height + 2 * BORDA))
            q.paste(cor.crop((0, 0, cor.width, 1)).resize((cor.width, BORDA)), (BORDA, 0))
            q.paste(cor.crop((0, cor.height - 1, cor.width, cor.height)).resize((cor.width, BORDA)), (BORDA, BORDA + cor.height))
            q.paste(cor, (BORDA, BORDA))
            q.paste(q.crop((BORDA, 0, BORDA + 1, q.height)).resize((BORDA, q.height)), (0, 0))
            q.paste(q.crop((BORDA + cor.width - 1, 0, BORDA + cor.width, q.height)).resize((BORDA, q.height)), (BORDA + cor.width, 0))
            q.save(ent / f"{n}.png")
            alfas[n] = (f, i.size, alfa)
        subprocess.run([str(PROGRAMA / "realesrgan-ncnn-vulkan.exe"), "-i", str(ent), "-o", str(sai), "-n", "realesrgan-x4plus", "-f", "png"],
                       check=True, capture_output=True, cwd=PROGRAMA)
        for n, (f, (l, a), alfa) in alfas.items():
            o = Image.open(sai / f"{n}.png").convert("RGB").crop((BORDA * 4, BORDA * 4, (BORDA + l) * 4, (BORDA + a) * 4)).resize((l * ESCALA, a * ESCALA), Image.LANCZOS)
            nome = f.relative_to(ORIGINAIS).as_posix()
            # Devolve um pouco do grão da pedra, que o ampliador alisa.
            antes = abrir(f).convert("RGB").resize(o.size, Image.BICUBIC)
            if not SEM_TOM.search(nome):
                o = estilo(Image.blend(o, antes, .18))
            o = o.convert("RGBA")
            if alfa:
                o.putalpha(alfa.resize(o.size, Image.BICUBIC))
            telas.gravar("Interface/" + nome[:-4] + nome[-4:].upper(), o, (l, a), ESCALA)
    print(f"parte {parte + 1}/{partes}: {len(alfas)} de {len(todos)} arquivos")


main()
