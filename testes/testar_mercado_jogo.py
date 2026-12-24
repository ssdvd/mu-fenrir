"""Testa o mercado com jogadores entrando e saindo de verdade. Uso: testar_mercado_jogo.py <container do banco> <url do site>

As contas são criadas direto no banco (não gastam o limite de cadastros). Só rodar em cópia de teste. Precisa da imagem do bot (testes/carga).
"""
import base64
import http.cookiejar
import json
import os
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BANCO, SITE = sys.argv[1], sys.argv[2].rstrip("/")
IP, REDE, BOT = os.environ["IP_BOT"], os.environ.get("REDE_BOT", "").split(), os.environ.get("IMAGEM_BOT", "mu-online-carga")
manifesto = Path(__file__).parent.parent / "publico/site/app/estatico/atualizacao/versao.json"
SERIAL = json.loads(base64.b64decode(json.loads(manifesto.read_text())["dados"]))["serial"]
sufixo, SENHA = secrets.token_hex(2), secrets.token_hex(8)
ANA, BIA, GM = "ana" + sufixo, "bia" + sufixo, "eqp" + sufixo


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def bot(modo, conta, *resto):
    """'entrar' devolve a resposta do login (1 entrou, 3 conta em uso). 'comandos' joga por um segundo a cada comando e devolve os avisos."""
    r = subprocess.run(["docker", "run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, BOT, IP, "45904", modo, conta, SENHA, *resto],
                       capture_output=True, text=True, encoding="utf-8", timeout=90)
    assert r.returncode == 0, r.stderr[-600:]
    return r.stdout.strip()


class Navegador:
    def __init__(self, conta):
        self.abrir = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())).open
        assert self.pedir("entrar", {"usuario": conta, "senha": SENHA})[0] == 200

    def pedir(self, caminho, dados=None):
        req = urllib.request.Request(f"{SITE}/api/{caminho}", None if dados is None else json.dumps(dados).encode(), {"Content-Type": "application/json", "Origin": SITE})
        try:
            with self.abrir(req, timeout=30) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def conta(self):
        codigo, c = self.pedir("mercado/conta")
        assert codigo == 200, c
        return c

    def saldo(self):
        c = self.conta()["carteira"]
        return c["bencao"], c["alma"], c["coins"]

    def itens(self, lugar):
        return [i["id"] for i in self.conta()["itens"] if i["lugar"] == lugar]


sql("\n".join(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{c}', public.crypt('{SENHA}', public.gen_salt('bf', 8)), '', '', now(), {estado}, 0, '', false);""" for c, estado in ((ANA, 0), (BIA, 0), (GM, 2))))
with ThreadPoolExecutor(3) as p:  # a primeira entrada cria o personagem, com o nome da conta
    list(p.map(lambda c: bot("comandos", c, c), (ANA, BIA, GM)))
sql(f"""update data."Character" set "CharacterStatus" = 32 where "Name" = '{GM}';
do $$ declare c text; v uuid; begin foreach c in array array['{ANA}', '{BIA}'] loop
  v := gen_random_uuid(); insert into data."ItemStorage" ("Id", "Money") values (v, 0); update data."Account" set "VaultId" = v where "LoginName" = c;
  insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
    select gen_random_uuid(), v, d."Id", x.casa, 20, x.nivel, false, 0, 0 from (values (8, 1, 9, 0), (12, 30, 2, 16), (12, 31, 2, 17), (14, 13, 0, 18)) x(g, n, nivel, casa)
    join config."ItemDefinition" d on d."Group" = x.g and d."Number" = x.n;
end loop; end $$;""")
ana, bia = Navegador(ANA), Navegador(BIA)
print("ok três contas jogaram, saíram, e os jogadores entraram no site")

armadura, joias = ana.itens("bau")[0], ana.itens("bau")[1:]
with ThreadPoolExecutor(8) as p:
    jogando = p.submit(bot, "comandos", ANA, ANA, *["oi"] * 14)
    while "Saia do jogo" not in ana.pedir("mercado/guardar", {"itens": [str(uuid.uuid4())]})[1]["detail"]:
        time.sleep(.5)
        assert not jogando.done(), "a conta em jogo não foi percebida"
    codigo, corpo = ana.pedir("mercado/guardar", {"itens": joias})
    assert codigo == 409 and len(ana.itens("bau")) == 4, corpo
    print("ok em jogo, o baú não é mexido")
    jogando.result()

    # Dois depósitos iguais ao mesmo tempo: as joias entram uma vez só.
    r = list(p.map(lambda _: ana.pedir("mercado/guardar", {"itens": joias})[0], range(4)))
    assert r.count(200) == 1 and ana.saldo() == (31, 30, 0), (r, ana.saldo())
    print("ok depósito repetido conta uma vez")

    # Com a carteira presa por outra transação, a operação demora e o login precisa esperar do lado de fora.
    preso = p.submit(sql, f"""begin; select from mercado.contas where conta = (select "Id" from data."Account" where "LoginName" = '{ANA}') for update; select pg_sleep(8); commit""")
    while sql("select count(*) from pg_stat_activity where query like '%pg_sleep(8)%' and wait_event = 'PgSleep'") == "0":
        assert not preso.done()
    venda = p.submit(ana.pedir, "mercado/vender", {"item": armadura, "bencao": 30, "alma": 30})
    while sql("select count(*) from pg_stat_activity where application_name = 'mercado' and wait_event_type = 'Lock'") == "0":
        assert not venda.done(), venda.result()
    entrada = bot("entrar", ANA)
    assert not venda.done(), "a operação acabou antes do login; o teste não provou nada"
    assert entrada != "1", "a conta entrou no jogo durante a operação no baú"
    codigo, anuncio = venda.result()
    assert codigo == 200, anuncio
    assert bot("entrar", ANA) == "1", "a conta ficou presa depois da operação"
    print("ok ninguém entra no jogo durante a operação, e depois entra")

    assert bia.pedir("mercado/guardar", {"itens": bia.itens("bau")[1:]})[0] == 200
    jogando = p.submit(bot, "comandos", BIA, BIA, *["oi"] * 14)
    while "Saia do jogo" not in bia.pedir("mercado/guardar", {"itens": [str(uuid.uuid4())]})[1]["detail"]:
        assert not jogando.done()
        time.sleep(.5)
    compra = {"anuncio": anuncio["anuncio"], "bencao": 30, "alma": 30}
    r = list(p.map(lambda _: bia.pedir("mercado/comprar", compra)[0], range(3)))
    assert r.count(200) == 1 and bia.itens("guardado") == [armadura] and ana.saldo() == (61, 60, 0), (r, ana.saldo())
    print("ok compra com o jogador online, uma vez só")

    avisos = bot("comandos", GM, GM, f"/coins {BIA} 50 vencedor do evento", f"/coins {ANA} 7 fora do jogo", f"/coins ninguem 5 teste", f"/coins {BIA} muito teste", "/coinsmapa 3 participou do evento")
    dela = jogando.result()
assert f"{BIA}: +50 Fenrir Coins" in avisos and "Personagem não encontrado" in avisos and "número inteiro" in avisos, avisos
assert "Você ganhou 50 Fenrir Coins" in dela and "Você ganhou 3 Fenrir Coins" in dela, dela
assert bia.saldo()[2] == 53 and ana.saldo()[2] == 7, (bia.saldo(), ana.saldo())
bot("comandos", ANA, ANA, f"/coins {ANA} 1000 golpe", "/coinsmapa 1000 golpe")
assert ana.saldo()[2] == 7, "jogador comum criou Fenrir Coins"
registro = bot("comandos", GM, GM, f"/coinsregistro {BIA}", f"/coins {BIA} -3 engano")
assert f"{BIA} +50, vencedor do evento ({GM})" in registro and f"{BIA} +3, participou do evento ({GM})" in registro and ANA not in registro, registro
assert bia.saldo()[2] == 50 and "Nenhuma entrega" not in bot("comandos", GM, GM, "/coinsregistro")
print("ok /coins e /coinsmapa só para a equipe, com aviso e registro")

fase = sql("select fase from fases.estado")
avisos = bot("comandos", GM, GM, "/fase", "/fase 2", "/fase 99", "/fase dois")
assert f"Fase atual: {fase} " in avisos and "Fase 2 " in avisos and "vai de 1 a" in avisos and "Use: /fase" in avisos, avisos
bot("comandos", ANA, ANA, "/fase 3")
assert sql("select fase || ' ' || quem from fases.estado") == f"2 {GM}", "jogador comum mudou a fase, ou a da equipe não valeu"
sql(f"select fases.aplicar({fase}, 'teste')")
print("ok /fase mostra e muda a fase, só para a equipe")

codigo, corpo = bia.pedir("mercado/sacar-item", {"item": armadura})
assert codigo == 200, corpo
bot("comandos", BIA, BIA)
assert armadura in bia.itens("bau") and not bia.itens("guardado"), "o item sumiu depois de entrar no jogo"
assert sql(f"""select count(*) from mercado.contas c cross join lateral (select sum(bencao) b, sum(alma) a, sum(coins) f from mercado.extrato e where e.conta = c.conta) s
  where (c.bencao, c.alma, c.coins) is distinct from (s.b, s.a, s.f)""") == "0"
print("ok item comprado está no baú do jogo, e o extrato bate com os saldos")
sql(f"""update data."Account" set "State" = 0 where "LoginName" = '{GM}'""")
print("TUDO OK")
