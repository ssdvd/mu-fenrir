"""Testa quem sai por inatividade: parado sai; falando, com o MU Helper ligado ou da equipe, fica. Uso: testar_inatividade.py <container do banco> <do jogo>

Encurta o prazo do plugin para segundos e, no fim, desfaz. Reinicia o jogo duas vezes: só rodar em cópia de teste. Precisa da imagem do bot (testes/carga).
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

BANCO, JOGO = sys.argv[1:3]
REDE, BOT = os.environ["REDE_BOT"].split(), os.environ.get("IMAGEM_BOT", "mu-online-carga")
SERIAL = json.loads(base64.b64decode(json.loads((Path(__file__).parent.parent / "publico/site/app/estatico/atualizacao/versao.json").read_text())["dados"]))["serial"]
sufixo, SENHA = secrets.token_hex(2), secrets.token_hex(8)
PLUGIN = "7c0c1e52-54d3-4c0b-9e9e-494e41544956"
ESPERA = 40
CASOS = {  # nome: (modo do robô, passos, se deve sair)
    "ipa" + sufixo: ("itens", [f"esperar:{ESPERA * 1000}"], True),
    "ifa" + sufixo: ("itens", ["dizer:oi", "esperar:5000"] * (ESPERA // 5), False),
    "igm" + sufixo: ("itens", [f"esperar:{ESPERA * 1000}"], False),
    "ihe" + sufixo: ("roteiro", ["helper:ligar", f"esperar:{ESPERA}"], False),
}


def docker(*args, entrada=None, confere=True):
    r = subprocess.run(["docker", *args], input=entrada, capture_output=True, text=True, encoding="utf-8", timeout=180)
    assert not confere or r.returncode == 0, (r.stdout + r.stderr)[-900:]
    return r.stdout.strip() + ("" if args[0] != "logs" else r.stderr)


def sql(texto):
    return docker("exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-1", "-U", "postgres", "-d", "openmu", entrada=texto)


def reiniciar():
    docker("restart", JOGO)
    fim = time.time() + 300
    while docker("inspect", "-f", "{{.State.Health.Status}}", JOGO) != "healthy":
        assert time.time() < fim, "não voltou em 5 minutos"
        time.sleep(3)


def bot(modo, nome, *passos, confere=True):
    ip = docker("inspect", "-f", '{{(index .NetworkSettings.Networks "' + REDE[1] + '").IPAddress}}', JOGO)
    return docker("run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, BOT, ip, "45904", modo, nome, SENHA, nome, *passos, confere=confere)


regras = json.loads(sql(f"""select "CustomConfiguration" from config."PlugInConfiguration" where "TypeId" = '{PLUGIN}' and "IsActive" """))
assert regras == {"Minutos": 15, "Aviso": 2}, regras
sql("".join(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{n}', public.crypt('{SENHA}', public.gen_salt('bf', 6)), '', '', now(), 0, 0, '', false);""" for n in CASOS))
try:
    sql(f"""update config."PlugInConfiguration" set "CustomConfiguration" = '{{"Minutos": 0.3, "Aviso": 0.15}}' where "TypeId" = '{PLUGIN}'""")
    reiniciar()
    with ThreadPoolExecutor(3) as p:  # a primeira entrada cria o personagem; são 3 contas por IP, então a da equipe vai depois
        list(p.map(lambda n: bot("itens", n, "esperar:500"), list(CASOS)[:3]))
    bot("itens", list(CASOS)[3], "esperar:500")
    time.sleep(3)
    sql("".join(f"""update data."StatAttribute" s set "Value" = 300 from config."AttributeDefinition" d, data."Character" c where d."Id" = s."DefinitionId" and c."Id" = s."CharacterId"
          and c."Name" = '{n}' and split_part(d."Designation", '||', 1) = 'Level';
        update data."ItemStorage" set "Money" = 100000000 where "Id" = (select "InventoryId" from data."Character" where "Name" = '{n}');""" for n in CASOS))
    sql(f"""update data."Character" set "CharacterStatus" = 32 where "Name" = 'igm{sufixo}'""")
    nomes = list(CASOS)
    for grupo in (nomes[:2], nomes[2:]):
        with ThreadPoolExecutor(2) as p:
            list(p.map(lambda n: bot(CASOS[n][0], n, *CASOS[n][1], confere=False), grupo))
    registro = docker("logs", "--since", "10m", JOGO)
    saiu = {n: f'"{n}" saiu depois de' in registro for n in nomes}
    print(saiu)
    assert saiu == {n: c[2] for n, c in CASOS.items()}, "não saiu quem devia, ou saiu quem não devia"
finally:
    sql(f"""update config."PlugInConfiguration" set "CustomConfiguration" = '{json.dumps(regras)}' where "TypeId" = '{PLUGIN}'""")
    reiniciar()
print("TUDO OK")
