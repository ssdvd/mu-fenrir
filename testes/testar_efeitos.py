"""Testa congelamento, veneno e tempo dos efeitos com monstros batendo de verdade. Uso: testar_efeitos.py <container do banco>

As contas são criadas direto no banco. Só rodar em cópia de teste. Precisa da imagem do bot (testes/carga).
BOT_CMD troca o "docker run" do bot por outro comando.

O cliente liga gelo e veneno sozinho quando o golpe chega marcado como "pegou" (ZzzCharacter.cpp do MuMain 1.51.0) e só desliga
com o aviso de fim. Se o servidor marca golpes em que o efeito não pegou, sobra um efeito sem fim: é isso que se confere aqui.
"""
import base64
import json
import os
import secrets
import shlex
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BANCO, IP = sys.argv[1], os.environ["IP_BOT"]
manifesto = Path(__file__).parent.parent / "publico/site/app/estatico/atualizacao/versao.json"
SERIAL = json.loads(base64.b64decode(json.loads(manifesto.read_text())["dados"]))["serial"]
BOT = shlex.split(os.environ["BOT_CMD"]) if "BOT_CMD" in os.environ else [
    "docker", "run", "--rm", *os.environ.get("REDE_BOT", "").split(), "-e", "SERIAL=" + SERIAL, os.environ.get("IMAGEM_BOT", "mu-online-carga")]
SENHA, sufixo = secrets.token_hex(8), secrets.token_hex(2)
EXPANDIR_VIDA, SEGUNDOS = 48, 32
# conta: (nome do caso, monstro que bate, magia dele, efeito que ela deixa)
CASOS = {"gel" + sufixo: ("gelo", 454, 7, 56), "ven" + sufixo: ("veneno", None, 1, 55)}


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def bot(modo, conta, *resto):
    r = subprocess.run([*BOT, IP, "45902", modo, conta, SENHA, *map(str, resto)], capture_output=True, text=True, encoding="utf-8", timeout=100)
    assert r.returncode == 0, r.stderr[-600:]
    return r.stdout


for conta in CASOS:
    sql(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
      values (gen_random_uuid(), '{conta}', public.crypt('{SENHA}', public.gen_salt('bf', 8)), '', '', now(), 0, 0, '', false);""")
with ThreadPoolExecutor(2) as p:  # a primeira entrada cria o personagem, com o nome da conta
    list(p.map(lambda c: bot("comandos", c, c), CASOS))

for conta, (_, monstro, magia, _) in CASOS.items():
    # Defesa e vida de sobra para não morrer, a magia Expandir Vida, e a posição de um monstro que use a magia testada.
    sql(f"""update data."StatAttribute" s set "Value" = case when split_part(d."Designation", '||', 1) = 'Level' then 400 else 30000 end
        from config."AttributeDefinition" d, data."Character" c where d."Id" = s."DefinitionId" and c."Id" = s."CharacterId" and c."Name" = '{conta}'
          and split_part(d."Designation", '||', 1) in ('Level', 'Base Strength', 'Base Vitality', 'Base Agility', 'Base Energy', 'Current Health', 'Current Mana', 'Current Ability');
      insert into data."SkillEntry" ("Id", "SkillId", "CharacterId", "Level")
        select gen_random_uuid(), s."Id", c."Id", 0 from config."Skill" s, data."Character" c where s."Number" = {EXPANDIR_VIDA} and c."Name" = '{conta}';
      update data."Character" c set "CurrentMapId" = a."GameMapId", "PositionX" = a."X1", "PositionY" = a."Y1"
        from config."MonsterSpawnArea" a join config."MonsterDefinition" m on m."Id" = a."MonsterDefinitionId" join config."Skill" s on s."Id" = m."AttackSkillId"
        where c."Name" = '{conta}' and a."Id" = (select a2."Id" from config."MonsterSpawnArea" a2 join config."MonsterDefinition" m2 on m2."Id" = a2."MonsterDefinitionId"
          join config."Skill" s2 on s2."Id" = m2."AttackSkillId" where s2."Number" = {magia} and m2."Number" = {monstro or 'm2."Number"'}
            and a2."X1" = a2."X2" and a2."Y1" = a2."Y2" and a2."SpawnTrigger" = 0 order by a2."Id" limit 1);""")
    print("local do teste:", sql(f"""select split_part(m."Name", '||', 1), c."PositionX", c."PositionY" from data."Character" c
      join config."GameMapDefinition" m on m."Id" = c."CurrentMapId" where c."Name" = '{conta}'"""))

with ThreadPoolExecutor(2) as p:
    saidas = dict(zip(CASOS, p.map(lambda c: bot("efeitos", c, c, EXPANDIR_VIDA, SEGUNDOS), CASOS)))

falhas = []
for conta, (nome, _, magia, efeito) in CASOS.items():
    pacotes = [json.loads(x) for x in saidas[conta].splitlines() if x.startswith("{")]
    golpes = [p for p in pacotes if p["tipo"] == "magia" and p["numero"] == magia and not p["minha"]]
    avisos = [p for p in pacotes if p["tipo"] == "efeito" and p["numero"] == efeito]
    inicios, fins = [p for p in avisos if p["ligado"]], [p for p in avisos if not p["ligado"]]
    assert golpes and inicios and fins, f"{nome}: o teste não viu golpe, começo e fim: {pacotes}"

    falsos = [g for g in golpes if g["pegou"] and not any(0 <= g["ms"] - i["ms"] < 300 for i in inicios)]
    print(f"{nome}: {len(golpes)} golpes, {len(falsos)} avisos falsos de que o efeito pegou")
    if falsos:
        falhas.append(f"{nome}: {len(falsos)} de {len(golpes)} golpes dizem que o efeito pegou sem o servidor ter ligado nada")

    tempos = [i for i in inicios if i["segundos"] > 0]
    if not tempos:
        falhas.append(f"{nome}: o servidor não manda o tempo do efeito")
    for t in tempos:
        fim = next((f for f in fins if f["ms"] > t["ms"]), None)
        if fim and abs((fim["ms"] - t["ms"]) / 1000 - t["segundos"]) > 1.5:
            falhas.append(f"{nome}: prometeu {t['segundos']} s e durou {(fim['ms'] - t['ms']) / 1000:.1f} s")
    print(f"{nome}: tempos enviados {[t['segundos'] for t in tempos]}, {len(fins)} avisos de fim")

    vida = [p for p in pacotes if p["tipo"] == "efeito" and p["numero"] == 8 and p["ligado"] and p["segundos"] > 0]
    if len(vida) < 2:
        falhas.append(f"{nome}: lançar Expandir Vida de novo não renovou o tempo na tela ({vida})")
    elif abs(vida[1]["segundos"] - vida[0]["segundos"]) > 1 or not 4000 < vida[1]["ms"] - vida[0]["ms"] < 8000:
        falhas.append(f"{nome}: tempo renovado errado: {vida}")

if falhas:
    raise SystemExit("FALHA:\n- " + "\n- ".join(falhas))
print("ok efeitos: sem congelamento nem veneno sem fim, e o tempo que falta chega certo e se renova")
