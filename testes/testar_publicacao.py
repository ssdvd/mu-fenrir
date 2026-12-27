"""Testa o que a publicação faz sozinha: cópia do banco antes de mudar e reinício do jogo depois. Uso: testar_publicacao.py <container do banco> <do jogo> <do backup>

Finge que o banco é o de outra versão e reinicia o mu-online-backup, como num deploy. Reinicia o jogo: só rodar em cópia de teste.
Precisa da imagem do bot (testes/carga).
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

BANCO, JOGO, BACKUP = sys.argv[1:4]
REDE, BOT = os.environ["REDE_BOT"].split(), os.environ.get("IMAGEM_BOT", "mu-online-carga")
SERIAL = json.loads(base64.b64decode(json.loads((Path(__file__).parent.parent / "publico/site/app/estatico/atualizacao/versao.json").read_text())["dados"]))["serial"]
nome, SENHA = "pub" + secrets.token_hex(2), secrets.token_hex(8)


def docker(*args, entrada=None, confere=True):
    r = subprocess.run(["docker", *args], input=entrada, capture_output=True, text=True, encoding="utf-8", timeout=180)
    assert not confere or r.returncode == 0, (r.stdout + r.stderr)[-900:]
    return (r.stdout + (r.stderr if args[0] == "logs" else "")).strip()


def sql(texto):
    return docker("exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-1", "-U", "postgres", "-d", "openmu", entrada=texto)


def ate(condicao, segundos, motivo):
    fim = time.time() + segundos
    while not condicao():
        assert time.time() < fim, motivo
        time.sleep(2)


def subidas():
    return int(docker("inspect", "-f", "{{.RestartCount}}", JOGO)), docker("inspect", "-f", "{{.State.StartedAt}}", JOGO)


def copias():
    return set(docker("exec", BACKUP, "sh", "-c", "ls /backups | grep '^mu-online-antes-.*dump$' || true").split())


def bot(*passos, confere=False):
    ip = docker("inspect", "-f", '{{(index .NetworkSettings.Networks "' + REDE[1] + '").IPAddress}}', JOGO)
    return docker("run", "--rm", "--name", nome, *REDE, "-e", "SERIAL=" + SERIAL, BOT, ip, "45904", "roteiro", nome, SENHA, nome, *passos, confere=confere)


def soma():
    return sql("select soma from site.preparo order by quando desc limit 1")


saudavel = lambda: docker("inspect", "-f", "{{.State.Health.Status}}", JOGO) == "healthy"  # noqa: E731
mapa = lambda: sql(f"""select m."Number" from data."Character" c join config."GameMapDefinition" m on m."Id" = c."CurrentMapId" where c."Name" = '{nome}'""")  # noqa: E731
nova = soma()
assert len(nova) == 64, nova

# 1. Nada mudou: nem cópia nem reinício. É o caso de só o site mudar, ou de a VPS reiniciar.
antes, guardadas = subidas(), copias()
docker("restart", BACKUP)
ate(lambda: docker("exec", BACKUP, "sh", "-c", "test -f /tmp/preparado && echo sim", confere=False) == "sim", 90, "o preparo não terminou")
time.sleep(12)
assert subidas() == antes and copias() == guardadas, "reiniciou ou copiou sem o banco ter mudado"
print("ok sem mudança no banco, nada é copiado e o jogo não reinicia", flush=True)

sql(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{nome}', public.crypt('{SENHA}', public.gen_salt('bf', 6)), '', '', now(), 0, 0, '', false)""")
bot("esperar:2", confere=True)
time.sleep(3)


def viajar(p, fica=100):
    """Entra em Lorencia e vai para outra cidade, o que só chega ao banco quando o jogo salva o personagem."""
    sql(f"""update data."Character" set "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = 0 and "Discriminator" = 0), "PositionX" = 140, "PositionY" = 125 where "Name" = '{nome}';
      update data."ItemStorage" set "Money" = 100000000 where "Id" = (select "InventoryId" from data."Character" where "Name" = '{nome}');
      update data."StatAttribute" s set "Value" = 300 from config."AttributeDefinition" d, data."Character" c where d."Id" = s."DefinitionId" and c."Id" = s."CharacterId"
        and c."Name" = '{nome}' and split_part(d."Designation", '||', 1) = 'Level'""")
    jogo = p.submit(bot, "teleporte:4", f"esperar:{fica}")
    time.sleep(6)
    assert mapa() == "0", "o personagem já estava salvo em outra cidade: o teste não provaria nada"
    return jogo


with ThreadPoolExecutor(1) as p:
    viajar(p, 6).result()
time.sleep(3)
assert mapa() == "2", ("a viagem não funciona nem saindo por bem, então o resto não provaria nada", mapa())

# 2. O Docker pede para o jogo parar, como em todo deploy: ele salva quem está dentro e sai logo, sem esperar ser morto.
with ThreadPoolExecutor(1) as p:
    jogo, inicio = viajar(p), time.time()
    docker("restart", JOGO)
    levou = time.time() - inicio
    docker("rm", "-f", nome, confere=False)  # o robô caiu, mas ainda esperaria o tempo dele
    jogo.result()
assert mapa() == "2", f"o Docker parou o jogo em {levou:.0f} s, e quem estava dentro perdeu o progresso"
assert levou < 9, levou
ate(saudavel, 300, "o jogo não voltou")
print(f"ok parar o jogo pelo Docker salva quem está dentro, em {levou:.0f} s", flush=True)

# 3. Versão nova, com um jogador dentro e a pasta das cópias sem escrita.
antes = subidas()
sql("insert into site.preparo (soma, reiniciar) values ('versao-velha', false)")
docker("exec", "-u", "0", BACKUP, "chmod", "500", "/backups")
try:
    with ThreadPoolExecutor(1) as p:
        jogo = viajar(p)
        docker("restart", BACKUP)
        ate(lambda: "o banco não foi mudado" in docker("logs", "--since", "60s", BACKUP), 60, "não avisou da falha na cópia")
        assert soma() == "versao-velha" and subidas() == antes, "mexeu no banco sem ter a cópia"
        docker("exec", "-u", "0", BACKUP, "chmod", "700", "/backups")
        ate(lambda: subidas() != antes, 90, "o jogo não reiniciou")
        docker("rm", "-f", nome, confere=False)
        jogo.result()
finally:
    docker("exec", "-u", "0", BACKUP, "chmod", "700", "/backups")
print("ok sem conseguir copiar, o banco fica como estava; com a cópia feita, segue sozinho", flush=True)
assert mapa() == "2", ("o reinício perdeu o progresso de quem estava dentro", mapa())
ate(saudavel, 300, "o jogo não voltou")
assert subidas()[0] == antes[0] + 1 and soma() == nova, (antes, subidas(), soma())
(copia,) = copias() - guardadas
dentro = docker("exec", BACKUP, "sh", "-c", f"pg_restore -a -n site -t preparo -f - /backups/{copia}")
assert "versao-velha" in dentro and dentro.count(nova) == 1, dentro
print("ok o jogo reiniciou uma vez, salvou quem estava dentro, e a cópia tem o banco de antes", flush=True)

# 4. De pé outra vez, não entra em ciclo.
depois = subidas()
time.sleep(15)
assert subidas() == depois and saudavel(), "reiniciou de novo"
bot("esperar:1", confere=True)
print("ok depois de reiniciar, o jogo fica de pé e aceita entrar\nTUDO OK")
