"""Monta o cliente da prova. Uso: montar.py <jogo pronto> <destino> <código do MuMain 1.51.0> <ip do servidor>

Os arquivos que não mudam são ligações para os do jogo pronto e não ocupam espaço. Os que mudam são criados de novo, nunca escritos
por cima da ligação: o jogo de origem fica como está.
"""
import base64
import json
import os
import runpy
import sys
import tarfile
from pathlib import Path

raiz = Path(__file__).resolve().parents[2]
origem, destino, mumain, ip = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve(), sys.argv[4]
parcial = destino.with_name("jogo.parcial")
sys.path.insert(0, str(raiz / "launcher"))
sys.argv = ["gerar-pacote.py", str(mumain)]
antes = (raiz / "publico/site/app/estatico/atualizacao/fenrir.tar.gz").read_bytes()
try:
    pacote = runpy.run_path(str(raiz / "launcher/gerar-pacote.py"))
    with tarfile.open(pacote["SAIDA"]) as t:
        novos = {m.name: t.extractfile(m).read() for m in t if m.isfile() and m.name != "fenrir/receitas.json"}
    novos |= pacote["receitas"](mumain)[1]
finally:
    (raiz / "publico/site/app/estatico/atualizacao/fenrir.tar.gz").write_bytes(antes)

manifesto = json.loads(base64.b64decode(json.loads((raiz / "publico/site/app/estatico/atualizacao/versao.json").read_text())["dados"]))
exe = novos["Main.exe"]
assert exe.count(b"k1Pk2jcET48mxL3b") == 1
novos["Main.exe"] = exe.replace(b"k1Pk2jcET48mxL3b", manifesto["serial"].encode())
ajustes = (origem / "config.ini.template").read_text(encoding="utf-8")
for chave, valor in (("Name", "fenrir-prova"), ("ServerIP", ip), ("ServerPort", "44406"), ("TranslateItemNames", "1")):
    linhas = [x for x in ajustes.splitlines() if x.startswith(chave + "=")]
    assert len(linhas) == 1, chave
    ajustes = ajustes.replace(linhas[0], f"{chave}={valor}")
novos["config.ini.template"] = ajustes.encode()
novos["Data/Local/ServerList.json"] = (raiz / "publico/site/app/estatico/ServerList.json").read_bytes()  # o launcher baixa do site

existentes = {n.lower() for n in novos}
for pasta, _, arquivos in os.walk(origem):
    dentro = Path(pasta).relative_to(origem)
    (parcial / dentro).mkdir(parents=True, exist_ok=True)
    for f in arquivos:
        nome = (dentro / f).as_posix()
        if nome.lower() not in existentes and (pasta != str(origem) or Path(f).suffix.lower() not in (".lib", ".pdb", ".map")):  # na raiz é depuração; em Data, .map é o chão
            if not (parcial / nome).exists():  # já existe quando uma montagem parou no meio: segue de onde estava
                os.link(origem / nome, parcial / nome)
for nome, dados in novos.items():
    (parcial / nome).parent.mkdir(parents=True, exist_ok=True)
    (parcial / nome).unlink(missing_ok=True)  # se for ligação, solta só este nome; o arquivo de origem continua lá
    with open(parcial / nome, "xb") as f:  # "x": falha se já existir, então nunca escreve em uma ligação
        f.write(dados)
parcial.rename(destino)
print(f"cliente da prova em {destino}: {len(novos)} arquivos próprios, {sum(map(len, novos.values())) / 1e6:.0f} MB")
