"""Testa o combo do Cavaleiro na segunda e na terceira classe, com as habilidades normais e com as de mestre. Uso: testar_combo.py <container do banco>

As contas são criadas direto no banco. Só rodar em cópia de teste. Precisa da imagem do bot (testes/carga).
No OpenMU, só o Cavaleiro da Lâmina (6) tem o combo na configuração. O Mestre da Lâmina (7) usa o da classe anterior, e a habilidade de mestre
conta como a original. A luta é na arena dourada, onde o PvP é livre.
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

RAIZ = Path(__file__).parent.parent
BANCO = sys.argv[1]
IP, REDE = os.environ["IP_BOT"], os.environ.get("REDE_BOT", "").split()
BOT = [os.environ.get("IMAGEM_BOT", "mu-online-carga")]
SERIAL = json.loads(base64.b64decode(json.loads((RAIZ / "publico/site/app/estatico/atualizacao/versao.json").read_text())["dados"]))["serial"]
SENHA, sufixo, VEZES = secrets.token_hex(8), secrets.token_hex(2), 6
NORMAIS, MESTRE = (22, 42, 43), (326, 333, 336)
# caso: classe, tem a missão do combo, habilidades, combos que têm de sair, casa
CASOS = {
    "lam": (6, True, NORMAIS, VEZES, (160, 136)),
    "nor": (7, True, NORMAIS, VEZES, (160, 139)),
    "mes": (7, True, MESTRE, VEZES, (163, 136)),
    "sem": (7, False, NORMAIS, 0, (163, 139)),
}
ALVOS = {"a" + n: (x + 1, y) for n, (*_, (x, y)) in CASOS.items()}


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def jogar(nome, *passos):
    r = subprocess.run(["docker", "run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, *BOT, IP, "45904", "roteiro", nome, SENHA, nome, *passos],
                       capture_output=True, text=True, encoding="utf-8", timeout=170)
    assert r.returncode == 0, (r.stdout + r.stderr)[-900:]
    return r.stdout


casas = {n + sufixo: c[4] for n, c in CASOS.items()} | {n + sufixo: c for n, c in ALVOS.items()}
sql("".join(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{n}', public.crypt('{SENHA}', public.gen_salt('bf', 8)), '', '', now(), 0, 0, '', false);""" for n in casas))
with ThreadPoolExecutor(8) as p:  # a primeira entrada cria o personagem, com o nome da conta
    list(p.map(lambda n: jogar(n, "esperar:2"), casas))
time.sleep(3)  # a saída grava o personagem

for n, (x, y) in casas.items():
    alvo = n[:-4] in ALVOS
    sql(f"""update data."StatAttribute" s set "Value" = case split_part(d."Designation", '||', 1) when 'Level' then 400 when 'Base Vitality' then 30000 when 'Current Health' then 50000 when 'Base Energy' then 1000
          else {100 if alvo else 1000} end from config."AttributeDefinition" d, data."Character" c where d."Id" = s."DefinitionId" and c."Id" = s."CharacterId" and c."Name" = '{n}'
          and split_part(d."Designation", '||', 1) in ('Level', 'Base Strength', 'Base Agility', 'Base Vitality', 'Base Energy', 'Current Health');
      update data."Character" set "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = 0 and "Discriminator" = 0), "PositionX" = {x}, "PositionY" = {y}
        where "Name" = '{n}';""")
for n, (classe, missao, habilidades, *_) in CASOS.items():
    eu = f"""(select "Id" from data."Character" where "Name" = '{n + sufixo}')"""
    # Quem usa a de mestre tem também a original e as do meio, como no jogo.
    todas = NORMAIS + (() if habilidades == NORMAIS else (326, 331, 333, 336))
    sql(f"""update data."Character" set "CharacterClassId" = (select "Id" from config."CharacterClass" where "Number" = {classe}) where "Id" = {eu};
      insert into data."SkillEntry" ("Id", "SkillId", "CharacterId", "Level")
        select gen_random_uuid(), "Id", {eu}, case when "Number" > 300 then 10 else 0 end from config."Skill" where "Number" in {todas};""")
    if missao:
        sql(f"""insert into data."StatAttribute" ("Id", "DefinitionId", "CharacterId", "Value")
          select gen_random_uuid(), '0b648f95-e9c1-4afd-90a6-3dd954bf6995', {eu}, 1 where not exists (select from data."StatAttribute"
            where "CharacterId" = {eu} and "DefinitionId" = '0b648f95-e9c1-4afd-90a6-3dd954bf6995')""")

roteiros = {n + sufixo: [f"combo:a{n}{sufixo}:{':'.join(map(str, c[2]))}:{VEZES}"] for n, c in CASOS.items()} | {n + sufixo: ["esperar:45"] for n in ALVOS}
with ThreadPoolExecutor(8) as p:
    saidas = dict(zip(roteiros, p.map(lambda n: jogar(n, *roteiros[n]), roteiros)))
ruins = []
for n, (classe, missao, habilidades, esperados, _) in CASOS.items():
    usos = [int(l.split()[1]) for l in saidas[n + sufixo].splitlines() if l.startswith("usei: ")]
    combos = usos.count(59)
    print(f"{'ok' if combos == esperados else 'FALHA'} classe {classe}, {'com' if missao else 'sem'} a missão, habilidades {habilidades}: {combos} combos em {VEZES}", flush=True)
    if combos != esperados:
        ruins.append((n, usos, saidas[n + sufixo][-600:]))
assert not ruins, ruins
print("TUDO OK")
