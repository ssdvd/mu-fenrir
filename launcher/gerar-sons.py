"""Empacota cliente/sons (fora do git) em partes de menos de 50 MB, o aviso do GitHub. Uso: python launcher/gerar-sons.py

Só precisa rodar de novo se os sons mudarem. A saída é sempre igual para os mesmos arquivos.
"""
import gzip
import tarfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ORIGEM, DESTINO, PARTES = RAIZ / "cliente/sons", RAIZ / "publico/site/app/estatico/atualizacao", 4

arquivos = sorted((a for a in ORIGEM.rglob("*") if a.is_file()), key=lambda a: (-a.stat().st_size, a.as_posix()))
partes = [arquivos[n::PARTES] for n in range(PARTES)]
for n, parte in enumerate(partes, 1):
    saida = DESTINO / f"sons-{n}.tar.gz"
    with saida.open("wb") as bruto, gzip.GzipFile("", "wb", 9, bruto, 0) as compactado, tarfile.open(fileobj=compactado, mode="w") as tar:
        for a in sorted(parte):
            info = tarfile.TarInfo(a.relative_to(ORIGEM).as_posix())
            info.size, info.mode = a.stat().st_size, 0o644
            with a.open("rb") as f:
                tar.addfile(info, f)
    print(f"{saida.name}: {saida.stat().st_size / 1e6:.1f} MB, {len(parte)} arquivos")
    assert saida.stat().st_size < 50e6
