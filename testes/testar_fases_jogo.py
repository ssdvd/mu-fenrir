"""Testa as fases de itens com o jogo no ar. Uso: testar_fases_jogo.py <container do banco> <do jogo> <do backup>

Reinicia o jogo e o backup, muda chances de drop e cria contas direto no banco: só rodar em cópia de teste. Precisa da imagem do bot (testes/carga).
O sorteio em massa, com todos os monstros e caixas, fica em testes/fases; aqui se confere que o jogo de verdade obedece.
"""
import base64
import json
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path

BANCO, JOGO, BACKUP = sys.argv[1:4]
REDE, BOT = os.environ["REDE_BOT"].split(), os.environ.get("IMAGEM_BOT", "mu-online-carga")
manifesto = Path(__file__).parent.parent / "publico/site/app/estatico/atualizacao/versao.json"
SERIAL = json.loads(base64.b64decode(json.loads(manifesto.read_text())["dados"]))["serial"]
sufixo, SENHA = secrets.token_hex(2), secrets.token_hex(8)
GM, ZE = "fgm" + sufixo, "fze" + sufixo
PEDRA, PENDENTE = "14-41", "13-38"


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def docker(*args):
    r = subprocess.run(["docker", *args], capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def bot(modo, conta, *passos):
    ip = docker("inspect", "-f", '{{(index .NetworkSettings.Networks "' + REDE[1] + '").IPAddress}}', JOGO)
    for _ in range(15):
        r = subprocess.run(["docker", "run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, BOT, ip, "45904", modo, conta, SENHA, conta, *passos],
                           capture_output=True, text=True, encoding="utf-8", timeout=180)
        if "login recusado (3)" not in r.stderr:  # 3: a saída anterior ainda não acabou de salvar
            break
        time.sleep(2)
    assert r.returncode == 0, r.stderr[-600:]
    time.sleep(1)  # o jogo salva o personagem ao sair
    return r.stdout.strip()


def itens(saida):
    return [json.loads(linha) for linha in saida.splitlines() if linha.startswith('{"item"')]


def reiniciar(*containers):
    docker("restart", *containers)
    fim = time.time() + 300
    while any(docker("inspect", "-f", "{{.State.Health.Status}}", c) != "healthy" for c in containers):
        assert time.time() < fim, "não voltou em 5 minutos"
        time.sleep(3)


def lugar(conta, mapa, x, y):
    sql(f"""update data."Character" set "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = {mapa} and "Discriminator" = 0),
      "PositionX" = {x}, "PositionY" = {y} where "Name" = '{conta}'""")


def encher(conta, *linhas):
    """Troca o inventário da conta por estes itens: (casa, grupo, número, nível, durabilidade)."""
    valores = ", ".join(str(tuple(v)) for v in linhas)
    sql(f"""create temp table inv as select "InventoryId" id from data."Character" where "Name" = '{conta}';
    delete from data."Item" where "ItemStorageId" in (select id from inv); update data."ItemStorage" set "Money" = 100000000 where "Id" in (select id from inv);
    insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
      select gen_random_uuid(), id, d."Id", v.casa, v.dur, v.nivel, false, 0, 0 from inv, (values {valores}) v(casa, g, n, nivel, dur)
      join config."ItemDefinition" d on d."Group" = v.g and d."Number" = v.n""")


def no_inventario(conta):
    """grupo-número, quantidade de opções excelentes e durabilidade de cada item."""
    r = sql(f"""select d."Group" || '-' || d."Number", (select count(*) from data."ItemOptionLink" l join config."IncreasableItemOption" o on o."Id" = l."ItemOptionId"
        join config."ItemOptionType" t on t."Id" = o."OptionTypeId" where l."ItemId" = i."Id" and t."Name" like 'Excellent%'), i."Durability"::int
      from data."Item" i join config."ItemDefinition" d on d."Id" = i."DefinitionId" join data."Character" c on c."InventoryId" = i."ItemStorageId" where c."Name" = '{conta}'""")
    return [(a, int(b), int(c)) for a, b, c in (linha.split("|") for linha in r.splitlines())]


ESTADO = """select md5(string_agg(t, '' order by t)) from (select 'i' || x::text t from config."ItemDefinition" x union all select 'g' || x::text from config."DropItemGroup" x
  union all select 'm' || x::text from config."GameMapDefinitionDropItemGroup" x union all select 'x' || x::text from config."ItemDropItemGroupItemDefinition" x
  union all select 'd' || x::text from config."DropItemGroupItemDefinition" x union all select 'o' || x::text from config."ItemOptionDefinition" x
  union all select 'c' || x::text from config."ItemCrafting" x union all select 'r' || x::text from config."ItemCraftingResultItem" x
  union all select 'j' || x::text from config."ItemDefinitionItemOptionDefinition" x union all select 'n' || x::text from config."MonsterDefinitionDropItemGroup" x) q"""
fase_de = dict(linha.split("|") for linha in sql("select grupo || '-' || numero, fase from fases.item").splitlines())


def confere_itens(caidos, fase, origem):
    fora = [i for i in caidos if int(fase_de[i["item"]]) > fase or i["excelentes"] > (3 if i["item"].startswith("13-") else 2)]
    assert not fora, f"{origem} na fase {fase}: {fora}"


def missoes(numeros, chance=None):
    """Lê a chance dos itens das missões da Sevina e do Marlon. Com chance, troca antes."""
    onde = f"""(select r."DropItemGroupId" from config."QuestDefinition" q join config."QuestItemRequirement" r on r."QuestDefinitionId" = q."Id"
      where q."Group" = 0 and q."Number" in ({numeros}))"""
    if chance:
        sql(f"""update config."DropItemGroup" set "Chance" = {chance} where "Id" in {onde}""")
    return sql(f"""select "Chance" from config."DropItemGroup" where "Id" in {onde}""").splitlines()


# 1. Subir de novo sem mudar nada.
sql("select fases.drops_por_mapa(); select fases.joias_dos_monstros()")  # se uma rodada anterior parou no meio, a chance ainda está alta
if missoes("0, 1") == ["1"] * 8:
    missoes("0, 1", 0.005)
assert missoes("0, 1") == ["0.005"] * 8 and missoes("2, 3") == ["0.005"] * 5, "chance dos itens das missões"
antes = sql(ESTADO)
assert sql("select fase from fases.estado") == "1"
desde = sql("select mudou_em from fases.estado")
reiniciar(BACKUP, JOGO)
assert sql(ESTADO) == antes and sql("select mudou_em from fases.estado") == desde, "subir de novo mudou a configuração"
assert "já estava aplicada" in docker("logs", "--tail", "20", BACKUP)
print("ok fase 1 aplicada na subida, e a segunda subida não muda nada")

# Contas, e itens que o Zé já tinha: um set bloqueado com as 6 excelentes, um item com socket e um anel, no inventário e no baú.
sql("\n".join(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{c}', public.crypt('{SENHA}', public.gen_salt('bf', 8)), '', '', now(), {estado}, 0, '', false);""" for c, estado in ((GM, 2), (ZE, 0))))
for c in (GM, ZE):
    bot("comandos", c)
sql(f"""update data."Character" set "CharacterStatus" = 32 where "Name" = '{GM}';
update data."StatAttribute" s set "Value" = 32767 from config."AttributeDefinition" a, data."Character" c where a."Id" = s."DefinitionId" and c."Id" = s."CharacterId"
  and c."Name" = '{GM}' and a."Designation" in ('Base Vitality', 'Base Agility'); -- para aguentar os monstros de Kanturu
do $$ declare v uuid := gen_random_uuid(); dep uuid; novo uuid; r record; begin
  insert into data."ItemStorage" ("Id", "Money") values (v, 0); update data."Account" set "VaultId" = v where "LoginName" = '{ZE}';
  foreach dep in array array[v, (select "InventoryId" from data."Character" where "Name" = '{ZE}')] loop
    for r in select * from (values (8, 29, 40, 15), (0, 26, 44, 11), (13, 9, 47, 0), (10, 1, 64, 15)) x(g, n, casa, nivel) loop
      novo := gen_random_uuid();
      insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
        select novo, dep, d."Id", r.casa, 50, r.nivel, false, d."MaximumSockets", 0 from config."ItemDefinition" d where d."Group" = r.g and d."Number" = r.n;
      insert into data."ItemOptionLink" ("Id", "ItemOptionId", "ItemId", "Level", "Index")
        select gen_random_uuid(), o."Id", novo, 0, 0 from data."Item" i join config."ItemDefinitionItemOptionDefinition" x on x."ItemDefinitionId" = i."DefinitionId"
        join config."IncreasableItemOption" o on o."ItemOptionDefinitionId" = x."ItemOptionDefinitionId" join config."ItemOptionType" t on t."Id" = o."OptionTypeId"
        where i."Id" = novo and t."Name" like 'Excellent%';
    end loop;
  end loop; end $$;""")
DO_ZE = f"""select count(*) || ' ' || md5(string_agg(i::text || coalesce((select string_agg(l::text, ',' order by l."Id") from data."ItemOptionLink" l where l."ItemId" = i."Id"), ''), ';' order by i."Id"))
  from data."Item" i where i."ItemStorageId" in (select "VaultId" from data."Account" where "LoginName" = '{ZE}' union select "InventoryId" from data."Character" where "Name" = '{ZE}')"""
bot("comandos", ZE)
guardados = sql(DO_ZE)
assert int(guardados.split()[0]) >= 8, guardados  # os 8 daqui e os que o personagem ganha ao nascer

def torre_de_kanturu(ate):
    """Vencer o evento abre a torre por 23 horas. Aqui se grava direto até quando ela fica aberta; vale na próxima subida do jogo."""
    sql(f"""update config."PlugInConfiguration" set "CustomConfiguration" = regexp_replace("CustomConfiguration", '"TowerOpenUntilUtc": *(null|"[^"]*")',
      '"TowerOpenUntilUtc": ' || {ate}) where "TypeId" = 'a8f3c2d1-9e74-4ecb-8963-08a3697278c4'""")


# 2. Drops, caixas e máquina na fase 1. Só aqui a chance dos itens de Kanturu e das joias sobe, para aparecerem em poucas mortes.
sql("""update config."DropItemGroup" set "Chance" = 0.5 where "Id"::text like 'fa5e0001-%' or "Id"::text like 'fa5e0002-%'""")
missoes("0, 1", 1)
torre_de_kanturu("'null'")
reiniciar(JOGO)
matar = [p for _ in range(5) for p in (*["dizer:/createmonster 576"] * 3, "dizer:/createmonster 354", "dizer:/killall", "esperar:4000")]
em_lorencia = []
# Os monstros de Lorencia vão até o nível 20 e pouco: item de nível 60 para cima só pode ser do Narcondra.
altos = set(sql("""select "Group" || '-' || "Number" from config."ItemDefinition" where "Group" <= 11 and "DropLevel" >= 60""").splitlines())
rodadas = 0
joias = set()
while rodadas < 16 and not (any(i["item"] in altos for i in em_lorencia) and "12-15" in joias and len(joias) >= 3):  # é sorteio: 15 mortes às vezes não bastam
    lugar(GM, 0, 134, 78)  # fora da cidade, onde monstro nasce. É a cada rodada porque sair do jogo leva o personagem de volta para a cidade
    em_lorencia += itens(bot("itens", GM, *matar))
    joias = {i["item"] for i in em_lorencia} & {"12-15", "14-13", "14-14", "14-16", "14-22"}
    rodadas += 1
confere_itens(em_lorencia, 1, "monstro")
assert any(i["item"] in altos for i in em_lorencia), f"o Narcondra (nível 120) não deu equipamento: {em_lorencia}"
assert not any(i["item"] in (PEDRA, PENDENTE) for i in em_lorencia), "item de Kanturu caiu em Lorencia"
assert "12-15" in joias and len(joias) >= 3, f"poucas joias, e a chance estava alta: {joias}"
x, y = sql("""select s."X1", s."Y1" from config."MonsterSpawnArea" s join config."GameMapDefinition" g on g."Id" = s."GameMapId" join config."MonsterDefinition" m
  on m."Id" = s."MonsterDefinitionId" where g."Number" = 37 and m."Number" = 354 and s."X1" = s."X2" order by s."X1", s."Y1" limit 1""").split("|")
em_kanturu = []
for _ in range(10):  # sorteio também: para quando os dois já saíram
    lugar(GM, 37, x, y)
    em_kanturu += itens(bot("itens", GM, *matar))
    if {PEDRA, PENDENTE} <= {i["item"] for i in em_kanturu}:
        break
confere_itens(em_kanturu, 1, "monstro")
assert any(i["item"] == PENDENTE for i in em_kanturu), f"o Moonstone Pendant não caiu em Kanturu: {em_kanturu}"
pedras = sum(i["item"] == PEDRA for i in em_kanturu)
assert pedras, f"a Gemstone não caiu em Kanturu: {em_kanturu}"
print(f"ok monstros: {len(em_lorencia)} itens em Lorencia, em {rodadas} rodadas, com {len(joias)} tipos de joia e nada de Kanturu; {len(em_kanturu)} em Kanturu, com o pendente e {pedras} Gemstones; todos da fase 1")


def cacar_na_missao(mapa, numero, minimo, maximo):
    """Com a missão ativa (ou sem nenhuma), mata dois monstros da faixa de nível e devolve o que caiu das missões da segunda classe.

    Cada caça é em um mapa: o OpenMU só guarda 512 quedas no chão por mapa, cada uma por 1 minuto, e o /killall quase enche."""
    monstro = sql(f"""select m."Number" from config."MonsterDefinition" m join config."MonsterAttribute" a on a."MonsterDefinitionId" = m."Id"
      join config."AttributeDefinition" d on d."Id" = a."AttributeDefinitionId" join config."MonsterSpawnArea" s on s."MonsterDefinitionId" = m."Id"
      where split_part(d."Designation", '||', 1) = 'Level' and a."Value" between {minimo} and {maximo} and s."Id"::text like 'f3e41700-%' order by 1 limit 1""")
    sql(f"""delete from data."CharacterQuestState" where "CharacterId" = (select "Id" from data."Character" where "Name" = '{GM}');
    insert into data."CharacterQuestState" ("Id", "ActiveQuestId", "CharacterId", "Group", "ClientActionPerformed")
      select gen_random_uuid(), q."Id", c."Id", 0, false from data."Character" c, config."QuestDefinition" q join config."CharacterClass" k on k."Id" = q."QualifiedCharacterId"
      where c."Name" = '{GM}' and k."Number" = 4 and q."Group" = 0 and q."Number" = {numero}""")
    lugar(GM, mapa, *sql(f"""select s."X1", s."Y1" from config."MonsterSpawnArea" s join config."GameMapDefinition" g on g."Id" = s."GameMapId"
      where g."Number" = {mapa} and s."Id"::text like 'f3e41700-%' order by 1, 2 limit 1""").split("|"))
    saida = itens(bot("itens", GM, *[f"dizer:/createmonster {monstro}"] * 2, "esperar:1500", "dizer:/killall", "esperar:4000"))  # o monstro demora a entrar no mapa
    assert saida, f"nada caiu no mapa {mapa}"
    return {i["item"] for i in saida} & {"14-23", "14-24", "14-25", "14-26", "14-68"}


# O robô é Cavaleiro Negro. A chance está em 100%: o que não cair é porque a regra não deixa.
vistos = [cacar_na_missao(*c) for c in ((80, -1, 45, 60), (81, 0, 45, 60), (57, 0, 62, 76), (34, 1, 62, 76), (33, 1, 45, 60))]
assert vistos == [set(), {"14-23"}, set(), {"14-24"}, set()], f"itens das missões da segunda classe: {vistos}"
sql(f"""delete from data."CharacterQuestState" where "CharacterId" = (select "Id" from data."Character" where "Name" = '{GM}')""")
missoes("0, 1", 0.005)
print("ok segunda classe: Pergaminho e Espada Quebrada só caem com a missão ativa e na faixa de nível dela; chance de 5 em 1.000 no banco")


def abrir_caixas(fase):
    lugar(GM, 0, 143, 126)
    encher(GM, *[(12 + n, 14, 11, 12, 1) for n in range(60)])
    caidos = itens(bot("itens", GM, *[f"largar:{12 + n}" for n in range(60)], "esperar:1000"))
    confere_itens(caidos, fase, "Kundun +5")
    assert not any(i[0] == "14-11" for i in no_inventario(GM)), "sobrou caixa sem abrir"
    assert caidos and all(i["excelentes"] >= 1 for i in caidos), caidos
    return caidos


caidos = abrir_caixas(1)
print(f"ok 60 Box of Kundun +5 na fase 1: {len(caidos)} itens, no máximo {max(i['excelentes'] for i in caidos)} excelentes: {', '.join(sorted(i['item'] for i in caidos))}")

# A mistura das cerejas tem 100% de chance de cada opção excelente: é a que mais força o limite.
lugar(GM, 3, 181, 126)
encher(GM, *[(12 + n, 14, 90, 0, 255) for n in range(8)])
# Uma entrada no jogo por mistura: ao sair, o que está na máquina volta ao inventário.
saida = [bot("itens", GM, "falar:450:10", f"por:{12 + n}:0", "misturar:41", "esperar:500") for n in range(8)]
feitos = [i for i in no_inventario(GM) if i[0] != "14-90"]
assert len(feitos) == 8 and all(int(fase_de[i]) <= 1 for i, _, _ in feitos), (feitos, saida)
assert max(e for _, e, _ in feitos) == 2, feitos
print("ok máquina, mistura das cerejas: 8 itens da fase 1, todos com", sorted({e for _, e, _ in feitos}), "excelentes")

# Fenrir é de outra fase: a receita é recusada e os materiais ficam.
lugar(GM, 3, 181, 104)
encher(GM, (12, 13, 32, 0, 20), (32, 13, 33, 0, 20), (52, 12, 15, 0, 1))
materiais = sorted(no_inventario(GM))
saida = bot("itens", GM, "falar:238:3", "por:12:0", "por:32:1", "por:52:2", "misturar:25", "esperar:700")
assert sorted(no_inventario(GM)) == materiais, (no_inventario(GM), saida)
print("ok máquina, Fenrir: recusada na fase 1, sem perder os materiais")

# O evento de Kanturu só deixa entrar com o Moonstone Pendant.
sql(f"""update data."StatAttribute" s set "Value" = 380 from config."AttributeDefinition" a, data."Character" c where a."Id" = s."DefinitionId" and c."Id" = s."CharacterId"
  and c."Name" = '{GM}' and a."Designation" = 'Level'""")
lugar(GM, 38, 141, 189)
encher(GM, (12, 14, 41, 0, 1))
sem = bot("itens", GM, "dizer:/startkanturu", "esperar:4000", "falar:367:0", "kanturu", "esperar:2000")
lugar(GM, 38, 141, 189)
encher(GM, (9, 13, 38, 0, 200), (12, 14, 41, 0, 1))
com = bot("itens", GM, "falar:367:0", "kanturu", "esperar:3000")
assert "mapa: 39" not in sem and "mapa: 39" in com, (sem, com)
print("ok evento de Kanturu: recusa sem o Moonstone Pendant e deixa entrar com ele")

# 3. /fase.
assert "Fase atual: 1 " in bot("comandos", GM, "/fase")
estado = sql("select fase, aplicado, mudou_em, quem from fases.estado")
recusas = bot("comandos", GM, "/fase 0", "/fase 6", "/fase dois", "/fase -1")
assert recusas.count("vai de 1 a 5") == 3 and "Use: /fase" in recusas, recusas
assert "/fase" not in {json.loads(x)["comando"] for x in bot("comandos", ZE, "/fase 3").splitlines() if x.startswith("{")}, "o jogador comum vê o /fase"
assert sql("select fase, aplicado, mudou_em, quem from fases.estado") == estado, "um pedido recusado mudou a fase"
assert "Fase 2 " in bot("comandos", GM, "/fase 2")
reiniciar(BACKUP, JOGO)
assert sql("select fase || ' ' || quem from fases.estado") == f"2 {GM}" and "Fase atual: 2 " in bot("comandos", GM, "/fase")
caidos = abrir_caixas(2)
assert any(fase_de[i["item"]] == "2" for i in caidos), f"nenhum item da fase 2 saiu: {caidos}"
print(f"ok /fase 2: vale depois de reiniciar, e a Kundun +5 já dá itens da fase 2 ({sum(fase_de[i['item']] == '2' for i in caidos)} de {len(caidos)})")
bot("comandos", ZE)
assert sql(DO_ZE) == guardados, "itens guardados mudaram na fase 2"
assert "Fase 1 " in bot("comandos", GM, "/fase 1")
reiniciar(BACKUP, JOGO)
assert "Fase atual: 1 " in bot("comandos", GM, "/fase")
abrir_caixas(1)
assert sql(ESTADO) == antes, "a fase 1 não voltou igual ao que era"
print("ok /fase 1: volta igual ao que era; valor inválido e jogador comum não mudam nada")
bot("comandos", ZE)
assert sql(DO_ZE) == guardados, "itens guardados mudaram"

# 4. Da Gemstone à Joia da Harmonia, na fase 1: com o evento vencido, a torre abre (sem pedir o pendente) e a Elphis refina.
torre_de_kanturu("""'"' || to_char(now() at time zone 'utc' + interval '2 hours', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') || '"'""")
reiniciar(JOGO)
harmonia = []
for _ in range(6):  # o refino dá certo em 80% das vezes
    lugar(GM, 38, 141, 189)
    encher(GM, (12, 14, 41, 0, 1))
    saida = bot("itens", GM, "falar:367:0", "kanturu", "esperar:3000", "dizer:/teleport 77 175", "esperar:1500", "falar:368:6", "por:12:0", "misturar:33", "esperar:700")
    assert "mapa: 39" in saida and "mistura: " in saida, saida
    harmonia = [i for i in no_inventario(GM) if i[0] == "14-42"]
    if harmonia:
        break
torre_de_kanturu("'null'")
assert harmonia, saida
print("ok Elphis: transforma a Gemstone em Joia da Harmonia")
print("ok os itens guardados no inventário e no baú, até os bloqueados, continuam iguais")
print("TUDO OK")
