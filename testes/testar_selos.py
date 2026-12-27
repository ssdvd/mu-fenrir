"""Testa os selos e pergaminhos da loja: o ícone e o bônus continuam ao trocar de mapa, e cada um dá o que o texto promete.

Uso: testar_selos.py <container do banco> [troca|xp|drop|atributos|recupera|grupo|festa|mascote|par...]   (sem nomes, roda tudo)

As contas são criadas direto no banco. Só rodar em cópia de teste. Precisa da imagem do bot (testes/carga) e do plugin testes/espia no jogo.
"""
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
from statistics import mean, median

sys.path.insert(0, str(Path(__file__).parent.parent / "launcher"))
import loja  # noqa: E402

BANCO = sys.argv[1]
IP, REDE = os.environ["IP_BOT"], os.environ.get("REDE_BOT", "").split()
IMAGEM = os.environ.get("IMAGEM_BOT", "mu-online-carga")
SERIAL = json.loads(base64.b64decode(json.loads((Path(__file__).parent.parent / "publico/site/app/estatico/atualizacao/versao.json").read_text())["dados"]))["serial"]
sufixo, SENHA = secrets.token_hex(2), secrets.token_hex(8)
IS_VIP, XP_VIP, NOVATO = "195474d6-59a2-4033-9c30-8628ecc0097e", "d48a9d05-533a-4556-9fc3-f71c8bec4b8e", "7c0c1e52-54d3-4c0b-9e9e-4d5552424e30"
ASCENSAO, RIQUEZA, CURA, DIVINDADE, MESTRE_ASC, MESTRE_RIQ, AURA_AG, AURA_SD = 40, 41, 87, 88, 101, 102, 113, 114
RAPIDEZ, DEFESA, IRA, MAGIA, VIDA, MANA, BATALHA, FORCA = 44, 45, 46, 47, 48, 49, 89, 90
EXPANDIR_VIDA, EFEITO_VIDA = 48, 8


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def robo(*args):
    r = subprocess.run(["docker", "run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, IMAGEM, IP, "45904", *args],
                       capture_output=True, text=True, encoding="utf-8", timeout=240)
    assert r.returncode == 0, (r.stdout + r.stderr)[-1500:]
    return r.stdout


def jogar(nome, *passos):
    saida = robo("roteiro", nome, SENHA, nome, *passos)
    time.sleep(1.5)  # o servidor grava o personagem na saída
    return saida


def dele(nome):
    return f"""(select "Id" from data."Character" where "Name" = '{nome}')"""


def criar(nome, mapa, x, y, nivel=300, classe=None, forte=True):
    """Conta e personagem prontos: nível, atributos altos, sem bônus de novato, no lugar pedido."""
    sql(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
      values (gen_random_uuid(), '{nome}', public.crypt('{SENHA}', public.gen_salt('bf', 6)), '', '', now(), 0, 0, '', false)""")
    jogar(nome, "esperar:2")
    atributos = "('Base Strength', 'Base Vitality', 'Base Agility', 'Current Health')" if forte else "('nenhum')"
    sql(f"""update data."StatAttribute" s set "Value" = case when split_part(d."Designation", '||', 1) = 'Level' then {nivel} else 30000 end
        from config."AttributeDefinition" d where d."Id" = s."DefinitionId" and s."CharacterId" = {dele(nome)}
          and (split_part(d."Designation", '||', 1) = 'Level' or split_part(d."Designation", '||', 1) in {atributos});
      delete from data."StatAttribute" where "DefinitionId" = '{NOVATO}' and "CharacterId" = {dele(nome)};
      update data."ItemStorage" set "Money" = 100000000 where "Id" = (select "InventoryId" from data."Character" where "Name" = '{nome}');""")
    if classe is not None:
        sql(f"""update data."Character" set "CharacterClassId" = (select "Id" from config."CharacterClass" where "Number" = {classe}) where "Name" = '{nome}';
          insert into data."StatAttribute" ("Id", "CharacterId", "DefinitionId", "Value") select gen_random_uuid(), {dele(nome)}, d."Id", 0
            from config."AttributeDefinition" d where split_part(d."Designation", '||', 1) = 'Master Level' and not exists
              (select from data."StatAttribute" s where s."CharacterId" = {dele(nome)} and s."DefinitionId" = d."Id")""")
    lugar(nome, mapa, x, y)


def lugar(nome, mapa, x, y):
    sql(f"""update data."Character" set "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = {mapa} and "Discriminator" = 0),
      "PositionX" = {x}, "PositionY" = {y} where "Name" = '{nome}'""")


def ligar(nome, *efeitos, vip=False, novato=False, segundos=3600):
    """Deixa o personagem só com estes efeitos da loja, como se tivesse usado os itens."""
    sql(f"delete from loja.efeitos where personagem = {dele(nome)};" + "".join(
        f"insert into loja.efeitos (personagem, efeito, ate) values ({dele(nome)}, {e}, now() + interval '{segundos} seconds');" for e in efeitos))
    if vip:
        conta = f"""(select "Id" from data."Account" where "LoginName" = '{nome}')"""
        sql(f"""insert into data."AccountAttributeGrant" ("Id", "AttributeId", "AccountId", "Value", "ValidUntil") values
          (gen_random_uuid(), '{IS_VIP}', {conta}, 1, now() + interval '9 days'), (gen_random_uuid(), '{XP_VIP}', {conta}, 0.25, now() + interval '9 days')""")
    if novato:
        sql(f"""insert into data."StatAttribute" ("Id", "CharacterId", "DefinitionId", "Value") values (gen_random_uuid(), {dele(nome)}, '{NOVATO}', 80000)""")


def espia(saida):
    """O que cada /espia mostrou, na ordem."""
    fichas = []
    for linha in re.findall(r"espia (\w+=.*)", saida):
        if linha.startswith("xp="):
            fichas.append({})
        fichas[-1].update({k: v if k == "efeitos" else float(v) for k, v in (c.split("=") for c in linha.split())})
    return fichas


def icones(saida):
    """Cada passo "icones": o relógio e, por efeito, os segundos que o cliente mostra (None = ícone sem tempo)."""
    return [(int(hora), {int(k): None if v == "?" else int(float(v)) for k, v in (c.split("=") for c in resto.split())})
            for hora, resto in re.findall(r"icones: (\d+) ?(.*)", saida)]


def troca():
    falhas = []
    portal = sql("""select g."Number", g."X1", g."Y1" from config."EnterGate" g join config."GameMapDefinition" m on m."Id" = g."GameMapDefinitionId"
      join config."ExitGate" s on s."Id" = g."TargetGateId" join config."GameMapDefinition" d on d."Id" = s."MapId" where m."Number" = 0 and d."Number" = 2 limit 1""").split("|")
    ate = {m: sql(f"""select w."Index" from config."WarpInfo" w join config."ExitGate" s on s."Id" = w."GateId" join config."GameMapDefinition" d on d."Id" = s."MapId"
      where d."Number" = {m} order by w."LevelRequirement" limit 1""") for m in (0, 3)}

    nome, outro = "ico" + sufixo, "out" + sufixo
    criar(nome, 0, portal[1], portal[2])
    sql(f"""insert into data."SkillEntry" ("Id", "SkillId", "CharacterId", "Level") select gen_random_uuid(), s."Id", {dele(nome)}, 0 from config."Skill" s where s."Number" = {EXPANDIR_VIDA};
      update data."StatAttribute" s set "Value" = 30000 from config."AttributeDefinition" d where d."Id" = s."DefinitionId" and s."CharacterId" = {dele(nome)}
        and split_part(d."Designation", '||', 1) in ('Base Energy', 'Current Mana', 'Current Ability');
      insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
        select gen_random_uuid(), c."InventoryId", d."Id", 40, 1, 0, false, 0, 0 from data."Character" c, config."ItemDefinition" d where c."Name" = '{nome}' and d."Group" = 14 and d."Number" = 10;""")
    # Todos os que têm prazo, até os que na loja se excluem: aqui é o ícone que importa. A XP fica em 1 + 0,5 + 1 + 0,5.
    da_loja, xp_da_loja = [ASCENSAO, RIQUEZA, CURA, DIVINDADE, MESTRE_ASC, MESTRE_RIQ, AURA_AG, AURA_SD, RAPIDEZ, DEFESA, IRA, MAGIA, VIDA, MANA, BATALHA, FORCA], 3
    ligar(nome, *da_loja)
    ver = ("esperar:3", "icones", "diz:/espia")
    caminhos = [("entrada", []), ("portal", [f"portal:{portal[0]}"]), ("janela M", [f"teleporte:{ate[0]}"]), ("pergaminho da cidade", ["usar:40:0"]), ("janela M, outra cidade", [f"teleporte:{ate[3]}"])]
    saida = jogar(nome, "esperar:2", f"magia:{EXPANDIR_VIDA}", *(p for _, passos in caminhos for p in (*passos, *ver)),
                  f"trocar:{nome}", *ver, f"trocar:{outro}:novo", *ver, f"trocar:{nome}", *ver)
    casos = [(n, da_loja + [EFEITO_VIDA]) for n, _ in caminhos] + [("sair e entrar", da_loja), ("outro personagem", []), ("de volta ao primeiro", da_loja)]
    vistos, fichas = icones(saida), espia(saida)
    assert len(vistos) == len(fichas) == len(casos), saida[-3000:]
    assert saida.count("apareceu:") >= len(casos), "alguma troca de mapa não aconteceu: " + saida[-3000:]

    # Quem morre renasce na cidade do mapa. Personagem fraco, parado no meio de um spot.
    morto = "mor" + sufixo
    criar(morto, 0, 85, 128, nivel=1, forte=False)
    ligar(morto, *da_loja)
    fim = jogar(morto, "esperar:2", "icones", "diz:/espia", "esperar:25", *ver)
    assert "morreu" in fim, "o personagem não morreu: " + fim[-1500:]
    casos += [("antes de morrer", da_loja), ("depois de renascer", da_loja)]
    vistos, fichas = vistos + icones(fim), fichas + espia(fim)

    inicio = {}
    for (caso, esperados), (hora, na_tela), ficha in zip(casos, vistos, fichas):
        no_servidor = {int(e) for e in ficha["efeitos"].split(",") if e}
        faltam, sem_tempo = [e for e in esperados if e not in na_tela], [e for e in esperados if e in na_tela and na_tela[e] is None]
        if caso in ("entrada", "antes de morrer"):
            inicio = {e: hora + s for e, s in na_tela.items() if s}
        errados = [e for e in esperados if na_tela.get(e) and abs(hora + na_tela[e] - inicio.get(e, 0)) > 3]
        print(f"{caso}: no servidor {sorted(no_servidor)}, XP x{ficha['xp']:g}; na tela {na_tela}")
        if not set(esperados) <= no_servidor or ficha["xp"] != (xp_da_loja if RIQUEZA in esperados else 1):
            falhas.append(f"{caso}: o servidor perdeu o bônus")
        if faltam:
            falhas.append(f"{caso}: sumiram da tela os ícones {faltam}")
        if sem_tempo:
            falhas.append(f"{caso}: ícones sem o tempo que falta {sem_tempo}")
        if errados:
            falhas.append(f"{caso}: tempo errado em {errados}")
        if set(na_tela) - set(esperados):
            falhas.append(f"{caso}: ícones a mais {set(na_tela) - set(esperados)}")

    # Buffs que não são da loja: magias de outras classes e um item de consumir. Fora da zona segura, onde a magia não pega.
    def buffs(caso):
        oque, conta, classe, passos, quantos = caso
        criar(conta, 0, portal[1], portal[2], classe=classe)
        sql(f"""update data."StatAttribute" s set "Value" = 30000 from config."AttributeDefinition" d where d."Id" = s."DefinitionId" and s."CharacterId" = {dele(conta)}
            and split_part(d."Designation", '||', 1) in ('Base Energy', 'Current Mana', 'Current Ability');
          insert into data."SkillEntry" ("Id", "SkillId", "CharacterId", "Level") select gen_random_uuid(), s."Id", {dele(conta)}, 0 from config."Skill" s where s."Number" in (16, 27, 28);
          insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
            select gen_random_uuid(), c."InventoryId", d."Id", 40, 1, 0, false, 0, 0 from data."Character" c, config."ItemDefinition" d where c."Name" = '{conta}' and d."Group" = 14 and d."Number" = 46;""")
        return oque, quantos, icones(jogar(conta, "esperar:2", *passos, "esperar:1", "icones", f"teleporte:{ate[3]}", "esperar:3", "icones"))

    outros = [("Barreira de Alma", "bar" + sufixo, 2, ["magia:16"], 1), ("Ataque e Defesa da Elfa", "elf" + sufixo, 8, ["magia:27", "esperar:1", "magia:28"], 2), ("Bênção do Jack O'Lantern", "jac" + sufixo, None, ["usar:40:0"], 1)]
    with ThreadPoolExecutor(3) as p:
        for oque, quantos, ((h1, antes), (h2, depois)) in p.map(buffs, outros):
            print(f"{oque}: na tela {antes} e, em outra cidade, {depois}")
            certos = [e for e, seg in antes.items() if seg and depois.get(e) and abs(h1 + seg - h2 - depois[e]) <= 3]
            if len(antes) != quantos or len(certos) != quantos:
                falhas.append(f"{oque}: ícone ou tempo perdido, de {antes} para {depois}")
    assert not falhas, "\n- ".join(["", *falhas])
    return "ícone, tempo e bônus continuam em toda troca de mapa, na morte e ao trocar de personagem"


def spots(quantos, minimo, maximo, ordem="desc", por_tipo=1, mapas="0, 1, 2, 3, 4, 7, 8, 33, 37, 38, 56, 57"):
    linhas = sql(f"""select mapa, monstro, x, y from (
        select m."Number" mapa, d."Number" monstro, a."X1" x, a."Y1" y, row_number() over (partition by m."Number", d."Number" order by a."Id") n, l."Value" nivel
        from config."MonsterSpawnArea" a join config."GameMapDefinition" m on m."Id" = a."GameMapId" and m."Discriminator" = 0
        join config."MonsterDefinition" d on d."Id" = a."MonsterDefinitionId" join config."MonsterAttribute" l on l."MonsterDefinitionId" = d."Id"
        join config."AttributeDefinition" t on t."Id" = l."AttributeDefinitionId" and split_part(t."Designation", '||', 1) = 'Level'
        where a."X1" = a."X2" and a."Y1" = a."Y2" and a."SpawnTrigger" = 0 and a."Quantity" between 5 and 12 and m."Number" in ({mapas})
          and l."Value" between {minimo} and {maximo} and (d."Number" < 200 or d."Number" between 301 and 359)) s
      where n <= {por_tipo} order by nivel {ordem}, mapa, monstro limit {quantos}""").splitlines()
    assert len(linhas) >= quantos, f"só achei {len(linhas)} spots de nível {minimo} a {maximo}"
    return [tuple(map(int, linha.split("|"))) for linha in linhas]


# nome: (efeitos, VIP, novato, mestre, quantas vezes a XP deve ser)
CASOS_XP = {
    "Selo da Ascensão": ([ASCENSAO], False, False, False, 1.5),
    "Selo da Riqueza": ([RIQUEZA], False, False, False, 2),
    "Selo da Cura": ([CURA], False, False, False, 1.5),
    "Selo da Divindade": ([DIVINDADE], False, False, False, 1),
    "VIP": ([], True, False, False, 1.25),
    "VIP + Ascensão": ([ASCENSAO], True, False, False, 1.75),
    "VIP + Riqueza": ([RIQUEZA], True, False, False, 2.25),
    "novato": ([], False, True, False, 2),
    "novato + Ascensão": ([ASCENSAO], False, True, False, 3),
    "novato + VIP + Riqueza": ([RIQUEZA], True, True, False, 4.5),
    "Ascensão + Cura": ([ASCENSAO, CURA], False, False, False, 2),
    "Riqueza + Cura": ([RIQUEZA, CURA], False, False, False, 2.5),
    "mestre: Mestre Ascensão": ([MESTRE_ASC], False, False, True, 1.5),
    "mestre: Mestre Riqueza": ([MESTRE_RIQ], False, False, True, 2),
    "mestre: Riqueza comum": ([RIQUEZA], False, False, True, 1),
    "mestre: VIP + Mestre Riqueza": ([MESTRE_RIQ], True, False, True, 2.25),
    "mestre: novato + Mestre Riqueza": ([MESTRE_RIQ], False, True, True, 4),
    "antes do mestre: Mestre Riqueza": ([MESTRE_RIQ], False, False, False, 1),
}


def xp():
    comuns, mestres = sum(not c[3] for c in CASOS_XP.values()), sum(c[3] for c in CASOS_XP.values())
    lugares = {False: iter(spots(comuns, 9, 80)), True: iter(spots(mestres, 95, 130, "asc", 2))}
    casos = [(n, f"x{i:02}{sufixo}", *c, next(lugares[c[3]])) for i, (n, c) in enumerate(CASOS_XP.items())]

    def medir(caso):
        nome, conta, efeitos, vip, novato, mestre, esperado, (mapa, monstro, x, y) = caso
        criar(conta, mapa, x, y, nivel=400 if mestre else 300, classe=7 if mestre else None)
        ganhos = []
        for com in (False, True):
            if com:
                ligar(conta, *efeitos, vip=vip, novato=novato)
            lugar(conta, mapa, x, y)
            saida = jogar(conta, "esperar:2", f"cacar:{monstro}:{75 if mestre else 30}", "esperar:1")  # monstro de mestre tem muito mais vida
            valores = [int(v) for v in re.findall(rf"xp: {monstro} (\d+)", saida)]
            assert len(valores) >= 20, f"{nome}: só {len(valores)} mortes no mapa {mapa}, monstro {monstro}: {saida[-600:]}"
            ganhos.append([v for v in valores if v > median(valores) * .75])  # ao subir de nível de mestre, a XP do golpe vem cortada
        return nome, esperado, ganhos

    def tentar(caso):
        try:
            return medir(caso)
        except Exception as e:  # um caso que não rodou não esconde as medidas dos outros
            return caso[0], e

    with ThreadPoolExecutor(9) as p:
        medidas = list(p.map(tentar, casos))
    falhas = [f"{m[0]}: não mediu, {m[1]}" for m in medidas if len(m) == 2]
    print("caso | XP prometida | XP medida | XP média por morte sem e com | mortes")
    for nome, esperado, (sem, com) in (m for m in medidas if len(m) > 2):
        razao = mean(com) / mean(sem)
        print(f"{nome} | x{esperado:g} | x{razao:.2f} | {mean(sem):.0f} e {mean(com):.0f} | {len(sem)} e {len(com)}")
        if abs(razao / esperado - 1) > .09:
            falhas.append(f"{nome}: XP x{razao:.2f}, e devia ser x{esperado:g}")
    assert not falhas, "\n- ".join(["", *falhas])
    return "XP de cada selo, sozinho e somado com VIP, novato e outro selo"


def drop():
    """Itens por 100 mortes, com um personagem por mapa: na mesma tela, o robô contaria também o que cai para o outro."""
    casos = [("sem nada", [], False), ("Riqueza", [RIQUEZA], False), ("Divindade", [DIVINDADE], False), ("mestre Riqueza", [MESTRE_RIQ], False), ("VIP", [], True), ("VIP + Riqueza", [RIQUEZA], True)]
    # Dois mapas por caso, para o monstro de um só não decidir a conta.
    lugares = [spots(1, 9, 90, mapas=m)[0] for m in (0, 1, 2, 3, 7, 8)]
    contas = [f"d{i}{sufixo}" for i in range(len(casos))]
    for (_, efeitos, vip), conta, (mapa, _, x, y) in zip(casos, contas, lugares):
        criar(conta, mapa, x, y)
        ligar(conta, *efeitos, vip=vip)

    def cacar(caso):
        conta, (mapa, monstro, x, y) = caso
        lugar(conta, mapa, x, y)
        saida = jogar(conta, "esperar:3", f"diz:/espia drop {monstro} 4000", f"cacar:{monstro}:90", "esperar:3", "contas")
        return len(re.findall(rf"xp: {monstro} ", saida)), int(re.search(r"contas: itens (\d+)", saida)[1]), int(re.search(r"espia drop \d+ (\d+) de", saida)[1]) / 4000

    with ThreadPoolExecutor(6) as p:
        rodadas = [list(p.map(cacar, zip(contas, lugares[r:] + lugares[:r]))) for r in (0, 3)]
    falhas = []
    print("caso | mortes | itens | itens por 100 mortes | um sorteio dá item em | esperado pelo código")
    for (nome, efeitos, vip), *partes_ in zip(casos, *rodadas):
        mortes, itens = sum(p[0] for p in partes_), sum(p[1] for p in partes_)
        sorteio = sum(p[0] * p[2] for p in partes_) / mortes
        esperado = sorteio * (1 + (.5 if efeitos else 0) + (1 / 3 if vip else 0))
        print(f"{nome} | {mortes} | {itens} | {100 * itens / mortes:.0f} | {100 * sorteio:.0f}% | {100 * esperado:.0f}")
        if abs(itens / mortes - esperado) > .13:
            falhas.append(f"{nome}: {itens / mortes:.2f} item por morte, e devia ser {esperado:.2f}")
    assert not falhas, "\n- ".join(["", *falhas])
    return "o item a mais dos selos e do VIP é um sorteio a mais, e os dois somam"


def atributos():
    guerreiro, mago, comum = "atr" + sufixo, "mag" + sufixo, "com" + sufixo
    criar(guerreiro, 0, 130, 130, nivel=400)
    criar(mago, 0, 135, 125, nivel=400, classe=0)
    criar(comum, 0, 140, 130, nivel=400, forte=False)  # com 30.000 de agilidade, a velocidade já está no máximo do jogo, 200

    def ficha(nome, *efeitos):
        ligar(nome, *efeitos)
        return espia(jogar(nome, "esperar:3", "diz:/espia"))[0]

    with ThreadPoolExecutor(3) as p:
        tres = p.submit(lambda: (ficha(comum), ficha(comum, RAPIDEZ)))
        um = p.submit(lambda: (ficha(guerreiro), ficha(guerreiro, RAPIDEZ, DEFESA, IRA, VIDA, MANA, BATALHA, FORCA, AURA_AG, CURA), ficha(guerreiro, AURA_SD, DIVINDADE)))
        dois = p.submit(lambda: (ficha(mago), ficha(mago, MAGIA)))
        (nada, todos, sd), (nada_mago, magia), (lento, rapido) = um.result(), dois.result(), tres.result()
    mais = lambda fixo, chave, antes: (antes[chave] + fixo) * 1.03 - antes[chave]  # o valor fixo e mais 3%  # noqa: E731
    linhas = [("Rapidez", "ataque", 15, lento, rapido), ("Rapidez (magia)", "magico", 15, lento, rapido), ("Defesa", "defesa", mais(60, "defesa", nada), nada, todos), ("Ira, mínimo", "fismin", mais(30, "fismin", nada), nada, todos),
              ("Ira, máximo", "fismax", mais(30, "fismax", nada), nada, todos), ("Magia, mínimo", "magmin", mais(30, "magmin", nada_mago), nada_mago, magia), ("Magia, máximo", "magmax", mais(30, "magmax", nada_mago), nada_mago, magia),
              ("Vida", "vidamax", mais(200, "vidamax", nada), nada, todos), ("Mana", "manamax", mais(300, "manamax", nada), nada, todos), ("Batalha", "critico", .2, nada, todos), ("Força", "excelente", .2, nada, todos),
              ("Aura de AG", "ag", 400, nada, todos), ("Aura de SD", "sd", 4000, nada, sd), ("Cura, vida por vez", "recvida", .05, nada, todos), ("Divindade, mana por vez", "recmana", .05, nada, sd)]
    falhas = []
    print("item | prometido | medido | de | para")
    for nome, chave, prometido, antes, depois in linhas:
        ganho = depois[chave] - antes[chave]
        print(f"{nome} | +{prometido:g} | {ganho:+.4g} | {antes[chave]:g} | {depois[chave]:g}")
        if abs(ganho - prometido) > prometido * .02:
            falhas.append(f"{nome}: {ganho:+.4g}, e devia ser +{prometido:g}")
    print(f"defesa final: {nada['defesafinal']:g} para {todos['defesafinal']:g}")

    # Crítico e excelente de verdade: a cor do dano de cada golpe.
    a, b = spots(2, 60, 94)

    def golpes(caso):
        nome, efeito, (mapa, monstro, x, y) = caso
        criar(nome, mapa, x, y, nivel=400)
        medidas = []
        for efeitos in ([], [efeito]):
            ligar(nome, *efeitos)
            lugar(nome, mapa, x, y)
            cores = dict(tuple(map(int, g.split("="))) for g in re.search(r"golpes (.*)", jogar(nome, "esperar:2", f"cacar:{monstro}:25", "contas"))[1].split())
            medidas.append((cores, sum(cores.values())))
        return medidas

    with ThreadPoolExecutor(2) as p:
        batalha, forca = p.map(golpes, (("cri" + sufixo, BATALHA, a), ("exc" + sufixo, FORCA, b)))
    for nome, cor, ((sem, n), (com, m)) in (("Batalha, golpes críticos", 3, batalha), ("Força, golpes excelentes", 2, forca)):
        antes, depois = sem.get(cor, 0) / n, com.get(cor, 0) / m
        print(f"{nome}: {antes:.1%} de {n} para {depois:.1%} de {m}")
        if not .1 < depois - antes < .3:
            falhas.append(f"{nome}: subiu {depois - antes:.1%}, e devia ser 20%")
    assert not falhas, "\n- ".join(["", *falhas])
    return "atributos dos pergaminhos, das auras e da recuperação, e golpes críticos e excelentes"


def recupera():
    """Vida e mana gastas até 10%, fora da zona segura e em pé: quanto voltam em 66 segundos, pelos avisos que o cliente recebe.

    O servidor soma a cada 3 s. De fábrica a mana volta 3,7% a cada 3 s e a vida não volta; o selo soma 5% a cada 3 s na mana e a cada 7 s na vida.
    """
    x, y = sql("""select g."X1", g."Y1" from config."EnterGate" g join config."GameMapDefinition" m on m."Id" = g."GameMapDefinitionId"
      join config."ExitGate" s on s."Id" = g."TargetGateId" join config."GameMapDefinition" d on d."Id" = s."MapId" where m."Number" = 0 and d."Number" = 2 limit 1""").split("|")

    def medir(caso):
        conta, classe, coluna, selo = caso
        criar(conta, 0, x, y, nivel=400, classe=classe)
        sql(f"""update data."StatAttribute" s set "Value" = 30000 from config."AttributeDefinition" d where d."Id" = s."DefinitionId" and s."CharacterId" = {dele(conta)}
          and split_part(d."Designation", '||', 1) = 'Base Energy'""")
        medidas = []
        for efeitos in ([], [selo]):
            ligar(conta, *efeitos)
            saida = jogar(conta, "esperar:2", "diz:/espia", "barras:66:10", "diz:/espia")
            antes, fim = espia(saida)
            assert antes["segura"] == 0, "o personagem está na zona segura"
            maximo = antes[coluna + "max"]
            avisos = [tuple(map(int, a.split("="))) for a in re.search(r"barras: (.*)", saida)[1].split()]
            pontos = [((t - avisos[0][0]) / 1000, (vida if coluna == "vida" else mana) / maximo) for t, vida, mana in avisos]
            while len(pontos) > 1 and pontos[0][1] > .2:  # aviso que já vinha a caminho quando a barra foi gasta
                pontos.pop(0)
            cheia = next((t for t, parte in pontos if parte >= .999), None)
            subindo = [(t, parte) for t, parte in pontos if parte < .999]
            ritmo = (subindo[-1][1] - subindo[0][1]) / (subindo[-1][0] - subindo[0][0]) if len(subindo) > 1 and subindo[-1][0] > subindo[0][0] else 0
            medidas.append((ritmo, pontos[0][1], pontos[-1][1], cheia, len(pontos), fim[coluna] / maximo))
        return medidas

    casos = [("Divindade, mana, guerreiro", ("rea" + sufixo, None, "mana", DIVINDADE), 3, .037, .087),
             ("Divindade, mana, mago", ("reb" + sufixo, 0, "mana", DIVINDADE), 3, .037, .087),
             ("Cura, vida, guerreiro", ("rec" + sufixo, None, "vida", CURA), 7, 0, .05)]
    falhas = []
    print("caso | selo | ritmo prometido | medido no cliente | começo | fim em 66 s | cheia em | avisos | no servidor")
    with ThreadPoolExecutor(3) as p:
        for (nome, _, cada, *prometidos), medidas in zip(casos, p.map(medir, [c[1] for c in casos])):
            for selo, prometido, (ritmo, comeco, fim, cheia, avisos, servidor) in zip(("sem", "com"), prometidos, medidas):
                medido = ritmo * cada
                print(f"{nome} | {selo} | {prometido:.1%} a cada {cada} s | {medido:.1%} | {comeco:.0%} | {fim:.0%} | {f'{cheia:.0f} s' if cheia else 'não encheu'} | {avisos} | {servidor:.0%}")
                if abs(medido - prometido) > max(prometido * .15, .003):
                    falhas.append(f"{nome}, {selo} o selo: {medido:.1%} a cada {cada} s, e devia ser {prometido:.1%}")
                if comeco > .2:
                    falhas.append(f"{nome}, {selo} o selo: começou com {comeco:.0%}")
                if abs(servidor - fim) > .1:
                    falhas.append(f"{nome}, {selo} o selo: o cliente mostra {fim:.0%} e o servidor tem {servidor:.0%}")
    assert not falhas, "\n- ".join(["", *falhas])
    return "a vida e a mana voltam no ritmo dos selos, e a barra do cliente acompanha"


def grupo():
    """Cada um da party ganha pela própria taxa: o selo de um não passa para o outro."""
    def party(caso):
        (forte, efeitos_forte), (outro, efeitos_outro), (x, y) = caso
        for n, efeitos in ((forte, efeitos_forte), (outro, efeitos_outro)):
            criar(n, 0, x, y)
            ligar(n, *efeitos)
        saida = json.loads(robo("party", SENHA, "28", forte, outro).splitlines()[-1])
        assert saida["membros"] == 2 and not any(saida["falhas"]), saida
        time.sleep(4)
        ganhos = [int(sql(f"""select "Experience" from data."Character" where "Name" = '{n}'""")) for n in (forte, outro)]
        return ganhos[0] / ganhos[1]

    # Dois spots de Hound em Lorencia, os mesmos do teste do bônus de novato.
    with ThreadPoolExecutor(2) as p:
        dono, recebe = p.map(party, ((("pa" + sufixo, [RIQUEZA]), ("pb" + sufixo, []), (125, 175)), (("pc" + sufixo, []), ("pd" + sufixo, [RIQUEZA]), (174, 138))))
    print(f"party de 2, XP de quem mata sobre a do outro: x{dono:.2f} com o selo em quem mata e x{recebe:.2f} com o selo no outro")
    assert 1.8 < dono < 2.2 and .45 < recebe < .55, (dono, recebe)
    return "em party, o selo dobra só a parte de quem o usa"


def mascote():
    """O mascote da loja apanha e não gasta; o Imp, que cai de monstro, continua gastando."""
    linhas = []
    for numero, gasta in ((64, False), (1, True)):
        nome = f"mas{numero}" + sufixo
        criar(nome, 8, 100, 100)  # só para existir; o lugar certo vem abaixo
        mapa, _, x, y = spots(1, 60, 90)[0]
        sql(f"""insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
            select gen_random_uuid(), c."InventoryId", d."Id", 8, 255, 0, false, 0, 0 from data."Character" c, config."ItemDefinition" d where c."Name" = '{nome}' and d."Group" = 13 and d."Number" = {numero};
          update data."StatAttribute" s set "Value" = 1 from config."AttributeDefinition" d where d."Id" = s."DefinitionId" and s."CharacterId" = {dele(nome)} and split_part(d."Designation", '||', 1) = 'Base Agility'""")
        lugar(nome, mapa, x, y)
        jogar(nome, "esperar:20")
        resto = sql(f"""select i."Durability", i."PetExperience" - extract(epoch from now())::int from data."Item" i join config."ItemDefinition" d on d."Id" = i."DefinitionId"
          join data."Character" c on c."InventoryId" = i."ItemStorageId" where c."Name" = '{nome}' and d."Group" = 13 and d."Number" = {numero}""")
        print(f"mascote 13-{numero}: durabilidade e segundos que faltam depois de 20 s apanhando: {resto or 'sumiu'}")
        linhas.append((gasta, resto))
    for gasta, resto in linhas:
        durabilidade, falta = (float(v) for v in (resto or "0|0").split("|"))
        if gasta:
            assert durabilidade < 254, "o monstro não bateu, então o teste não prova nada"
        else:
            assert durabilidade >= 253 and 86000 < falta <= 86400, resto  # o último golpe pode vir depois da conferência de cada segundo
    return "mascote da loja vale 24 horas e não gasta com dano; o Imp segue gastando"


def par():
    """O Mascote Esqueleto dá +30% de XP, e o Anel do Esqueleto ao lado dele, mais 30%. Os dois são comprados e recebidos pela loja, como o jogador faz."""
    nome, (mapa, monstro, x, y) = "par" + sufixo, spots(1, 9, 80)[0]
    criar(nome, 0, 130, 130)  # a loja só abre na zona segura
    sql(f"""select loja.creditar("Id", 100, 'teste') from data."Account" where "LoginName" = '{nome}'""")
    _, pacotes, produtos = loja.montar()
    acoes = []
    for chave in ("esqueleto", "anel-esqueleto"):
        pacote = next(p["seq"] for p in pacotes if p["chave"] == chave)
        acoes += [f"comprar:{pacote}:0:508", f"usar:{produtos[chave]['opcoes'][0]['seq']}"]
    saida = robo("loja", nome, SENHA, nome, *acoes)
    assert saida.count("compra: 0") == saida.count("uso: 0") == 2, saida
    time.sleep(1.5)

    def vestir(numero, casa):
        sql(f"""update data."Item" i set "ItemSlot" = {casa} from data."Character" c, config."ItemDefinition" d
          where i."ItemStorageId" = c."InventoryId" and c."Name" = '{nome}' and d."Id" = i."DefinitionId" and d."Group" = 13 and d."Number" = {numero}""")

    # Casas do inventário: 8 é o mascote, 10 é o primeiro anel, e a partir da 12 é a mochila.
    medidas = []
    for oque, esperado, casas in (("só o anel", 1, (40, 10)), ("só o mascote", 1.3, (8, 41)), ("os dois", 1.6, (8, 10))):
        for numero, casa in zip((123, 122), casas):
            vestir(numero, casa)
        lugar(nome, mapa, x, y)
        saida = jogar(nome, "esperar:2", "diz:/espia", f"cacar:{monstro}:30", "esperar:1")
        valores = [int(v) for v in re.findall(rf"xp: {monstro} (\d+)", saida)]
        assert len(valores) >= 20, f"{oque}: só {len(valores)} mortes: {saida[-600:]}"
        medidas.append((oque, esperado, espia(saida)[0]["amais"], mean(valores), len(valores)))
    falhas = []
    for oque, esperado, a_mais, media, mortes in medidas:
        razao = media / medidas[0][3]
        print(f"{oque}: XP x{razao:.2f} em {mortes} mortes, e no servidor +{a_mais:.0%}")
        if abs(razao / esperado - 1) > .09 or abs(1 + a_mais - esperado) > .001:
            falhas.append(f"{oque}: XP x{razao:.2f}, e devia ser x{esperado:g}")
    assert not falhas, "\n- ".join(["", *falhas])
    return "o Anel do Esqueleto da loja dá mais 30% de XP junto do Mascote Esqueleto"


def festa():
    """O efeito do item de festa volta na entrada com o tempo que falta, contado também fora do jogo, e a morte o tira de vez."""
    nome = "fes" + sufixo
    criar(nome, 0, 130, 130)
    sql(f"""insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
      select gen_random_uuid(), c."InventoryId", d."Id", case d."Number" when 46 then 40 else 41 end, 1, 0, false, 0, 0 from data."Character" c, config."ItemDefinition" d
      where c."Name" = '{nome}' and d."Group" = 14 and d."Number" in (46, 87)""")
    (h1, antes), = icones(jogar(nome, "esperar:2", "usar:40:0", "esperar:1", "usar:41:0", "esperar:2", "icones"))
    time.sleep(10)
    saida = jogar(nome, "esperar:4", "icones", "diz:/espia")
    (h2, depois), = icones(saida)
    print(f"antes de sair {antes}, na volta {depois}, {h2 - h1} s depois")
    assert set(antes) == set(depois) == {80}, "a pétala devia ficar no lugar da bênção, e voltar"
    assert h2 - h1 >= 10 and abs(antes[80] - depois[80] - (h2 - h1)) <= 3, "o relógio parou fora do jogo"
    guardado = f"select count(*) from loja.efeitos where personagem = {dele(nome)}"
    # O efeito só volta dois segundos depois da entrada: quem morre antes e quem morre depois disso têm de perder do mesmo jeito.
    for quando in ("esperar:4", None):
        assert sql(guardado) == "1", "o efeito devia estar guardado antes da morte"
        fim = jogar(nome, *filter(None, [quando]), "diz:/espia morrer", "esperar:6", "icones")
        assert "morreu" in fim, "o personagem não morreu: " + fim[-1500:]
        assert sql(guardado) == "0", f"o efeito voltaria depois da morte ({quando or 'logo na entrada'})"
        assert icones(fim)[0][1] == {}, "o efeito continuou ligado depois da morte"
        if quando:
            sql(f"insert into loja.efeitos (personagem, efeito, ate) values ({dele(nome)}, 80, now() + interval '20 minutes')")
    return "o item de festa volta com o tempo que falta, um troca o outro, e a morte tira"


partes = {f.__name__: f for f in (troca, xp, drop, atributos, recupera, grupo, festa, mascote, par)}
falharam = []
for parte in sys.argv[2:] or partes:
    try:
        print(f"-- {parte} {time.strftime('%T')}", flush=True)
        print("ok", partes[parte](), flush=True)
    except Exception:
        traceback.print_exc()
        sys.stderr.flush()
        falharam.append(parte)
if falharam:
    raise SystemExit("FALHA nos selos: " + ", ".join(falharam))
