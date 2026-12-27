"""Testa os bonecos de treino de Lorencia. Uso: testar_boneco.py <container do banco>

As contas são criadas direto no banco. Só rodar em cópia de teste. Precisa da imagem do bot (testes/carga) e do plugin de teste (testes/espia).
Ao mesmo tempo, na arena de treino: um Mestre da Lâmina faz o combo no boneco, um forte bate em um fraco parado e depois em outro
boneco, outro fraco espera na beira mais perto dos monstros da outra margem, e um entra andando pela ponte norte.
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

RAIZ = Path(__file__).parent.parent
BANCO = sys.argv[1]
IP, REDE = os.environ["IP_BOT"], os.environ.get("REDE_BOT", "").split()
BOT = [os.environ.get("IMAGEM_BOT", "mu-online-carga")]
SERIAL = json.loads(base64.b64decode(json.loads((RAIZ / "publico/site/app/estatico/atualizacao/versao.json").read_text())["dados"]))["serial"]
sufixo, SENHA, VEZES = secrets.token_hex(2), secrets.token_hex(8), 6
COMBO, FORTE, FRACO, BEIRA, ANDA = todos = [n + sufixo for n in ("bcb", "bfo", "bfr", "bbe", "ban")]
LUGAR = {COMBO: (142, 155), FORTE: (146, 159), FRACO: (147, 159), BEIRA: (146, 161), ANDA: (134, 155)}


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


def ganhos():
    """O que um monstro morto mudaria: experiência, Zen e Pontos Goblin."""
    return sql(f"""select c."Name", c."Experience", c."MasterExperience", i."Money", a."GoblinPoints" from data."Character" c join data."ItemStorage" i on i."Id" = c."InventoryId"
      join data."Account" a on a."Id" = c."AccountId" where c."Name" in {tuple(todos)} order by 1""")


assert sql("""select count(*) from config."MonsterSpawnArea" s join config."MonsterDefinition" m on m."Id" = s."MonsterDefinitionId"
  where m."Number" = 700 and m."ObjectKind" = 7 and m."IsActive" """) == "4", "faltam bonecos no banco"
sql("".join(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{n}', public.crypt('{SENHA}', public.gen_salt('bf', 8)), '', '', now(), 0, 0, '', false);""" for n in todos))
with ThreadPoolExecutor(5) as p:  # a primeira entrada cria o personagem, com o nome da conta
    list(p.map(lambda n: jogar(n, "esperar:2"), todos))
time.sleep(3)  # a saída grava o personagem

for n, (x, y) in LUGAR.items():
    sql(f"""update data."StatAttribute" s set "Value" = case split_part(d."Designation", '||', 1) when 'Level' then 400 when 'Base Energy' then 1000 else {30000 if n in (COMBO, FORTE) else 100} end
        from config."AttributeDefinition" d, data."Character" c where d."Id" = s."DefinitionId" and c."Id" = s."CharacterId" and c."Name" = '{n}'
          and split_part(d."Designation", '||', 1) in ('Level', 'Base Strength', 'Base Agility', 'Base Energy', 'Current Health');
      update data."Character" set "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = 0 and "Discriminator" = 0), "PositionX" = {x}, "PositionY" = {y}
        where "Name" = '{n}';""")
eu = f"""(select "Id" from data."Character" where "Name" = '{COMBO}')"""
sql(f"""update data."Character" set "CharacterClassId" = (select "Id" from config."CharacterClass" where "Number" = 7) where "Id" = {eu};
  insert into data."SkillEntry" ("Id", "SkillId", "CharacterId", "Level") select gen_random_uuid(), "Id", {eu}, 0 from config."Skill" where "Number" in (22, 42, 43);
  insert into data."StatAttribute" ("Id", "DefinitionId", "CharacterId", "Value")
    select gen_random_uuid(), '0b648f95-e9c1-4afd-90a6-3dd954bf6995', {eu}, 1 where not exists (select from data."StatAttribute"
      where "CharacterId" = {eu} and "DefinitionId" = '0b648f95-e9c1-4afd-90a6-3dd954bf6995')""")

antes = ganhos()
roteiros = {
    COMBO: ["diz:/espia", f"combo:#700:22:42:43:{VEZES}", "contas", "onde"],
    FORTE: [f"bater:{FRACO}:10", "bater:#700:15", "contas", "onde"],
    FRACO: ["esperar:30", "onde"],
    BEIRA: ["esperar:45", "onde"],
    ANDA: ["andar:3", "esperar:2", "andar:3", "esperar:3", "onde"],  # 3 é para o X maior
}
with ThreadPoolExecutor(5) as p:
    saidas = dict(zip(roteiros, p.map(lambda n: jogar(n, *roteiros[n]), roteiros)))
time.sleep(3)
if os.environ.get("MOSTRAR"):
    for n, s in saidas.items():
        print(f"--- {n}\n{s}")

combos = [int(l.split()[1]) for l in saidas[COMBO].splitlines() if l.startswith("usei: ")].count(59)
assert combos == VEZES, f"saíram {combos} combos em {VEZES}"
assert re.search(r"segura=0\b", saidas[COMBO]), "a arena dos bonecos devia estar fora da zona segura"
assert "Boneco de treino: não morre" in saidas[COMBO] and "Boneco de treino: não morre" in saidas[FORTE], "faltou o aviso"
print(f"combo: {combos} em {VEZES}")

assert "morreu" not in "".join(saidas.values()), "alguém morreu na arena"
lugares = {n: tuple(map(int, [l for l in s.splitlines() if l.startswith("lugar: ")][-1].split()[1:])) for n, s in saidas.items()}
assert all(lugares[n][:2] == LUGAR[n] for n in (FORTE, FRACO, BEIRA)), lugares
assert lugares[ANDA][0] >= 138, f"não deu para entrar andando pela ponte norte: {lugares[ANDA]}"
assert "xp: " not in "".join(saidas.values()), "o boneco morreu"
assert all("contas: itens 0 " in saidas[n] for n in (COMBO, FORTE)), "caiu item na arena"
assert ganhos() == antes, f"o boneco deu alguma coisa: {antes} e depois {ganhos()}"
print("ok bonecos de treino: combo sai, ninguém se acerta na arena, e nada de experiência, Zen, item ou ponto")
