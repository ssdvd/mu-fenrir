"""Testa o bônus inicial, o VIP (reset, MU Helper, baús, máquina do caos), o Confessor e o Leo das outras cidades.

Uso: testar_vip.py <container do banco> <container do jogo> [parte...]   (sem nomes, roda tudo)

As contas são criadas direto no banco. Só rodar em cópia de teste. Precisa da imagem do bot (testes/carga).
"""
import base64
import json
import os
import secrets
import subprocess
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BANCO, JOGO = sys.argv[1:3]
IP, REDE = os.environ["IP_BOT"], os.environ.get("REDE_BOT", "").split()
IMAGEM = os.environ.get("IMAGEM_BOT", "mu-online-carga")
SERIAL = json.loads(base64.b64decode(json.loads((Path(__file__).parent.parent / "publico/site/app/estatico/atualizacao/versao.json").read_text())["dados"]))["serial"]
sufixo, SENHA = secrets.token_hex(2), secrets.token_hex(8)
NIVEL, RESETS, A_MAIS = "560931ad-0901-4342-b7f4-fd2e2fcc0563", "89a891a7-f9f9-4ab5-af36-12056e53a5f7", "7c0c1e52-54d3-4c0b-9e9e-4d5552505045"
IS_VIP, CRIACAO = "195474d6-59a2-4033-9c30-8628ecc0097e", "a1b714d3-af71-446a-8c8b-227fab856d58"


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def robo(modo, nome, *resto, entrada=None):
    r = subprocess.run(["docker", "run", "--rm", "-i", *REDE, "-e", "SERIAL=" + SERIAL, IMAGEM, IP, "45902", modo, nome, SENHA, nome, *resto],
                       input=entrada, capture_output=True, text=True, encoding="utf-8", timeout=180)
    assert r.returncode == 0, (r.stdout + r.stderr)[-900:]
    return r.stdout


def jogar(nome, *passos):
    saida = robo("roteiro", nome, *passos)
    time.sleep(1.5)  # o servidor grava o personagem na saída: mudar o banco antes disso seria perdido
    return saida


def bau(nome, *ordens):
    """Modo da janela do baú. Devolve o que cada "ver" mostrou e os avisos."""
    saida = robo("bau", nome, entrada="\n".join(ordens) + "\n")
    assert "falhou" not in saida, saida
    return [json.loads(linha) for linha in saida.splitlines() if linha.startswith("{\"janela")], saida


def criar(nome):
    sql(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
      values (gen_random_uuid(), '{nome}', public.crypt('{SENHA}', public.gen_salt('bf', 6)), '', '', now(), 0, 0, '', false)""")
    return jogar(nome, "esperar:3")


def conta(nome):
    return f"""(select "Id" from data."Account" where "LoginName" = '{nome}')"""


def dele(nome):
    return f"""(select "Id" from data."Character" where "Name" = '{nome}')"""


def ficha(nome):
    """Nível, resets, pontos livres e pontos a mais. -1 é não ter o atributo."""
    v = lambda a: f"""coalesce((select "Value"::int from data."StatAttribute" where "DefinitionId" = '{a}' and "CharacterId" = {dele(nome)}), -1)"""  # noqa: E731
    return tuple(map(int, sql(f"""select {v(NIVEL)}, {v(RESETS)}, "LevelUpPoints", {v(A_MAIS)} from data."Character" where "Name" = '{nome}'""").split("|")))


def por(nome, mapa, x, y, zen=2_000_000_000, nivel=None, **colunas):
    sql(f"""update data."Character" set "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = {mapa} and "Discriminator" = 0), "PositionX" = {x}, "PositionY" = {y}
        {"".join(f', "{c}" = {v}' for c, v in colunas.items())} where "Name" = '{nome}';
      update data."ItemStorage" set "Money" = {zen} where "Id" = (select "InventoryId" from data."Character" where "Name" = '{nome}');""")
    if nivel:
        sql(f"""update data."StatAttribute" set "Value" = {nivel} where "DefinitionId" = '{NIVEL}' and "CharacterId" = {dele(nome)}""")


def zen(nome):
    return int(sql(f"""select "Money" from data."ItemStorage" where "Id" = (select "InventoryId" from data."Character" where "Name" = '{nome}')"""))


def vip(nome, dias):
    sql(f"""delete from data."AccountAttributeGrant" where "AccountId" = {conta(nome)};
      insert into data."AccountAttributeGrant" ("Id", "AttributeId", "AccountId", "Value", "ValidUntil") values
        (gen_random_uuid(), '{IS_VIP}', {conta(nome)}, 1, now() + interval '{dias} days'), (gen_random_uuid(), '{CRIACAO}', {conta(nome)}, 15, now() + interval '{dias} days')""")


def inicial():
    nome = "ini" + sufixo
    s = criar(nome)
    assert ficha(nome) == (1, 5, 2500, 1500) and "Bônus inicial: 2.500 pontos para distribuir e 5 resets" in s, (ficha(nome), s)
    assert "Bônus inicial" not in jogar(nome, "esperar:3") and ficha(nome) == (1, 5, 2500, 1500), ficha(nome)
    # Veteranos: como ficaram os personagens de antes, sem o atributo.
    for antes, pontos, depois, ganha, aviso in ((2, 10, 5, 1500 + 600, "2.100 pontos para distribuir e 5 resets"), (5, 0, 5, 1500, "1.500 pontos para distribuir."), (150, 7, 150, 1500, "1.500 pontos para distribuir.")):
        sql(f"""delete from data."StatAttribute" where "DefinitionId" = '{A_MAIS}' and "CharacterId" = {dele(nome)};
          update data."StatAttribute" set "Value" = {antes} where "DefinitionId" = '{RESETS}' and "CharacterId" = {dele(nome)};
          update data."Character" set "LevelUpPoints" = {pontos} where "Name" = '{nome}'""")
        s = jogar(nome, "esperar:3")
        assert ficha(nome) == (1, depois, pontos + ganha, 1500) and aviso in s, (ficha(nome), s)
        s = jogar(nome, "esperar:3")
        assert ficha(nome) == (1, depois, pontos + ganha, 1500) and "Bônus inicial" not in s, ("repetiu o bônus", ficha(nome))
    return "bônus inicial: novo com 5 resets e 2.500 pontos, veterano sobe para 5 e ganha 1.500, uma vez só"


def reset():
    nome = "res" + sufixo
    criar(nome)
    por(nome, 0, 131, 127, nivel=380)
    s = jogar(nome, "diz:/reset", "falar:371", "sim")
    assert "é só para VIP" in s and "Volte no nível 400" in s and "saída" not in s and ficha(nome)[:2] == (380, 5), (s, ficha(nome))
    vip(nome, 30)
    s = jogar(nome, "diz:/resetinfo", "diz:/reset")
    # Reset 6: 6 x 200 da tabela, 1.500 do bônus e 20 do VIP. Custa 6 milhões.
    assert "Reset 6: nível 380, 6.000.000 de Zen, rende 220 pontos. Total depois: 2.720." in s and "saída" in s, s
    assert ficha(nome) == (10, 6, 2720, 1520) and zen(nome) == 2_000_000_000 - 6_000_000, (ficha(nome), zen(nome))
    vip(nome, -1)
    # Sem VIP, com o Leo de Devias, Noria e Elvenland. Os 20 pontos do VIP continuam.
    for i, (mapa, x, y) in enumerate(((2, 215, 58), (3, 175, 103), (51, 48, 221)), 1):
        por(nome, mapa, x, y, nivel=400)
        s = jogar(nome, "falar:371", "sim")
        assert "saída" in s and ficha(nome) == (10, 6 + i, 2720 + 200 * i, 1520), (mapa, s, ficha(nome))
    return "reset: VIP no 380 por /reset com 10% a mais, normal só com o Leo e no 400, nas quatro cidades"


def confessor():
    nome = "pki" + sufixo
    criar(nome)
    for mapa, x, y in ((0, 133, 125), (2, 218, 57), (3, 170, 103), (51, 52, 221)):
        por(nome, mapa, x, y, 25_000_000, PlayerKillCount=2, State=5, StateRemainingSeconds=3600)
        s = jogar(nome, "diz:/pkclear", "falar:372", "falar:372", "falar:372")
        assert "é só para VIP" in s and "custa 20.000.000 de Zen. Clique de novo" in s and "Seu PK está limpo" in s and "Vá em paz" in s, (mapa, s)
        assert zen(nome) == 5_000_000 and sql(f"""select "PlayerKillCount", "State" from data."Character" where "Name" = '{nome}'""") == "0|3", (mapa, zen(nome))
    por(nome, 0, 133, 125, 9_999_999, PlayerKillCount=1, State=4, StateRemainingSeconds=3600)
    s = jogar(nome, "falar:372", "falar:372")
    assert s.count("Falta Zen") == 2 and zen(nome) == 9_999_999, s
    return "Confessor: diz o preço, cobra no segundo clique e uma vez só, nas quatro cidades"


def helper():
    nome, fora = "hel" + sufixo, "off" + sufixo
    usado = lambda n: int(sql(f"select coalesce(max(segundos), -1) from vip.helper where conta = {conta(n)}"))  # noqa: E731
    with ThreadPoolExecutor(2) as p:
        list(p.map(criar, (nome, fora)))
    for n, falta in ((nome, 8), (fora, 20)):
        por(n, 0, 140, 125)
        sql(f"insert into vip.helper values ({conta(n)}, (now() at time zone 'America/Sao_Paulo')::date, {8 * 3600 - falta})")
    s = jogar(nome, "helper:ligar", "esperar:12", "diz:/vip", "helper:ligar", "esperar:3")
    assert "resta 1 min de 8 h" in s and s.count("Você usou as 8 horas de MU Helper de hoje") == 2 and "resta 0 min de 8 h" in s, s
    assert 8 * 3600 <= usado(nome) <= 8 * 3600 + 5, usado(nome)
    vip(nome, 30)
    s = jogar(nome, "helper:ligar", "esperar:5", "helper:desligar", "esperar:2")
    assert "resta 8 h de 16 h" in s and "Você usou" not in s and 8 * 3600 + 3 <= usado(nome) <= 8 * 3600 + 14, (s, usado(nome))
    # Fora do jogo o tempo continua correndo, e ao acabar o personagem sai.
    s = jogar(fora, "helper:ligar", "esperar:3", "diz:/offlevel", "esperar:1")
    for _ in range(40):
        if usado(fora) >= 8 * 3600:
            break
        time.sleep(1)
    registro = subprocess.run(["docker", "logs", "--since", "3m", JOGO], capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert 8 * 3600 <= usado(fora) <= 8 * 3600 + 5 and f'"{fora}" usou as 8 h de hoje' in registro.stdout + registro.stderr, (s, usado(fora))
    s = jogar(fora, "helper:ligar", "esperar:3")
    assert "Você usou as 8 horas" in s, s
    return "MU Helper: para nas 8 horas do dia, o VIP segue até 16, e o /offlevel gasta as mesmas horas e sai ao acabar"


def baus():
    nome = "bvi" + sufixo
    criar(nome)
    por(nome, 0, 146, 113, 1_000_000)
    sql(f"""insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
      select gen_random_uuid(), c."InventoryId", d."Id", 60 + n, 1, 0, false, 0, 0 from data."Character" c, config."ItemDefinition" d, generate_series(0, 2) n where c."Name" = '{nome}' and d."Group" = 14 and d."Number" = 13""")
    (v,), s = bau(nome, "diz /bau 3", "guardiao", "esperar 700", "ver")
    assert "baú 3 está trancado" in s and (v["aberto"], v["liberados"]) == (1, 2), (v, s)
    vip(nome, 30)
    (v,), s = bau(nome, "diz /bau 4", "guardiao", "esperar 700", "mover 0 60 2 0", "mover 0 61 2 1", "zen guardar 5000", "esperar 700", "ver", "fechar", "esperar 300")
    assert (v["aberto"], v["liberados"], set(v["itens"]), v["zenBau"]) == (4, 5, {"0", "1"}, 5000) and "retirar" not in s, (v, s)
    vip(nome, -1)
    # O 4 ficou só para retirada: nada entra, mudar de lugar dentro dele vale, e o 3 e o 5, vazios, trancam.
    (v, w), s = bau(nome, "diz /bau 3", "diz /bau 5", "diz /bau 4", "guardiao", "esperar 700", "mover 0 62 2 5", "zen guardar 100", "mover 2 1 2 9", "esperar 700", "ver",
                    "mover 2 0 0 60", "zen tirar 5000", "esperar 700", "ver", "fechar", "esperar 300")
    assert "baú 3 está trancado" in s and "baú 5 está trancado" in s and "dá só para retirar" in s, s
    assert (v["aberto"], v["liberados"], set(v["itens"]), v["zenBau"]) == (4, 4, {"0", "9"}, 5000), (v, s)
    assert set(w["itens"]) == {"9"} and w["zenBau"] == 0, w
    # Tirou o último: o baú tranca, e quem estava com ele escolhido volta ao 1.
    bau(nome, "diz /bau 4", "guardiao", "esperar 700", "mover 2 9 0 61", "esperar 500", "fechar", "esperar 300")
    (v,), s = bau(nome, "diz /bau 4", "guardiao", "esperar 700", "ver")
    assert "baú 4 está trancado" in s and (v["aberto"], v["liberados"]) == (1, 2), (v, s)
    assert sql(f"""select count(*) from data."Item" i join data."Character" c on c."InventoryId" = i."ItemStorageId" join config."ItemDefinition" d on d."Id" = i."DefinitionId"
      where c."Name" = '{nome}' and d."Group" = 14 and d."Number" = 13""") == "3", "sumiu joia"
    assert zen(nome) == 1_000_000, zen(nome)
    return "baús: o VIP usa 3 a mais; vencido, os que têm algo só devolvem e depois trancam, sem perder nada"


def maquina():
    chances = sql("""select string_agg(i."Number" || '=' || case when i."Number" in (7, 24, 38, 39) then s."MaximumSuccessPercent" else s."SuccessPercent" end, ' ' order by i."Number")
      from config."ItemCrafting" i join config."SimpleCraftingSettings" s on s."Id" = i."SimpleCraftingSettingsId" where i."Number" in (3, 4, 5, 6, 7, 13, 14, 22, 23, 24, 25, 26, 27, 30, 38, 39, 49, 50)""")
    assert chances == "3=50 4=50 5=60 6=80 7=80 13=50 14=50 22=45 23=45 24=80 25=60 26=40 27=20 30=50 38=50 39=30 49=40 50=40", chances
    nome = "maq" + sufixo
    criar(nome)
    passos = ["falar:238", "maquina:36:0", "maquina:60:4", "maquina:61:5", "maquina:62:6", "esperar:1", "fechar"]
    for dias in (-1, 30):
        por(nome, 3, 179, 102)
        vip(nome, dias)
        sql(f"""delete from data."Item" where "ItemStorageId" = (select "InventoryId" from data."Character" where "Name" = '{nome}');
          insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
          select gen_random_uuid(), c."InventoryId", d."Id", x.casa, case when x.g = 0 then 20 else 1 end, x.nivel, false, 0, 0
          from data."Character" c, (values (0, 0, 9, 36), (12, 15, 0, 60), (14, 13, 0, 61), (14, 14, 0, 62)) x(g, n, nivel, casa)
          join config."ItemDefinition" d on d."Group" = x.g and d."Number" = x.n where c."Name" = '{nome}'""")
        s = jogar(nome, *passos)
        assert ("Chance com o VIP: 65%." in s) == (dias > 0) and s.count("Chance com o VIP") == (dias > 0), s
    return "máquina do caos: chances novas no banco, e o VIP com 65% no +10"


partes = [inicial, reset, confessor, helper, baus, maquina]
falhas = 0
with ThreadPoolExecutor(int(os.environ.get("AO_MESMO_TEMPO", 2))) as p:  # o helper usa duas contas, e o limite por IP é de três
    for tarefa in [p.submit(f) for f in partes if not sys.argv[3:] or f.__name__ in sys.argv[3:]]:
        try:
            print("ok", tarefa.result(), flush=True)
        except Exception as e:  # mostra todas as falhas de uma vez
            falhas += 1
            traceback.print_exception(e, limit=-1)
print("TUDO OK" if not falhas else f"{falhas} falha(s)")
sys.exit(bool(falhas))
