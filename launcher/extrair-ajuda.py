"""Junta em ajuda-dados.json o que a ajuda mostra. Uso: extrair-ajuda.py <pasta com monstros.txt, defs.txt, warps.txt e setitens.txt, lidos do banco do OpenMU>

Os nomes em português saem do preparo.sql, e os spots, do spots.sql. Spot marcado "fora do guia" não entra.
"""
import json
import re
import sys
from pathlib import Path

lido, raiz = Path(sys.argv[1]), Path(__file__).resolve().parents[1]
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
sql = (raiz / "publico/backup/spots.sql").read_text(encoding="utf-8")
todos = re.findall(r"^\s+\((\d+), (\d+), (\d+), (\d+), (\d+)\)(.*)$", sql, re.M)
spots, lugar = [], 0  # o sexto número é a chegada do menu de mover ("Devias 3, perto da chegada"), ou 0 se o mapa só tem uma
for linha in sql.splitlines():
    if m := re.match(r"  -- (.+)", linha):
        lugar = int((re.search(r" (\d), perto da chegada$", m[1]) or [0, 0])[1])
    elif (m := re.match(r"\s+\((\d+), (\d+), (\d+), (\d+), (\d+)\)", linha)) and "fora do guia" not in linha:
        spots.append([*map(int, m.groups()), lugar])
for mapa, n in ((int(x[0]), int(x[1])) for x in todos):
    if mapa not in monstros[n]["mapas"]:
        monstros[n]["mapas"].append(mapa)
viagens = [[re.match(r"[^|]+", linha.split("|", 1)[1])[0], *map(int, re.search(r"@stamp=\w+\|(\d+)\|(\d+)\|", linha).groups()), int(linha.rsplit("|", 1)[1])]
           for linha in (lido / "warps.txt").read_text(encoding="utf-8").splitlines()]
monstros = {n: m for n, m in monstros.items() if m["mapas"]}

# Sets que já podem cair (fase 1), pelo peito, que toda classe tem: nome e nível do monstro.
fases = json.loads((raiz / "publico/backup/fases.json").read_text(encoding="utf-8"))
liberados = {i.split(" ")[0] for c in fases["fases"][0]["categorias"] for i in fases["categorias"][c]["itens"]}
itens = json.loads((raiz / "publico/site/app/estatico/itens/itens.json").read_text(encoding="utf-8"))
sets = {}
for g, n, _, nivel, cai, classes in linhas("setitens.txt"):
    if g == "8" and cai == "t" and f"{g}-{n}" in liberados:
        for c in classes.split():
            sets.setdefault(c, []).append([re.sub(r"^(Armadura|Peitoral|Túnica) (d[eoa]s? )?", "", itens[f"{g}-{n}"]), int(nivel)])
sets = {c: sorted(sets[c], key=lambda s: s[1]) for c in ("0", "4", "8", "12", "16", "20", "24")}
saida = Path(__file__).with_name("ajuda-dados.json")
saida.write_text(json.dumps({"mapas": nomes, "monstros": monstros, "spots": spots, "viagens": viagens, "sets": sets}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(len(monstros), "monstros,", len(spots), "spots,", len(viagens), "viagens", saida.stat().st_size, "bytes", viagens[13])
