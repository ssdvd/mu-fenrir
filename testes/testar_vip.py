"""Testa o bônus inicial, o VIP (Odin, reset, MU Helper, baús, máquina do caos, joias, poção, mercado), o Confessor e o Leo das outras cidades.

Uso: testar_vip.py <container do banco> <container do jogo> [parte...]   (sem nomes, roda tudo)

As contas são criadas direto no banco. Só rodar em cópia de teste. Precisa da imagem do bot (testes/carga).
"""
import ast
import base64
import json
import os
import re
import secrets
import subprocess
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean

BANCO, JOGO = sys.argv[1:3]
IP, REDE = os.environ["IP_BOT"], os.environ.get("REDE_BOT", "").split()
IMAGEM = os.environ.get("IMAGEM_BOT", "mu-online-carga")
SERIAL = json.loads(base64.b64decode(json.loads((Path(__file__).parent.parent / "publico/site/app/estatico/atualizacao/versao.json").read_text())["dados"]))["serial"]
sufixo, SENHA = secrets.token_hex(2), secrets.token_hex(8)
NIVEL, RESETS, A_MAIS = "560931ad-0901-4342-b7f4-fd2e2fcc0563", "89a891a7-f9f9-4ab5-af36-12056e53a5f7", "7c0c1e52-54d3-4c0b-9e9e-4d5552505045"
IS_VIP, XP = "195474d6-59a2-4033-9c30-8628ecc0097e", "d48a9d05-533a-4556-9fc3-f71c8bec4b8e"


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def robo(modo, nome, *resto, entrada=None):
    r = subprocess.run(["docker", "run", "--rm", "-i", *REDE, "-e", "SERIAL=" + SERIAL, IMAGEM, IP, "45904", modo, nome, SENHA, nome, *resto],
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


def criar(nome, antes=""):
    """Cria a conta e entra uma vez, que é quando o personagem nasce. "antes" é o SQL que tem de valer já nessa entrada."""
    sql(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
      values (gen_random_uuid(), '{nome}', public.crypt('{SENHA}', public.gen_salt('bf', 6)), '', '', now(), 0, 0, '', false); {antes}""")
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
        (gen_random_uuid(), '{IS_VIP}', {conta(nome)}, 1, now() + interval '{dias} days'), (gen_random_uuid(), '{XP}', {conta(nome)}, 0.25, now() + interval '{dias} days')""")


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
    nome, fora, fim = (x + sufixo for x in ("hel", "off", "hfi"))
    usado = lambda n: int(sql(f"select coalesce(max(segundos), -1) from vip.helper where conta = {conta(n)}"))  # noqa: E731
    # O servidor lê o tempo usado na primeira entrada da conta e guarda na memória: tem de estar no banco antes dela.
    faltam = {nome: 8, fora: 20, fim: 15 * 60 + 8}
    gastar = lambda n: f"insert into vip.helper values ({conta(n)}, (now() at time zone 'America/Sao_Paulo')::date, {8 * 3600 - faltam[n]})"  # noqa: E731
    with ThreadPoolExecutor(3) as p:
        list(p.map(lambda n: criar(n, gastar(n)), faltam))
    for n in faltam:
        por(n, 0, 140, 125)
    s = jogar(nome, "helper:ligar", "esperar:12", "diz:/vip", "helper:ligar", "esperar:3")
    assert "resta 1 min de 8 h" in s and s.count("Você usou as 8 horas de MU Helper de hoje") == 2 and "resta 0 min de 8 h" in s, s
    assert 8 * 3600 <= usado(nome) <= 8 * 3600 + 5, usado(nome)
    vip(nome, 30)
    s = jogar(nome, "helper:ligar", "esperar:5", "helper:desligar", "esperar:2")
    assert "resta 8 h de 16 h" in s and "Você usou" not in s and 8 * 3600 + 3 <= usado(nome) <= 8 * 3600 + 14, (s, usado(nome))
    # O painel recebe o tempo que resta, e o aviso sai uma vez, ao passar dos 15 minutos com ele ligado.
    assert re.search(r"tela: vip 1 poção 50 helper 480 de 16", s) and "Faltam" not in s, s
    s = jogar(fim, "helper:ligar", "esperar:14", "helper:desligar", "esperar:2", "helper:ligar", "esperar:3")
    assert s.count("Faltam 15 min de MU Helper hoje") == 1 and "helper 16 de 8" in s and "helper 15 de 8" in s, s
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


def mochila(nome, itens):
    """Troca tudo o que há na mochila. itens = (grupo, número, nível, casa, durabilidade, com sorte)."""
    linhas = ", ".join(f"({g}, {n}, {nivel}, {casa}, {dura}, {str(sorte).lower()})" for g, n, nivel, casa, dura, sorte in itens)
    sql(f"""delete from data."Item" where "ItemStorageId" = (select "InventoryId" from data."Character" where "Name" = '{nome}');
      create temp table novos as select gen_random_uuid() id, d."Id" def, x.* from (values {linhas}) x(g, n, nivel, casa, dura, sorte) join config."ItemDefinition" d on d."Group" = x.g and d."Number" = x.n;
      insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
        select n.id, c."InventoryId", n.def, n.casa, n.dura, n.nivel, false, 0, 0 from novos n, data."Character" c where c."Name" = '{nome}';
      insert into data."ItemOptionLink" ("Id", "ItemOptionId", "ItemId", "Level", "Index") select gen_random_uuid(), o."Id", n.id, 0, 0 from novos n
        join config."ItemDefinitionItemOptionDefinition" l on l."ItemDefinitionId" = n.def join config."IncreasableItemOption" o on o."ItemOptionDefinitionId" = l."ItemOptionDefinitionId"
        join config."ItemOptionType" t on t."Id" = o."OptionTypeId" and t."Name" like 'Luck%' where n.sorte""")


ESCADA = {3: (60, 75), 4: (55, 65), 22: (50, 55), 23: (45, 50), 49: (40, 45), 50: (35, 40)}  # combinação: normal e VIP


def maquina():
    chances = sql("""select string_agg(i."Number" || '=' || case when i."Number" in (7, 24, 38, 39) then s."MaximumSuccessPercent" else s."SuccessPercent" end, ' ' order by i."Number")
      from config."ItemCrafting" i join config."SimpleCraftingSettings" s on s."Id" = i."SimpleCraftingSettingsId" where i."Number" in (3, 4, 5, 6, 7, 13, 14, 22, 23, 24, 25, 26, 27, 38, 39, 49, 50)""")
    servidor = {int(a): int(b) for a, b in (x.split("=") for x in chances.split())}
    # O que a janela mostra ao jogador normal sai do gerar-pacote.py: tem de ser o mesmo do servidor.
    fonte = (Path(__file__).parent.parent / "launcher/gerar-pacote.py").read_text(encoding="utf-8")
    janela = {k: v for nome in ("CHANCES", "APRIMORAR") for k, v in ast.literal_eval(re.search(rf"^{nome} = (.+)$", fonte, re.M)[1]).items()}
    assert servidor == janela and {k: v[0] for k, v in ESCADA.items()} == {k: janela[k] for k in ESCADA}, (servidor, janela)
    nome = "maq" + sufixo
    criar(nome)
    vistas = 0
    for vip_, sorte in ((False, False), (False, True), (True, False), (True, True)):
        por(nome, 3, 179, 102)
        vip(nome, 30 if vip_ else -1)
        # Seis facas de +9 a +14 nas duas primeiras linhas, e embaixo as joias de cada uma: 1 do Caos e de 1 a 6 da Bênção e da Alma.
        itens, passos, casa = [], ["falar:238"], 28
        for i, combinacao in enumerate(ESCADA):
            itens.append((0, 0, 9 + i, 12 + i, 20, sorte))
            passos.append(f"maquina:{12 + i}:0")
            for lugar, joia in enumerate([(12, 15)] + [(14, 13)] * (i + 1) + [(14, 14)] * (i + 1), 16):
                itens.append((*joia, 0, casa, 1, False))
                passos.append(f"maquina:{casa}:{lugar}")
                casa += 1
            passos += [f"combinar:{combinacao}", f"devolver:0:{12 + i}"]
        assert casa <= 76
        mochila(nome, itens)
        desde = sql("select now()")
        s = jogar(nome, *passos, "fechar")
        registro = subprocess.run(["docker", "logs", "--since", desde.replace(" ", "T")[:19] + "Z", JOGO], capture_output=True, text=True, encoding="utf-8", errors="replace")
        reais = [int(x) for x in re.findall(r"Crafting success chance: (\d+)", registro.stdout + registro.stderr)]
        esperadas = [v[vip_] + 10 * sorte for v in ESCADA.values()]
        assert reais == esperadas, ("a chance usada pelo servidor", vip_, sorte, reais, esperadas, s)
        # O último número que a janela recebeu antes de cada combinação, somado ao que ela calcula sozinha.
        somas = [int(re.findall(r"soma: (\d+)", parte)[-1]) for parte in s.split("> combinar:")[:-1]]
        na_tela = [janela[c] + 10 * sorte + soma for c, soma in zip(ESCADA, somas)]
        assert na_tela == reais, ("a janela mostra outra chance", vip_, sorte, na_tela, reais)
        vistas += len(reais)
    return f"máquina do caos: {vistas} combinações do +10 ao +15, e a chance usada é a que a janela mostra"


def joias():
    """Muitas tentativas de cada joia. É sorteio: a margem é larga, mas separa as chances novas das de fábrica do OpenMU."""
    N, RODADAS = 20, 4
    # Joia, item em que se usa (faca com sorte ou anel), o que conta como sucesso, chance normal e do VIP, já com a sorte.
    casos = {"alma": (14, (0, 0), True, """i."Level" = 1""", 50, 60), "vida": (16, (0, 0), False, "exists (select from data.\"ItemOptionLink\" l where l.\"ItemId\" = i.\"Id\")", 30, 50),
             "harmonia": (42, (0, 0), False, "exists (select from data.\"ItemOptionLink\" l where l.\"ItemId\" = i.\"Id\")", 30, 50)}
    nomes = [n + sufixo for n in ("jnn", "jvv")]
    for n in nomes:
        criar(n)

    def rodar(vip_):
        nome, acertos = nomes[vip_], {}
        vip(nome, 30 if vip_ else -1)
        for joia, (numero, (g, n), sorte, sucesso, *_) in casos.items():
            for _ in range(RODADAS):
                facas = [12 + 16 * (k // 8) + k % 8 for k in range(N)]
                soltas = [c for c in range(12, 76) if c not in facas and c - 8 not in facas][:N]
                mochila(nome, [(g, n, 0, c, 20, sorte) for c in facas] + [(14, numero, 0, c, 1, False) for c in soltas])
                jogar(nome, *(f"usar:{j}:{f}" for j, f in zip(soltas, facas)))
                sobra, certos = map(int, sql(f"""select count(*) filter (where d."Group" = 14), count(*) filter (where d."Group" = 0 and {sucesso}) from data."Item" i
                  join config."ItemDefinition" d on d."Id" = i."DefinitionId" join data."Character" c on c."InventoryId" = i."ItemStorageId" where c."Name" = '{nome}'""").split("|"))
                assert sobra == 0, (joia, "sobraram joias sem usar", sobra)
                acertos[joia] = acertos.get(joia, 0) + certos
        return acertos

    with ThreadPoolExecutor(2) as p:
        normal, do_vip = p.map(rodar, (False, True))
    total = N * RODADAS
    for joia, (*_, a, b) in casos.items():
        for quem, certos, chance in (("normal", normal[joia], a / 100), ("VIP", do_vip[joia], b / 100)):
            margem = 3.7 * (chance * (1 - chance) / total) ** .5
            assert abs(certos / total - chance) <= margem, (joia, quem, certos, total, chance)
    return "joias: " + ", ".join(f"{j} {100 * normal[j] // total}% e VIP {100 * do_vip[j] // total}%" for j in casos) + f", em {total} tentativas cada"


def pocao():
    normal, dono = "pon" + sufixo, "pov" + sufixo
    for n in (normal, dono):
        criar(n)
    vip(dono, 30)

    def ferido(nome, *passos, itens=((14, 3, 0, 12, 10, False), (14, 6, 0, 13, 10, False), (14, 70, 0, 14, 10, False))):
        """Entra com 10 de vida e 10 poções de cada, e devolve quantas sobraram (vida, mana) e o que apareceu."""
        por(nome, 0, 140, 125)
        mochila(nome, itens)
        sql(f"""update data."StatAttribute" s set "Value" = 10 from config."AttributeDefinition" d where d."Id" = s."DefinitionId" and s."CharacterId" = {dele(nome)}
          and split_part(d."Designation", '||', 1) in ('Current Health', 'Current Mana')""")
        s = jogar(nome, *passos, "esperar:5")
        return tuple(map(int, sql(f"""select string_agg(i."Durability"::int::text, '|' order by d."Number") from data."Item" i join config."ItemDefinition" d on d."Id" = i."DefinitionId"
          join data."Character" c on c."InventoryId" = i."ItemStorageId" where c."Name" = '{nome}'""").split("|"))), s

    sobra, s = ferido(normal, "diz:/pocao 80")
    assert sobra == (10, 10, 10) and "é só para VIP" in s and "tela: vip 0 poção 50" in s, (sobra, s)
    sobra, s = ferido(dono, "diz:/pocao")
    assert sobra[0] < 10 and sobra[2] == 10 and "menos de 50%" in s, (sobra, s)
    bebidas = 10 - sobra[0]
    # Organizar no meio: as poções mudam de lugar, e ele continua bebendo só delas. A joia e a de elite ficam onde a poção estava ou perto.
    sobra, s = ferido(dono, "diz:/organizar", "esperar:2", "diz:/organizar", itens=((14, 13, 0, 70, 1, False), (14, 70, 0, 71, 10, False), (14, 3, 0, 50, 10, False), (14, 6, 0, 45, 10, False)))
    assert "Inventário organizado" in s and sobra[0] < 10 and sobra[2:] == (1, 10), (sobra, s)
    s = jogar(dono, "diz:/pocao 0")
    assert "desligada" in s and "tela: vip 1 poção 50" in s and "tela: vip 1 poção 0 " in s, s
    sobra, s = ferido(dono)
    assert sobra == (10, 10, 10), (sobra, s)
    return f"poção automática: o VIP bebeu {bebidas} de vida sozinho e não tocou nas de elite; o normal não bebe, e /pocao 0 desliga"


def experiencia():
    """O mesmo monstro (Hound, em Lorencia), sem o bônus de novato: o VIP ganha 500x contra 400x."""
    nomes = {n + sufixo: lugar for n, lugar in (("xpn", (125, 175)), ("xpv", (174, 138)))}
    for n, (x, y) in nomes.items():
        criar(n)
        por(n, 0, x, y, nivel=300)
        sql(f"""update data."StatAttribute" s set "Value" = 30000 from config."AttributeDefinition" d where d."Id" = s."DefinitionId" and s."CharacterId" = {dele(n)}
            and split_part(d."Designation", '||', 1) in ('Base Strength', 'Base Vitality', 'Base Agility', 'Current Health');
          delete from data."StatAttribute" where "DefinitionId" = '7c0c1e52-54d3-4c0b-9e9e-4d5552424e30' and "CharacterId" = {dele(n)}""")
    normal, dono = nomes
    vip(dono, 30)
    with ThreadPoolExecutor(2) as p:
        medias = [mean(int(x) for x in re.findall(r"xp: 1 (\d+)", s)) for s in p.map(lambda n: jogar(n, "cacar:1:28"), (normal, dono))]
    razao = medias[1] / medias[0]
    assert 1.15 < razao < 1.35, (razao, medias)
    return f"experiência: {razao:.2f} vez a do jogador normal"


def odin():
    nome, equipe = "odi" + sufixo, "ode" + sufixo
    for n in (nome, equipe):
        criar(n)
    sql(f"""update data."Account" set "State" = 2 where "LoginName" = '{equipe}'""")

    def entrar(n, porta):
        r = subprocess.run(["docker", "run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, IMAGEM, IP, porta, "entrar", n, SENHA], capture_output=True, text=True, timeout=60)
        time.sleep(1)
        return int(r.stdout.strip().splitlines()[-1])

    # 1 é entrar. 9 e 10 são os avisos que o jogo.json traduz: "O Odin é só para VIP" e "Seu VIP venceu".
    assert (entrar(nome, "45902"), entrar(nome, "45904"), entrar(equipe, "45902")) == (9, 1, 1)
    vip(nome, -1)
    assert entrar(nome, "45902") == 10
    vip(nome, 30)
    assert entrar(nome, "45902") == 1

    def vence_em(segundos):
        sql(f"""update data."AccountAttributeGrant" set "ValidUntil" = now() + interval '{segundos} seconds' where "AccountId" = {conta(nome)}""")

    def no_odin(*passos):
        r = subprocess.run(["docker", "run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, IMAGEM, IP, "45902", "roteiro", nome, SENHA, nome, *passos], capture_output=True, text=True, encoding="utf-8", timeout=480)
        return r.stdout + r.stderr

    registro = lambda: (lambda r: r.stdout + r.stderr)(subprocess.run(["docker", "logs", "--since", "10m", JOGO], capture_output=True, text=True, encoding="utf-8", errors="replace"))  # noqa: E731
    # No offlevel, o VIP vence e o personagem sai na hora.
    por(nome, 0, 140, 125)
    vence_em(25)
    s = no_odin("helper:ligar", "esperar:3", "diz:/offlevel", "esperar:1")
    assert "Treino offline iniciado" in s, s
    for _ in range(40):
        if (fim := f'o VIP de "{nome}" venceu, e o offlevel') in registro():
            break
        time.sleep(1)
    assert fim in registro(), "o offlevel seguiu no Odin sem VIP"
    # Jogando, avisa e tira em 5 minutos.
    vence_em(15)
    s = no_odin("esperar:200", "esperar:140")
    assert "Você sai em 5 minutos" in s and "em 1 minuto. Entre de novo pelo Thor" in s and f'"{nome}" saiu porque o VIP venceu' in registro(), s
    assert entrar(nome, "45904") == 1, "não entrou no Thor depois de sair do Odin"
    return "Odin: só VIP e equipe entram, com o aviso certo; quem perde o VIP lá sai em 5 minutos, e o offlevel na hora"


def compra():
    """VIP pago no site com o jogador online: a primeira compra, a renovação e o estorno valem na hora, e nada fica em dobro no banco."""
    nome = "cmp" + sufixo
    criar(nome)

    def pagar(evento="pago", numero=None):
        numero = numero or sql(f"select site.vip_abrir('{nome}', 50, 30)")
        sql(f"update loja.doacoes set pedido = 'VIP{sufixo}{numero}' where id = {numero}")
        for vez in ("confirmada" if evento == "pago" else "estornada", ""):  # o segundo aviso não muda nada
            assert sql(f"select site.doacao_mercado_pago({numero}, 'VIP{sufixo}{numero}', '{evento}', 5000)") == vez, (evento, vez)
        return numero

    prazos = lambda: sql(f"""select string_agg(round("Value"::numeric, 2) || '@' || round(extract(epoch from "ValidUntil" - now()) / 86400), ' ' order by "Value" desc)
      from data."AccountAttributeGrant" where "AccountId" = {conta(nome)}""")  # noqa: E731
    with ThreadPoolExecutor(1) as p:
        jogo = p.submit(jogar, nome, "esperar:4", "diz:/vip", "esperar:36", "diz:/vip", "diz:/pkclear", "esperar:24", "diz:/vip")  # com folga: o robô pode demorar a entrar
        time.sleep(12)
        pagar()
        assert prazos() == "1.00@30 0.25@30", prazos()
        time.sleep(12)
        segunda = pagar()
        time.sleep(26)
        pagar("estornado", segunda)
        s = jogo.result()
    assert s.index("não é VIP") < s.index("VIP ativado") and s.count("VIP ativado") == 2 and "tela: vip 1" in s and "Você não é PK" in s, s
    datas = re.findall(r"(?:Sua|sua) conta é VIP até (\d+/\d+/\d+)", s)
    assert len(datas) == 4 and datas[1] == datas[2] and datas[3] == datas[0] != datas[1], (datas, s)
    assert prazos() == "1.00@30 0.25@30", ("depois de sair do jogo", prazos())
    assert "Sua conta é VIP até " + datas[0] in jogar(nome, "esperar:3", "diz:/vip") and prazos() == "1.00@30 0.25@30", prazos()
    assert sql(f"select coalesce(max(coins), 0) from mercado.contas where conta = {conta(nome)}") == "0", "o VIP pago deu Fenrir Coins"
    pagar()  # fora do jogo
    assert prazos() == "1.00@60 0.25@60", prazos()
    return "compra no site: vale na hora com o jogador online, renovar soma, o aviso repetido não, o estorno tira, e não dá Fenrir Coins"


def manual():
    """/darvip: só a equipe, com o jogador online ou fora, soma, tira, recusa e registra."""
    nome, equipe = "man" + sufixo, "mae" + sufixo
    for n in (nome, equipe):
        criar(n)
    sql(f"""update data."Character" set "CharacterStatus" = 32 where "Name" = '{equipe}'; update data."Account" set "State" = 2 where "LoginName" = '{equipe}'""")
    dias = lambda: sql(f"""select coalesce(string_agg(round(extract(epoch from "ValidUntil" - now()) / 86400)::text, ' '), '') from data."AccountAttributeGrant" where "AccountId" = {conta(nome)}""")  # noqa: E731
    assert "de VIP" not in jogar(nome, f"diz:/darvip {nome} 30 golpe", "esperar:2") and dias() == "", "jogador comum deu VIP"
    s = jogar(equipe, "diz:/darvip ninguem 5 teste", f"diz:/darvip {nome} 5", f"diz:/darvip {nome} muito teste", f"diz:/darvip {nome} 400 teste", f"diz:/darvip {nome} -3 teste", "esperar:1")
    assert "Personagem não encontrado" in s and s.count("Use: /darvip") == 2 and "vão de 1 a 366" in s and f"{nome} não é VIP" in s and dias() == "", s
    with ThreadPoolExecutor(1) as p:
        jogo = p.submit(jogar, nome, "esperar:28", "diz:/vip")
        time.sleep(8)
        s = jogar(equipe, f"diz:/darvip {nome.upper()} 10 vencedor do evento", "esperar:1")
        dela = jogo.result()
    assert f"{nome}: +10 dias de VIP. Vale até" in s and "VIP ativado! Sua conta é VIP até" in dela and "tela: vip 1" in dela and dias() == "10 10", (s, dela, dias())
    s = jogar(equipe, f"diz:/darvip {nome} 5 mais um", f"diz:/darvip {nome} -15 engano", f"diz:/vipregistro {nome}", "esperar:1")
    assert "+5 dias" in s and "O VIP acabou" in s and f"{nome} +10 dias, vencedor do evento ({equipe})" in s and f"{nome} -15 dias, engano ({equipe})" in s, s
    assert "não é VIP" in jogar(nome, "esperar:2", "diz:/vip")
    return "/darvip: só a equipe, na hora para quem está online, soma, tira, recusa o que não serve e fica no registro"


def mercado():
    nome = "mrc" + sufixo
    criar(nome)
    por(nome, 0, 140, 125, nivel=10)
    sql(f"""do $$ declare c mercado.contas; begin c := mercado.abrir('{nome}');
      insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
        select gen_random_uuid(), c.deposito, d."Id", 0, 20, 0, false, 0, 0 from config."ItemDefinition" d, generate_series(1, 22) where d."Group" = 0 and d."Number" = 0; end $$""")

    def anunciar(quantos):
        """Quantos entraram até o limite recusar, e o motivo."""
        return sql(f"""create temp table saida (n int, motivo text); do $$ declare c mercado.contas; i uuid; n int := 0; begin c := mercado.abrir('{nome}');
          for i in select "Id" from data."Item" x where "ItemStorageId" = c.deposito and not exists (select from mercado.anuncios where item = x."Id" and estado = 'aberto') limit {quantos} loop
            begin perform mercado.anunciar(c, i, 1, 0, 0); n := n + 1; exception when sqlstate 'P0001' then insert into saida values (n, sqlerrm); return; end;
          end loop; insert into saida values (n, ''); end $$; select n || '|' || motivo from saida""")

    recusa = "O limite é de 10 itens à venda por conta, ou 20 com VIP."
    assert anunciar(12) == f"10|{recusa}"
    vip(nome, 30)
    assert anunciar(12) == f"10|{recusa}"
    vip(nome, -1)
    assert anunciar(1) == f"0|{recusa}" and sql(f"select count(*) from mercado.anuncios where vendedor = {conta(nome)} and estado = 'aberto'") == "20"
    return "mercado: 10 anúncios no normal, 20 no VIP, e os abertos continuam quando ele vence"


partes = [compra, manual, odin, experiencia, inicial, reset, confessor, helper, baus, maquina, joias, pocao, mercado]
falhas = 0
with ThreadPoolExecutor(int(os.environ.get("AO_MESMO_TEMPO", 2))) as p:  # algumas partes usam duas contas, e o limite por IP é de três
    for tarefa in [p.submit(f) for f in partes if not sys.argv[3:] or f.__name__ in sys.argv[3:]]:
        try:
            print("ok", tarefa.result(), flush=True)
        except Exception as e:  # mostra todas as falhas de uma vez
            falhas += 1
            traceback.print_exception(e, limit=-1)
print("TUDO OK" if not falhas else f"{falhas} falha(s)")
sys.exit(bool(falhas))
