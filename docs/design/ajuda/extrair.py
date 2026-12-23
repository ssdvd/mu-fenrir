"""Junta em dados.json o que a ajuda mostra. Uso: extrair.py <pasta com monstros.txt, defs.txt e warps.txt, lidos do banco do OpenMU>

Os nomes em português saem do preparo.sql, e os spots, do spots.sql da branch arena-cercados.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

lido, raiz = Path(sys.argv[1]), Path(__file__).resolve().parents[3]
preparo = (raiz / "publico/backup/preparo.sql").read_text(encoding="utf-8")
PT = {a.replace("''", "'"): b.replace("''", "'") for a, b in re.findall(r"\('((?:[^']|'')+)', '((?:[^']|'')+)', false\)", preparo)}
MAPAS = {31: "Land of Trials", 34: "Crywolf", 37: "Kanturu Ruins", 38: "Kanturu Relics", 56: "Swamp of Calmness"}
linhas = lambda nome: [x.split("|") for x in (lido / nome).read_text(encoding="utf-8").splitlines()]  # noqa: E731

monstros, nomes = {}, {}
for n, nome, nivel, vida in linhas("defs.txt"):
    monstros[int(n)] = {"nome": PT.get(nome, nome), "nivel": round(float(nivel or 0)), "vida": round(float(vida or 0)), "mapas": []}
for mapa, nome, n, _, _, _, _, tipo, gatilho in linhas("monstros.txt"):
    nomes[int(mapa)] = MAPAS.get(int(mapa), nome)
    if tipo == gatilho == "0":  # monstro de verdade, sempre no mapa
        monstros[int(n)]["mapas"].append(int(mapa))
sql = subprocess.run(["git", "show", "arena-cercados:publico/backup/spots.sql"], capture_output=True, text=True, encoding="utf-8", cwd=raiz, check=True).stdout
spots = [list(map(int, x)) for x in re.findall(r"^\s+\((\d+), (\d+), (\d+), (\d+), (\d+)\)", sql, re.M)]
for mapa, n, *_ in spots:
    if mapa not in monstros[n]["mapas"]:
        monstros[n]["mapas"].append(mapa)
viagens = [[re.match(r"[^|]+", linha.split("|", 1)[1])[0], *map(int, re.search(r"@stamp=\w+\|(\d+)\|(\d+)\|", linha).groups()), int(linha.rsplit("|", 1)[1])]
           for linha in (lido / "warps.txt").read_text(encoding="utf-8").splitlines()]
monstros = {n: m for n, m in monstros.items() if m["mapas"]}
saida = Path(__file__).with_name("dados.json")
saida.write_text(json.dumps({"mapas": nomes, "monstros": monstros, "spots": spots, "viagens": viagens}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(len(monstros), "monstros,", len(spots), "spots,", len(viagens), "viagens", saida.stat().st_size, "bytes", viagens[13])
