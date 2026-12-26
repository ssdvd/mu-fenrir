"""Testa as missões do herói e do combo para quem passou delas (publico/jogo/trava/MissoesDoMarlon.cs). Uso: testar_missoes_marlon.py <container do banco>

As contas são criadas direto no banco e são de game master, para criar um Marlon ao lado, na arena dourada: o de verdade muda de cidade.
O drop do Anel da Honra e da Pedra Negra é de 1 em 1.000, então aqui eles entram pelo banco. PROVAR_QUEDA=1 mata monstros e exige que a pedra caia, seja pega e sirva:
só passa com a chance do grupo da missão em 1 no banco e o jogo reiniciado depois disso.
Só rodar em cópia de teste. Precisa da imagem do bot (testes/carga).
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

BANCO = sys.argv[1]
IP, REDE = os.environ["IP_BOT"], os.environ.get("REDE_BOT", "").split()
SERIAL = json.loads(base64.b64decode(json.loads((Path(__file__).parent.parent / "publico/site/app/estatico/atualizacao/versao.json").read_text())["dados"]))["serial"]
SENHA, sufixo, VEZES = secrets.token_hex(8), secrets.token_hex(2), 3
COMBO, HEROI = "0b648f95-e9c1-4afd-90a6-3dd954bf6995", "4a847231-171b-4fe2-a203-009cb4a26227"
GRUPO, RICO = 7003, 100_000_000
OFERTA, PEDIDO, PRONTO = "Clique de novo para aceitar", "Traga a Pedra Negra", "o combo está liberado"
OFERTA_HEROI, PEDIDO_HEROI, PRONTO_HEROI = "A missão do herói custa 3", "Traga o Anel da Honra", "Você agora é um herói"
# caso: classe, última missão terminada, nível, Zen, missões do Marlon já feitas, casa
CASOS = {
    "mes": (7, 6, 400, RICO, (HEROI,), (160, 136)),  # Mestre da Lâmina
    "lam": (6, 4, 400, RICO, (HEROI,), (160, 139)),  # Cavaleiro da Lâmina que já fez a primeira do Devin
    "fil": (6, 2, 400, RICO, (HEROI,), (163, 136)),  # Cavaleiro da Lâmina na vez do combo: segue a do OpenMU
    "tem": (7, 6, 400, RICO, (HEROI, COMBO), (163, 139)),
    "bai": (7, 6, 219, RICO, (HEROI,), (166, 136)),
    "pob": (7, 6, 400, 1_999_999, (HEROI,), (166, 139)),
    "amb": (7, 6, 400, RICO, (), (169, 136)),  # perdeu as duas
    "mag": (3, 6, 400, RICO, (), (169, 139)),  # terceiras classes sem a do herói
    "elf": (11, 6, 400, RICO, (), (172, 136)),
    "inv": (23, 6, 400, RICO, (), (172, 139)),
    "alm": (2, 4, 400, RICO, (), (175, 136)),  # segunda classe que passou da vez
    "vez": (10, 1, 400, RICO, (), (175, 139)),  # Elfa Musa na vez da do herói
    "due": (13, 6, 400, RICO, (), (178, 136)),  # Mestre do Duelo não tem missão com o Marlon
}
HEROIS = ("amb", "mag", "elf", "inv", "alm")
ALVO = "alv"


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def jogar(caso, *passos, modo="roteiro"):
    nome = caso + sufixo
    r = subprocess.run(["docker", "run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, os.environ.get("IMAGEM_BOT", "mu-online-carga"), IP, "45904", modo, nome, SENHA, nome, *passos],
                       capture_output=True, text=True, encoding="utf-8", timeout=170)
    assert r.returncode == 0, (caso, (r.stdout + r.stderr)[-900:])
    time.sleep(1.5)  # a saída grava o personagem
    return r.stdout


def dele(caso):
    return f"""(select "Id" from data."Character" where "Name" = '{caso + sufixo}')"""


def zen(caso):
    return int(sql(f"""select s."Money" from data."ItemStorage" s join data."Character" c on c."InventoryId" = s."Id" where c."Id" = {dele(caso)}"""))


def feita(caso, qual):
    return int(sql(f"""select coalesce(max("Value"), 0)::int from data."StatAttribute" where "CharacterId" = {dele(caso)} and "DefinitionId" = '{qual}'"""))


def combo(caso):
    return feita(caso, COMBO)


def pontos(caso):
    """Pontos por nível, pontos livres e se tem a Flecha Infinita."""
    return sql(f"""select (select s."Value"::int from data."StatAttribute" s join config."AttributeDefinition" d on d."Id" = s."DefinitionId" where s."CharacterId" = c."Id"
        and split_part(d."Designation", '||', 1) = 'Points per Level up'), c."LevelUpPoints",
        (select count(*) from data."SkillEntry" e join config."Skill" k on k."Id" = e."SkillId" where e."CharacterId" = c."Id" and k."Number" = 77)
      from data."Character" c where c."Id" = {dele(caso)}""")


def missoes(caso):
    """De cada grupo: última terminada e ativa."""
    return sql(f"""select s."Group", f."Number", a."Number" from data."CharacterQuestState" s left join config."QuestDefinition" f on f."Id" = s."LastFinishedQuestId"
      left join config."QuestDefinition" a on a."Id" = s."ActiveQuestId" where s."CharacterId" = {dele(caso)} order by 1""").splitlines()


def pedras(caso):
    return int(sql(f"""select count(*) from data."Item" i join config."ItemDefinition" d on d."Id" = i."DefinitionId" join data."Character" c on c."InventoryId" = i."ItemStorageId"
      where c."Id" = {dele(caso)} and d."Group" = 14 and d."Number" = 24 and i."Level" = 1"""))


def por_item(caso, casa, nivel, numero=24):
    """Uma Espada Quebrada (24) ou um Pergaminho do Imperador (23). No +1 são a Pedra Negra e o Anel da Honra."""
    sql(f"""insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
      select gen_random_uuid(), c."InventoryId", d."Id", {casa}, 1, {nivel}, false, 0, 0 from data."Character" c, config."ItemDefinition" d
      where c."Id" = {dele(caso)} and d."Group" = 14 and d."Number" = {numero}""")


todos = [*CASOS, ALVO]
sql("".join(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{n + sufixo}', public.crypt('{SENHA}', public.gen_salt('bf', 6)), '', '', now(), 2, 0, '', false);""" for n in todos))
with ThreadPoolExecutor(8) as p:  # a primeira entrada cria o personagem
    list(p.map(lambda n: jogar(n, "esperar:2"), todos))
for n in todos:
    classe, ultima, nivel, dinheiro, feitas, (x, y) = CASOS.get(n, (4, None, 400, RICO, (), (161, 136)))
    sql(f"""update data."StatAttribute" s set "Value" = case split_part(d."Designation", '||', 1) when 'Level' then {nivel} when 'Base Vitality' then 30000 when 'Current Health' then 50000
          else {100 if n == ALVO else 1000} end from config."AttributeDefinition" d where d."Id" = s."DefinitionId" and s."CharacterId" = {dele(n)}
          and split_part(d."Designation", '||', 1) in ('Level', 'Base Strength', 'Base Agility', 'Base Vitality', 'Base Energy', 'Current Health');
      update data."Character" set "CharacterStatus" = {0 if n == ALVO else 32}, "CharacterClassId" = (select "Id" from config."CharacterClass" where "Number" = {classe}),
        "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = 0 and "Discriminator" = 0), "PositionX" = {x}, "PositionY" = {y} where "Id" = {dele(n)};
      update data."ItemStorage" set "Money" = {dinheiro} where "Id" = (select "InventoryId" from data."Character" where "Id" = {dele(n)});""")
    if ultima:
        sql(f"""insert into data."CharacterQuestState" ("Id", "LastFinishedQuestId", "CharacterId", "Group", "ClientActionPerformed")
          select gen_random_uuid(), q."Id", {dele(n)}, 0, false from config."QuestDefinition" q left join config."CharacterClass" k on k."Id" = q."QualifiedCharacterId"
          where q."Group" = 0 and q."Number" = {ultima} and coalesce(k."Number", {classe}) <= {classe} order by k."Number" desc limit 1""")
    for qual in feitas:
        sql(f"""insert into data."StatAttribute" ("Id", "DefinitionId", "CharacterId", "Value") values (gen_random_uuid(), '{qual}', {dele(n)}, 1)""")
sql(f"""insert into data."SkillEntry" ("Id", "SkillId", "CharacterId", "Level") select gen_random_uuid(), "Id", {dele('mes')}, 0 from config."Skill" where "Number" in (22, 42, 43)""")

MARLON = ("diz:/createmonster 229", "falar:229")
with ThreadPoolExecutor(8) as p:
    saidas = dict(zip(CASOS, p.map(lambda n: jogar(n, *MARLON, *["falar:229"] * (2 if n in ("mes", "lam", *HEROIS) else 1)), CASOS)))
falhas = 0


def conferir(titulo, certo, detalhe=""):
    global falhas
    falhas += not certo
    print("ok" if certo else "FALHOU", titulo, "" if certo else f"\n{detalhe}", flush=True)


for n, titulo in (("mes", "Mestre da Lâmina"), ("lam", "Cavaleiro da Lâmina que passou da vez")):
    s = saidas[n]
    ultima = CASOS[n][1]
    conferir(f"{titulo}: diz o preço, cobra uma vez só e pede a Pedra Negra", s.count(OFERTA) == 1 and s.count(PEDIDO) == 2 and zen(n) == RICO - 2_000_000, (s, zen(n)))
    conferir(f"{titulo}: a missão fica guardada sem mexer na fila original", missoes(n) == [f"0|{ultima}|", f"{GRUPO}||3"] and combo(n) == 0, missoes(n))
for n, titulo, fala in (("bai", "nível 219: manda voltar no 220", "Volte no nível 220"), ("pob", "sem Zen: não aceita", "Falta Zen")):
    conferir(titulo, saidas[n].count(fala) == 2 and OFERTA not in saidas[n] and zen(n) == CASOS[n][3] and missoes(n) == ["0|6|"], saidas[n])
for n, titulo in (("fil", "quem está na vez segue a missão de sempre"), ("tem", "quem já fez as duas não recebe a oferta"),
                  ("vez", "a Elfa Musa na vez da do herói segue a de sempre"), ("due", "classe sem missão com o Marlon não recebe a oferta")):
    conferir(titulo, not any(t in saidas[n] for t in ("missão do", "Traga")) and zen(n) == RICO and len(missoes(n)) == 1, saidas[n])

for n in HEROIS:
    s, ultima = saidas[n], CASOS[n][1]
    conferir(f"{n}, sem a do herói: preço, uma cobrança só e o pedido do anel", s.count(OFERTA_HEROI) == 1 and s.count(PEDIDO_HEROI) == 2 and "missão do combo" not in s and zen(n) == RICO - 3_000_000
             and missoes(n) == [f"0|{ultima}|", "7002||2"], (s, zen(n), missoes(n)))
    por_item(n, 71, 1, 23)
antes = {n: [int(v) for v in pontos(n).split("|")] for n in HEROIS}
with ThreadPoolExecutor(8) as p:
    saidas = dict(zip(HEROIS, p.map(lambda n: jogar(n, *MARLON, *["falar:229"] * (2 if n == "amb" else 1)), HEROIS)))
for n in HEROIS:
    s, (por_nivel, livres, flecha) = saidas[n], antes[n]
    certo = [por_nivel + 1, livres + 180, 1 if n == "elf" else flecha]
    conferir(f"{n}: com o anel vira herói, com 180 pontos pelos níveis já passados", s.count(PRONTO_HEROI) == 1 and feita(n, HEROI) == 1 and [int(v) for v in pontos(n).split("|")] == certo
             and "7002|2|" in missoes(n), (s, antes[n], pontos(n), missoes(n)))
    if n != "amb":
        conferir(f"{n}: não oferece mais nada", OFERTA not in s and zen(n) == RICO - 3_000_000, s)
conferir("quem perdeu as duas recebe a do combo logo depois", saidas["amb"].count(OFERTA) == 1 and missoes("amb") == ["0|6|", "7002|2|", "7003||3"] and zen("amb") == RICO - 5_000_000, (saidas["amb"], missoes("amb")))

if os.environ.get("PROVAR_QUEDA"):
    monstro = sql("""select m."Number" from config."MonsterDefinition" m join config."MonsterAttribute" a on a."MonsterDefinitionId" = m."Id" join config."AttributeDefinition" d on d."Id" = a."AttributeDefinitionId"
      where split_part(d."Designation", '||', 1) = 'Level' and a."Value" between 78 and 108 and m."ObjectKind" = 0 order by 1 limit 1""")
    matar = [f"dizer:/createmonster {monstro}"] * 4 + ["esperar:1500", "dizer:/killall", "esperar:2000"]
    com, sem = (jogar(n, *matar, "pegar:14-24", modo="itens") for n in ("lam", "tem"))  # um de cada vez: o /killall mata os do mapa todo
    conferir("a Pedra Negra cai de monstro só para quem está na missão, e se deixa pegar", '"14-24"' in com and pedras("lam") > 0 and '"14-24"' not in sem, (monstro, com, sem))
    s = jogar("lam", *MARLON)
    conferir("a pedra que caiu libera o combo", PRONTO in s and combo("lam") == 1 and missoes("lam") == ["0|4|", f"{GRUPO}|3|"], (s, missoes("lam")))

por_item("mes", 70, 0)
s = jogar("mes", *MARLON)
conferir("a Espada Quebrada comum não serve", PEDIDO in s and combo("mes") == 0, s)
por_item("mes", 71, 1)
with ThreadPoolExecutor(2) as p:
    alvo = p.submit(jogar, ALVO, "esperar:35")
    s = jogar("mes", *MARLON, f"combo:{ALVO}{sufixo}:22:42:43:{VEZES}", "falar:229")
    alvo.result()
conferir("com a pedra, libera o combo, que já sai sem entrar de novo", s.count(PRONTO) == 1 and s.count("usei: 59\n") == VEZES, s)
conferir("fica gravado, a pedra some e a fila original segue igual", combo("mes") == 1 and pedras("mes") == 0 and missoes("mes") == ["0|6|", f"{GRUPO}|3|"], (combo("mes"), pedras("mes"), missoes("mes")))
with ThreadPoolExecutor(2) as p:
    alvo = p.submit(jogar, ALVO, "esperar:30")
    s = jogar("mes", *MARLON, f"combo:{ALVO}{sufixo}:22:42:43:{VEZES}")
    alvo.result()
conferir("vale na entrada seguinte, e o Marlon não oferece de novo", s.count("usei: 59\n") == VEZES and OFERTA not in s and combo("mes") == 1, s)
print("TUDO OK" if not falhas else f"{falhas} falha(s)")
sys.exit(bool(falhas))
