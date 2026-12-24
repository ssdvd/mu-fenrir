"""Testa o bônus de novato em party: cada um ganha a sua parte, e só a do personagem novo dobra. Uso: testar_bonus_party.py <container do banco>

Dois personagens do mesmo nível, um novo e um sem o bônus, na mesma party e no mesmo spot. As contas são criadas direto no banco: só em cópia de teste.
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

BANCO = sys.argv[1]
IP, REDE = os.environ["IP_BOT"], os.environ.get("REDE_BOT", "").split()
BOT = [os.environ.get("IMAGEM_BOT", "mu-online-carga")]
manifesto = Path(__file__).parent.parent / "publico/site/app/estatico/atualizacao/versao.json"
SERIAL = json.loads(base64.b64decode(json.loads(manifesto.read_text())["dados"]))["serial"]
sufixo, SENHA = secrets.token_hex(2), secrets.token_hex(8)
ATRIBUTO = "7c0c1e52-54d3-4c0b-9e9e-4d5552424e30"


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def bot(*args):
    r = subprocess.run(["docker", "run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, *BOT, IP, "45902", *args], capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert r.returncode == 0, (r.stdout + r.stderr)[-900:]
    return r.stdout


def xp(nome):
    return int(sql(f"""select "Experience" from data."Character" where "Name" = '{nome}'"""))


ANTIGO, NOVO = casos = ("pan" + sufixo, "pno" + sufixo)
sql("".join(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{n}', public.crypt('{SENHA}', public.gen_salt('bf', 8)), '', '', now(), 0, 0, '', false);""" for n in casos))
with ThreadPoolExecutor(2) as p:  # a primeira entrada cria o personagem
    list(p.map(lambda n: bot("roteiro", n, SENHA, n), casos))
time.sleep(3)
for n in casos:
    sql(f"""update data."StatAttribute" s set "Value" = case when split_part(d."Designation", '||', 1) = 'Level' then 300 else 30000 end
        from config."AttributeDefinition" d, data."Character" c where d."Id" = s."DefinitionId" and c."Id" = s."CharacterId" and c."Name" = '{n}'
          and split_part(d."Designation", '||', 1) in ('Level', 'Base Strength', 'Base Vitality', 'Base Agility', 'Current Health');
      update data."Character" set "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = 0 order by "Discriminator" limit 1),
        "PositionX" = 125, "PositionY" = 175 where "Name" = '{n}';""")
sql(f"""delete from data."StatAttribute" s using data."Character" c where c."Id" = s."CharacterId" and s."DefinitionId" = '{ATRIBUTO}' and c."Name" = '{ANTIGO}'""")
antes = {n: xp(n) for n in casos}
saida = json.loads(bot("party", SENHA, "25", ANTIGO, NOVO).splitlines()[-1])
time.sleep(5)
ganho = {n: xp(n) - antes[n] for n in casos}
print("party de", saida["membros"], "| antigo ganhou", ganho[ANTIGO], "e novo", ganho[NOVO])
assert saida["membros"] == 2 and not any(saida["falhas"]) and ganho[ANTIGO] > 0, saida
assert 1.8 < ganho[NOVO] / ganho[ANTIGO] < 2.2, "em party, o novo não ganhou o dobro da parte dele"
print("ok bônus em party: só a parte do personagem novo dobra")
