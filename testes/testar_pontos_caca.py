"""Testa os Pontos Goblin por caça: parado não ganha; caçando ganha, e o companheiro de grupo por perto também. Uso: testar_pontos_caca.py <container do banco> <do jogo>

Encurta os tempos do plugin para segundos e, no fim, desfaz. Reinicia o jogo duas vezes: só rodar em cópia de teste. Precisa da imagem do bot (testes/carga).
"""
import base64
import json
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path

BANCO, JOGO = sys.argv[1:3]
REDE, BOT = os.environ["REDE_BOT"].split(), os.environ.get("IMAGEM_BOT", "mu-online-carga")
SERIAL = json.loads(base64.b64decode(json.loads((Path(__file__).parent.parent / "publico/site/app/estatico/atualizacao/versao.json").read_text())["dados"]))["serial"]
sufixo, SENHA = secrets.token_hex(2), secrets.token_hex(8)
CACA, JUNTO, PARADO = nomes = ("pca" + sufixo, "pju" + sufixo, "ppa" + sufixo)
NOSSO, DO_OPENMU = "7c0c1e52-54d3-4c0b-9e9e-474f424c494e", "29a6d015-a94b-4f96-a638-6134ddc9ed0c"


def docker(*args, entrada=None):
    r = subprocess.run(["docker", *args], input=entrada, capture_output=True, text=True, encoding="utf-8", timeout=180)
    assert r.returncode == 0, (r.stdout + r.stderr)[-900:]
    return r.stdout.strip()


def sql(texto):
    return docker("exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-1", "-U", "postgres", "-d", "openmu", entrada=texto)


def reiniciar():
    docker("restart", JOGO)
    fim = time.time() + 300
    while docker("inspect", "-f", "{{.State.Health.Status}}", JOGO) != "healthy":
        assert time.time() < fim, "não voltou em 5 minutos"
        time.sleep(3)


def bot(*args):
    ip = docker("inspect", "-f", '{{(index .NetworkSettings.Networks "' + REDE[1] + '").IPAddress}}', JOGO)
    saida = docker("run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, BOT, ip, "45904", *args)
    time.sleep(4)  # o servidor grava a conta um pouco depois de ela sair
    return saida


def pontos(nome):
    return int(sql(f"""select "GoblinPoints" from data."Account" where "LoginName" = '{nome}'"""))


assert sql(f"""select "IsActive" from config."PlugInConfiguration" where "TypeId" = '{DO_OPENMU}'""") == "f", "o do OpenMU, que conta o tempo parado, está ligado"
regras = json.loads(sql(f"""select "CustomConfiguration" from config."PlugInConfiguration" where "TypeId" = '{NOSSO}' and "IsActive" """))
assert regras == {"Pontos": 100, "Minutos": 60, "SemMatar": 5}, regras
sql("".join(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{n}', public.crypt('{SENHA}', public.gen_salt('bf', 6)), '', '', now(), 0, 0, '', false);""" for n in nomes))
try:
    sql(f"""update config."PlugInConfiguration" set "CustomConfiguration" = '{{"Pontos": 7, "Minutos": 0.1, "SemMatar": 0.05}}' where "TypeId" = '{NOSSO}'""")
    reiniciar()
    for n in nomes:  # a primeira entrada cria o personagem
        bot("itens", n, SENHA, n, "esperar:500")
        sql(f"""update data."StatAttribute" s set "Value" = case when split_part(d."Designation", '||', 1) = 'Level' then 300 else 30000 end
            from config."AttributeDefinition" d, data."Character" c where d."Id" = s."DefinitionId" and c."Id" = s."CharacterId" and c."Name" = '{n}'
              and split_part(d."Designation", '||', 1) in ('Level', 'Base Strength', 'Base Vitality', 'Base Agility', 'Current Health');
          update data."Character" set "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = 0 order by "Discriminator" limit 1),
            "PositionX" = 125, "PositionY" = 175 where "Name" = '{n}'""")
    antes = {n: pontos(n) for n in nomes}
    bot("itens", PARADO, SENHA, PARADO, "esperar:20000")
    saida = json.loads(bot("party", SENHA, "30", CACA, JUNTO).splitlines()[-1])
    ganho = {n: pontos(n) - antes[n] for n in nomes}
    print("parado", ganho[PARADO], "| quem caça", ganho[CACA], "| companheiro de grupo, sem bater", ganho[JUNTO], "|", saida)
    assert ganho[PARADO] == 0, "quem ficou parado ganhou pontos"
    assert saida["membros"] == 2 and not any(saida["falhas"]), saida
    # 30 segundos de caça dão no máximo 5 períodos de 6 segundos, mais a folga de entrar e sair.
    assert all(ganho[n] % 7 == 0 and 7 <= ganho[n] <= 49 for n in (CACA, JUNTO)), "a caça não rendeu o que devia"
finally:
    sql(f"""update config."PlugInConfiguration" set "CustomConfiguration" = '{json.dumps(regras)}' where "TypeId" = '{NOSSO}'""")
    reiniciar()
print("TUDO OK")
