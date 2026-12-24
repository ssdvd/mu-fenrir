"""Testa os spots: a lista no banco, o tempo de renascimento e o lugar em que o item cai. Uso: testar_spots.py <container do banco>

O robô fica ao lado de um spot, só mata monstro que saiu dele e confere que o Zen e o item caem onde o monstro morreu, e não no spot.
A conta é criada direto no banco. Só rodar em cópia de teste. Precisa da imagem do bot (testes/carga).
"""
import base64
import json
import os
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path

BANCO = sys.argv[1]
RAIZ = Path(__file__).parent.parent
IP, REDE = os.environ["IP_BOT"], os.environ.get("REDE_BOT", "").split()
BOT = [os.environ.get("IMAGEM_BOT", "mu-online-carga")]
SERIAL = json.loads(base64.b64decode(json.loads((RAIZ / "publico/site/app/estatico/atualizacao/versao.json").read_text())["dados"]))["serial"]
SENHA, NOME = secrets.token_hex(8), "spt" + secrets.token_hex(2)
MONSTRO, X, Y = 1, 125, 175  # Hound, na saída sul de Lorencia (spots.sql)


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def jogar(nome, *passos):
    r = subprocess.run(["docker", "run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, *BOT, IP, "45902", "roteiro", nome, SENHA, nome, *passos],
                       capture_output=True, text=True, encoding="utf-8", timeout=100)
    assert r.returncode == 0, (r.stdout + r.stderr)[-900:]
    return r.stdout


texto = (RAIZ / "publico/backup/spots.sql").read_text(encoding="utf-8")
lista = re.findall(r"^\s+\((\d+), (\d+), (\d+), (\d+), (\d+)\)", texto, re.M)
espera = int(re.search(r"\"RespawnDelay\" = '(\d+) seconds'", texto)[1])
assert ("0", str(MONSTRO), str(X), str(Y), "10") in lista

# A lista entrou inteira, em chão livre e fora de cidade, e ninguém renasce antes de o item cair (1 segundo depois da morte).
no_banco = sql("""select m."Number", d."Number", s."X1", s."Y1", s."Quantity" from config."MonsterSpawnArea" s join config."MonsterDefinition" d on d."Id" = s."MonsterDefinitionId"
  join config."GameMapDefinition" m on m."Id" = s."GameMapId" where s."Id"::text like 'f3e41700-%'""").splitlines()
assert sorted(no_banco) == sorted("|".join(x) for x in lista), "os spots do banco não são os do spots.sql"
ruins = sql("""select m."Number", s."X1", s."Y1" from config."MonsterSpawnArea" s join config."GameMapDefinition" m on m."Id" = s."GameMapId"
  where s."Id"::text like 'f3e41700-%' and m."Number" <> 6 and get_byte(m."TerrainData", 3 + s."X1" + s."Y1" * 256) <> 0""")
assert not ruins, "spot em parede ou em área segura: " + ruins
cedo = sql("""select "Number", "RespawnDelay" from config."MonsterDefinition" where "RespawnDelay" > '0' and "RespawnDelay" < '3 seconds'""")
assert not cedo, "renasce cedo demais, e o item cairia no spot: " + cedo
assert sql(f"""select "RespawnDelay" from config."MonsterDefinition" where "Number" = {MONSTRO}""") == f"00:00:{espera:02}"
print(f"lista: {len(lista)} spots, {sum(int(x[4]) for x in lista)} monstros, em chão livre; renascem em {espera} s")

sql(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{NOME}', public.crypt('{SENHA}', public.gen_salt('bf', 8)), '', '', now(), 0, 0, '', false);""")
jogar(NOME, "esperar:3")  # a primeira entrada cria o personagem
time.sleep(3)
sql(f"""update data."StatAttribute" s set "Value" = case when split_part(d."Designation", '||', 1) = 'Level' then 300 else 30000 end
    from config."AttributeDefinition" d, data."Character" c where d."Id" = s."DefinitionId" and c."Id" = s."CharacterId" and c."Name" = '{NOME}'
      and split_part(d."Designation", '||', 1) in ('Level', 'Base Strength', 'Base Vitality', 'Base Agility', 'Current Health');
  update data."Character" set "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = 0 order by "Discriminator" limit 1),
    "PositionX" = {X}, "PositionY" = {Y + 6} where "Name" = '{NOME}';""")
saida = jogar(NOME, f"medir:{MONSTRO}:45:{X}:{Y}", "esperar:3")

eventos = [(linha.split(":")[0], *map(int, linha.split(": ")[1].split())) for linha in saida.splitlines() if re.match(r"(morto|caiu|nasceu): \d", linha)]
mortos, caidos, nascidos = ([e for e in eventos if e[0] == t] for t in ("morto", "caiu", "nasceu"))


def distancia(a, b):
    return max(abs(a[3] - b[3]), abs(a[4] - b[4]))


assert len(mortos) >= 8 and len(caidos) >= 5, f"poucos monstros mortos fora do spot: {len(mortos)}, com {len(caidos)} quedas"
longe = [c for c in caidos if not any(500 < c[1] - m[1] < 3000 and distancia(c, m) <= 3 for m in mortos)]
assert not longe, f"caiu longe de onde o monstro morreu: {longe[:5]}, mortes: {mortos[:12]}"
tempos = [n[1] - m[1] for m in mortos for n in [next((n for n in nascidos if n[2] == m[2] and n[1] > m[1]), None)] if n]
assert len(tempos) >= 5, f"poucos renascimentos vistos: {len(tempos)}"
print(f"{len(mortos)} mortos a 4 casas ou mais do spot, {len(caidos)} quedas, todas no lugar da morte; renasceram em {min(tempos) / 1000:.1f} a {max(tempos) / 1000:.1f} s")
assert espera * 1000 - 300 < min(tempos) < espera * 1000 + 1500, "o tempo de renascimento não é o do spots.sql"
print("ok spots: lista, tempo de renascimento e lugar da queda")
