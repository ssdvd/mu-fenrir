"""Testa a divisão do Zen em party com monstros de verdade: um forte mata, um fraco pega, e os três recebem partes iguais.

Uso: testar_zen_party.py <container do banco> [segundos]

As contas são criadas direto no banco. Só rodar em cópia de teste. Precisa da imagem do bot (testes/carga).
"""
import base64
import json
import os
import secrets
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BANCO, SEGUNDOS = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "35"
IP, REDE = os.environ["IP_BOT"], os.environ.get("REDE_BOT", "").split()
BOT = os.environ.get("COMANDO_BOT", "").split() or [os.environ.get("IMAGEM_BOT", "mu-online-carga")]
manifesto = Path(__file__).parent.parent / "publico/site/app/estatico/atualizacao/versao.json"
SERIAL = json.loads(base64.b64decode(json.loads(manifesto.read_text())["dados"]))["serial"]
sufixo, SENHA = secrets.token_hex(2), secrets.token_hex(8)
NIVEIS = {"for" + sufixo: 400, "med" + sufixo: 150, "fra" + sufixo: 20, "so" + sufixo: 400}


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def bot(modo, *resto):
    r = subprocess.run(["docker", "run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, *BOT, IP, "45904", modo, *resto],
                       capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert r.returncode == 0, (r.stdout + r.stderr)[-900:]
    return r.stdout


def zen(nome):
    return int(sql(f"""select s."Money" from data."ItemStorage" s join data."Character" c on c."InventoryId" = s."Id" where c."Name" = '{nome}'"""))


for nome in NIVEIS:
    sql(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
      values (gen_random_uuid(), '{nome}', public.crypt('{SENHA}', public.gen_salt('bf', 8)), '', '', now(), 0, 0, '', false)""")
with ThreadPoolExecutor(4) as p:  # a primeira entrada cria o personagem
    list(p.map(lambda n: bot("roteiro", n, SENHA, n), NIVEIS))

# Os dois pontos com mais monstros em volta, entre os mapas comuns: um para a party, outro para quem caça sozinho.
lugares = sql("""with m as (select a."GameMapId" g, a."X1" x, a."Y1" y from config."MonsterSpawnArea" a join config."GameMapDefinition" d on d."Id" = a."GameMapId"
    join config."MonsterDefinition" b on b."Id" = a."MonsterDefinitionId"
    where d."Number" in (1, 4, 7, 8) and a."SpawnTrigger" = 0 and b."ObjectKind" = 0 and a."X1" = a."X2" and a."Y1" = a."Y2")
  select distinct on (g) g, x, y, (select count(*) from m o where o.g = m.g and abs(o.x - m.x) <= 6 and abs(o.y - m.y) <= 6) n from m order by g, n desc""").splitlines()
lugares = sorted((l.split("|") for l in lugares), key=lambda l: -int(l[3]))
for nome, nivel in NIVEIS.items():
    mapa, x, y, _ = lugares[nome.startswith("so")]
    # Vida e defesa de sobra para ninguém morrer; só o nível muda entre eles.
    sql(f"""update data."StatAttribute" s set "Value" = case when split_part(d."Designation", '||', 1) = 'Level' then {nivel} else 30000 end
        from config."AttributeDefinition" d, data."Character" c where d."Id" = s."DefinitionId" and c."Id" = s."CharacterId" and c."Name" = '{nome}'
          and split_part(d."Designation", '||', 1) in ('Level', 'Base Strength', 'Base Vitality', 'Base Agility', 'Base Energy', 'Current Health', 'Current Mana', 'Current Ability');
      update data."Character" set "CurrentMapId" = '{mapa}', "PositionX" = {x}, "PositionY" = {y} where "Name" = '{nome}';
      update data."ItemStorage" set "Money" = 0 where "Id" = (select "InventoryId" from data."Character" where "Name" = '{nome}')""")

forte, medio, fraco, so = NIVEIS
with ThreadPoolExecutor(2) as p:
    em_party = p.submit(bot, "party", SENHA, SEGUNDOS, forte, medio, fraco)
    sozinho = p.submit(bot, "party", SENHA, SEGUNDOS, "solo:" + so)
    em_party, sozinho = (json.loads(r.result().splitlines()[-1]) for r in (em_party, sozinho))

# O servidor grava o personagem um pouco depois de ele sair: espera até 20 segundos pelo total certo.
for _ in range(20):
    partes = {n: zen(n) for n in (forte, medio, fraco)}
    if sum(partes.values()) == em_party["pego"] and zen(so) == sozinho["pego"]:
        break
    time.sleep(1)
print("party:", em_party, "| recebido por nível:", {NIVEIS[n]: z for n, z in partes.items()})
print("sozinho:", sozinho, "| recebido:", zen(so))
assert em_party["membros"] == 3 and em_party["vezes"] >= 3 and sozinho["vezes"] >= 1, "o teste não viu Zen suficiente"
assert not any(em_party["falhas"] + sozinho["falhas"])
assert sum(partes.values()) == em_party["pego"], "o total mudou na divisão"
assert max(partes.values()) - min(partes.values()) <= em_party["vezes"], "as partes não são iguais"
assert zen(so) == sozinho["pego"], "fora de party, quem pega fica com tudo"
print("zen em party ok")
