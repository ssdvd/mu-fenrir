"""Testa o bônus de XP de personagem novo, matando monstros de verdade. Uso: testar_bonus_novato.py <container do banco>

As contas são criadas direto no banco. Só rodar em cópia de teste. Precisa da imagem do bot (testes/carga).
Três personagens ao mesmo tempo: um novo, um sem o atributo do bônus (como os que já existiam) e um com o bônus acabando.
"""
import base64
import json
import os
import re
import secrets
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean

BANCO = sys.argv[1]
IP, REDE = os.environ["IP_BOT"], os.environ.get("REDE_BOT", "").split()
BOT = [os.environ.get("IMAGEM_BOT", "mu-online-carga")]
manifesto = Path(__file__).parent.parent / "publico/site/app/estatico/atualizacao/versao.json"
SERIAL = json.loads(base64.b64decode(json.loads(manifesto.read_text())["dados"]))["serial"]
sufixo, SENHA = secrets.token_hex(2), secrets.token_hex(8)
ATRIBUTO, HORAS = "7c0c1e52-54d3-4c0b-9e9e-4d5552424e30", 24
# Dois spots do mesmo monstro (Hound) para comparar a XP sem um roubar o monstro do outro; o terceiro se compara consigo mesmo.
NOVO, ANTIGO, FIM = casos = ("nov" + sufixo, "ant" + sufixo, "fim" + sufixo)
LUGAR = {NOVO: (0, 1, 125, 175), ANTIGO: (0, 1, 174, 138), FIM: (2, 19, 159, 42)}  # mapa, monstro, x, y (spots.sql)


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def jogar(nome, *passos):
    r = subprocess.run(["docker", "run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, *BOT, IP, "45904", "roteiro", nome, SENHA, nome, *passos],
                       capture_output=True, text=True, encoding="utf-8", timeout=100)
    assert r.returncode == 0, (r.stdout + r.stderr)[-900:]
    return r.stdout


def falta(nome):
    v = sql(f"""select s."Value" from data."StatAttribute" s join data."Character" c on c."Id" = s."CharacterId"
      where c."Name" = '{nome}' and s."DefinitionId" = '{ATRIBUTO}'""")
    return float(v) if v else None


def xp(nome, saida):
    return [int(l.split()[2]) for l in saida.splitlines() if l.startswith(f"xp: {LUGAR[nome][1]} ")]


sql("".join(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{n}', public.crypt('{SENHA}', public.gen_salt('bf', 8)), '', '', now(), 0, 0, '', false);""" for n in casos))
with ThreadPoolExecutor(3) as p:  # a primeira entrada cria o personagem, com o nome da conta
    primeira = dict(zip(casos, p.map(lambda n: jogar(n, "esperar:3"), casos)))
time.sleep(3)  # a saída grava o personagem

for n in casos:
    assert re.search(r"Bônus de novato: XP x2 por mais (24 h|23 h 59 min), dentro ou fora do jogo\.", primeira[n]), primeira[n]
fim = falta(NOVO)
resta = lambda: float(sql(f"select {fim} * 60 - extract(epoch from now() - timestamptz '2026-01-01 00:00+00')"))  # noqa: E731
assert fim and HORAS * 3600 - 90 < resta() <= HORAS * 3600 + 60, f"o tempo de quem acabou de criar está em {resta()}"

# Nível fixo e alto (a XP por monstro não muda e ele não sobe), força para matar em um golpe e vida para não morrer.
for n in casos:
    mapa, _, x, y = LUGAR[n]
    sql(f"""update data."StatAttribute" s set "Value" = case when split_part(d."Designation", '||', 1) = 'Level' then 300 else 30000 end
        from config."AttributeDefinition" d, data."Character" c where d."Id" = s."DefinitionId" and c."Id" = s."CharacterId" and c."Name" = '{n}'
          and split_part(d."Designation", '||', 1) in ('Level', 'Base Strength', 'Base Vitality', 'Base Agility', 'Current Health');
      update data."Character" set "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = {mapa} limit 1), "PositionX" = {x}, "PositionY" = {y}
        where "Name" = '{n}';""")
time.sleep((20 - time.time()) % 60)  # o fim é sempre num minuto cheio: assim ele cai 40 s depois, no meio da caçada
sql(f"""delete from data."StatAttribute" s using data."Character" c where c."Id" = s."CharacterId" and s."DefinitionId" = '{ATRIBUTO}' and c."Name" = '{ANTIGO}';
  update data."StatAttribute" s set "Value" = ceil(extract(epoch from now() - timestamptz '2026-01-01 00:00+00') / 60) from data."Character" c where c."Id" = s."CharacterId" and s."DefinitionId" = '{ATRIBUTO}' and c."Name" = '{FIM}';""")

with ThreadPoolExecutor(3) as p:
    saidas = dict(zip(casos, p.map(lambda n: jogar(n, f"cacar:{LUGAR[n][1]}:{65 if n == FIM else 28}"), casos)))
time.sleep(3)

novo, antigo = xp(NOVO, saidas[NOVO]), xp(ANTIGO, saidas[ANTIGO])
assert len(novo) >= 15 and len(antigo) >= 15, f"poucos monstros mortos para comparar: {len(novo)} e {len(antigo)}"
razao = mean(novo) / mean(antigo)
print(f"novo: {len(novo)} mortes, XP média {mean(novo):.0f}; antigo: {len(antigo)} mortes, {mean(antigo):.0f}; razão {razao:.2f}")
assert 1.75 < razao < 2.25, "o personagem novo não ganhou o dobro"
assert "Bônus de novato" not in saidas[ANTIGO] and falta(ANTIGO) is None, "personagem antigo ganhou bônus"
assert falta(NOVO) == fim, "a data do fim mudou"
sql(f"""update data."StatAttribute" s set "Value" = floor(extract(epoch from now() - timestamptz '2026-01-01 00:00+00') / 60) - 5 from data."Character" c
  where c."Id" = s."CharacterId" and s."DefinitionId" = '{ATRIBUTO}' and c."Name" = '{NOVO}'""")
volta = jogar(NOVO, "esperar:4")
time.sleep(3)
assert "Seu bônus de novato acabou." in volta and "por mais" not in volta and falta(NOVO) == 0, "o bônus vencido fora do jogo continuou: " + volta[-900:]
sql(f"""update data."StatAttribute" s set "Value" = 3600 from data."Character" c where c."Id" = s."CharacterId" and s."DefinitionId" = '{ATRIBUTO}' and c."Name" = '{NOVO}'""")
volta = jogar(NOVO, "esperar:4")
time.sleep(3)
fim = falta(NOVO)
assert "XP x2 por mais 1 h" in volta and 3500 < resta() <= 3660, ("o bônus de antes, em segundos, não virou data", fim, volta[-900:])
print("ok a data não muda jogando, e o bônus que vence com o jogador fora acaba na entrada")

partes = saidas[FIM].split("Seu bônus de novato acabou.")
assert len(partes) == 2, f"o aviso de fim devia aparecer uma vez: {saidas[FIM][-900:]}"
com, sem = (xp(FIM, parte) for parte in partes)
assert len(com) >= 5 and len(sem) >= 5, f"poucos monstros mortos para comparar: {len(com)} e {len(sem)}"
print(f"acabando: XP média {mean(com):.0f} antes do aviso e {mean(sem):.0f} depois")
assert 1.6 < mean(com) / mean(sem) < 2.4 and falta(FIM) == 0, "o bônus não acabou direito"
print("ok bônus de novato: dobro para o novo, nada para o antigo, tempo no relógio e fim com aviso")
