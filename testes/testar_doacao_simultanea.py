"""Testa vários avisos do mesmo pagamento do Mercado Pago ao mesmo tempo: as Fenrir Coins e o VIP entram uma vez só, e o estorno também sai uma vez.

Uso: testar_doacao_simultanea.py <container do banco>. Cria uma conta de teste: só rodar em cópia de teste. Precisa da imagem do robô.
"""
import base64
import json
import os
import secrets
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BANCO, SENHA, JOGADOR = sys.argv[1], secrets.token_hex(8), "doa" + secrets.token_hex(2)
manifesto = Path(__file__).parent.parent / "publico/site/app/estatico/atualizacao/versao.json"
SERIAL = json.loads(base64.b64decode(json.loads(manifesto.read_text())["dados"]))["serial"]
AO_MESMO_TEMPO = 12


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def avisar(evento, hora):
    """Todas as conexões esperam o mesmo instante antes de avisar."""
    return sql(f"""select pg_sleep(greatest(0, extract(epoch from timestamptz '{hora}' - clock_timestamp())));
      select coalesce(site.doacao_mercado_pago({numero}, '{pedido}', '{evento}', 4000), 'nada')""").split()[-1]


def saldo():
    return tuple(map(int, sql(f"""select coalesce(max(m.coins), 0), (select count(*) from loja.doacoes where id = {numero} and situacao = 'confirmada')
      from mercado.contas m join data."Account" a on a."Id" = m.conta where a."LoginName" = '{JOGADOR}'""").split("|")))


sql(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{JOGADOR}', public.crypt('{SENHA}', public.gen_salt('bf', 6)), '', '', now(), 0, 0, '', false)""")
r = subprocess.run(["docker", "run", "--rm", *os.environ.get("REDE_BOT", "").split(), "-e", "SERIAL=" + SERIAL, os.environ.get("IMAGEM_BOT", "mu-online-carga"),
                    os.environ["IP_BOT"], "45904", "comandos", JOGADOR, SENHA, JOGADOR], capture_output=True, text=True, encoding="utf-8", timeout=90)
assert r.returncode == 0, (r.stdout + r.stderr)[-600:]
numero, ganho = map(int, sql(f"select numero, ganho from site.doacao_abrir('{JOGADOR}', 40)").split("|"))
pedido = "PROVA" + secrets.token_hex(6)
sql(f"select site.doacao_pedido({numero}, 40, '{pedido}')")
for evento, situacao, esperado in (("pago", "confirmada", (ganho, 1)), ("estornado", "estornada", (0, 0))):
    hora = sql("select clock_timestamp() + interval '6 seconds'")
    with ThreadPoolExecutor(AO_MESMO_TEMPO) as p:
        respostas = list(p.map(lambda _: avisar(evento, hora), range(AO_MESMO_TEMPO)))
    assert sorted(respostas) == sorted([situacao] + ["nada"] * (AO_MESMO_TEMPO - 1)), respostas
    assert saldo() == esperado, (evento, saldo(), esperado)
    print(f"ok {evento}: {AO_MESMO_TEMPO} avisos ao mesmo tempo, um só valeu")
assert avisar("pago", "2000-01-01") == "nada" and saldo() == (0, 0), "pagou de novo depois do estorno"


def dias_de_vip():
    return sql(f"""select coalesce(string_agg(round(extract(epoch from g."ValidUntil" - now()) / 86400)::text, ' '), '') from data."AccountAttributeGrant" g
      join data."Account" a on a."Id" = g."AccountId" where a."LoginName" = '{JOGADOR}'""")


numero, pedido = int(sql(f"select site.vip_abrir('{JOGADOR}', 40, 30)")), "PROVA" + secrets.token_hex(6)
sql(f"select site.doacao_pedido({numero}, 40, '{pedido}')")
for evento, situacao, esperado in (("pago", "confirmada", "30 30"), ("estornado", "estornada", "0 0")):
    hora = sql("select clock_timestamp() + interval '6 seconds'")
    with ThreadPoolExecutor(AO_MESMO_TEMPO) as p:
        respostas = list(p.map(lambda _: avisar(evento, hora), range(AO_MESMO_TEMPO)))
    assert sorted(respostas) == sorted([situacao] + ["nada"] * (AO_MESMO_TEMPO - 1)), respostas
    assert dias_de_vip().replace("-0", "0") == esperado and saldo()[0] == 0, (evento, dias_de_vip(), saldo())
    print(f"ok VIP {evento}: {AO_MESMO_TEMPO} avisos ao mesmo tempo, um só valeu, sem Fenrir Coins")
print("TUDO OK")
