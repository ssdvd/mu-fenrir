"""Testa a janela de atributos (/atributos e o botão "Ver tudo") com o robô. Uso: testar_atributos.py <container do banco>

As contas são criadas direto no banco. Só rodar em cópia de teste, com o plugin /espia. Precisa da imagem do bot (testes/carga).
Compara o que a janela mostra com os atributos que o servidor usa, em cada tipo de classe, e confere se a tela cabe e se o /add continua somando.
"""
import base64
import json
import os
import re
import secrets
import shlex
import subprocess
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BANCO, IP = sys.argv[1], os.environ["IP_BOT"]
manifesto = Path(__file__).parent.parent / "publico/site/app/estatico/atualizacao/versao.json"
SERIAL = json.loads(base64.b64decode(json.loads(manifesto.read_text())["dados"]))["serial"]
BOT = shlex.split(os.environ["BOT_CMD"]) if "BOT_CMD" in os.environ else [
    "docker", "run", "--rm", *os.environ.get("REDE_BOT", "").split(), "-e", "SERIAL=" + SERIAL, os.environ.get("IMAGEM_BOT", "mu-online-carga")]
SENHA, sufixo = secrets.token_hex(8), secrets.token_hex(2)
EXPANDIR_VIDA, COMANDO = 48, "6af2c9df-3ae4-4721-8462-9a8ec7f56fe4"
IS_VIP, XP = "195474d6-59a2-4033-9c30-8628ecc0097e", "d48a9d05-533a-4556-9fc3-f71c8bec4b8e"
VOLTA_VIDA = "0a427a13-3708-4125-ba83-a2df7c0753b8"  # quanto da vida máxima volta sozinho; sem item nem árvore master é 0
# conta: classe, as linhas de dano que ela tem e quantos atributos
CLASSES = {"cav": (4, ["Dano físico"], 4), "mag": (0, ["Dano mágico"], 4), "gla": (12, ["Dano físico", "Dano mágico"], 4), "lor": (16, ["Dano físico"], 5), "inv": (20, ["Dano mágico", "Dano de maldição"], 4)}


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def bot(modo, conta, *resto):
    r = subprocess.run([*BOT, IP, "45904", modo, conta, SENHA, *map(str, resto)], capture_output=True, text=True, encoding="utf-8", timeout=100)
    assert r.returncode == 0, r.stderr[-600:]
    return r.stdout


def ler(rml):
    """Da tela pronta: título, quem é, {linha: (valor, azul)} e {atributo: (texto, largura da barra)}. Falha se não for bem formada ou não couber."""
    raiz = ET.fromstring(f"<x>{rml}</x>")
    com = lambda e, c: [x for x in e.iter() if c in x.get("class", "").split()]  # noqa: E731
    texto = lambda e: "".join(e.itertext())  # noqa: E731
    um = lambda e, c: texto(com(e, c)[0])  # noqa: E731
    linhas = {um(l, "t-li"): (um(l, "t-valor-li"), "sobe" in l.get("class").split()) for l in com(raiz, "li")}
    linhas |= {um(l, "t-el"): (um(l, "t-ev"), "sobe" in l.get("class").split()) for l in com(raiz, "el")}
    base = {um(a, "t-at"): (um(a, "t-pontos"), com(a, "barra")[0][0].get("style")) for a in com(raiz, "at")}
    # As alturas são as do chat_command.rcss. A janela começa em 32, e o botão de sair, em 395.
    alto = 10 + 5 + 16.5 * len(com(raiz, "par")) + 13 * len(com(raiz, "assunto")) + 11 * len(com(raiz, "li")) + 23
    assert alto <= 360, f"não cabe: {alto}"
    assert all(len(com(f, "lt")) <= 5 for f in com(raiz, "ficha")), "ficha comprida demais"
    return um(raiz, "titulo-pronta"), um(raiz, "t-quem"), linhas, base


def criar(nome):
    sql(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
      values (gen_random_uuid(), '{nome}', public.crypt('{SENHA}', public.gen_salt('bf', 6)), '', '', now(), 0, 0, '', false);""")
    bot("comandos", nome, nome)  # a primeira entrada cria o personagem, com o nome da conta
    sql(f"""update data."Character" set "CharacterClassId" = (select "Id" from config."CharacterClass" where "Number" = {CLASSES[nome[:3]][0]}), "LevelUpPoints" = 500,
        "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = 0 and "Discriminator" = 0), "PositionX" = 175, "PositionY" = 120 where "Name" = '{nome}';
      update data."StatAttribute" s set "Value" = case split_part(d."Designation", '||', 1) when 'Level' then 400 when 'Base Strength' then 18450 when 'Base Agility' then 12300 else 9800 end
        from config."AttributeDefinition" d, data."Character" c where d."Id" = s."DefinitionId" and c."Id" = s."CharacterId" and c."Name" = '{nome}'
          and split_part(d."Designation", '||', 1) in ('Level', 'Base Strength', 'Base Agility', 'Base Vitality', 'Base Energy', 'Current Health', 'Current Mana', 'Current Ability');
      insert into data."SkillEntry" ("Id", "SkillId", "CharacterId", "Level") select gen_random_uuid(), s."Id", c."Id", 0 from config."Skill" s, data."Character" c where s."Number" = {EXPANDIR_VIDA} and c."Name" = '{nome}';""")
    if nome.startswith("lor"):
        sql(f"""insert into data."StatAttribute" ("Id", "CharacterId", "DefinitionId", "Value") select gen_random_uuid(), "Id", '{COMANDO}', 9800 from data."Character" where "Name" = '{nome}'""")
    if nome.startswith("cav"):
        sql(f"""insert into data."AccountAttributeGrant" ("Id", "AttributeId", "AccountId", "Value", "ValidUntil") select gen_random_uuid(), a::uuid, "Id", v, now() + interval '9 days'
          from data."Account", (values ('{IS_VIP}', 1), ('{XP}', 0.25)) x(a, v) where "LoginName" = '{nome}'""")

    if nome.startswith("inv"):
        sql(f"""insert into data."AccountAttributeGrant" ("Id", "AttributeId", "AccountId", "Value", "ValidUntil") select gen_random_uuid(), '{VOLTA_VIDA}', "Id", 0.05, now() + interval '9 days'
          from data."Account" where "LoginName" = '{nome}'""")


def conferir(nome):
    classe, danos, quantos = CLASSES[nome[:3]]
    saida = bot("roteiro", nome, nome, "diz:/espia", "diz:/atributos", "esperar:1", "magia:48", "esperar:1", "diz:/add str 65535", "esperar:1",
                "diz:/add str 10", "esperar:1", "diz:/add ene 40000", "diz:/atributos", "esperar:1")
    telas = [ler(x) for x in re.findall(r"^janela pronta: (.*)$", saida, re.M)]
    assert len(telas) == 3 and len(re.findall(r"^lista depois da janela: \d\d", saida, re.M)) == 3, saida[-3000:]
    (titulo, quem, linhas, base), (_, _, com_vida, _), (_, _, _, depois) = telas
    assert titulo == "Atributos" and re.fullmatch(r"[\w ]+, nível 400(, \d+ resets?)?", quem) and len(quem) <= 42, (titulo, quem)
    v = {k: float(x) for k, x in re.findall(r"(\w+)=(-?[\d.]+)", "".join(re.findall(r"^aviso: .*espia (.*)$", saida, re.M | re.I)).replace("aviso", " ") + " " + " ".join(re.findall(r"espia (.*)", saida)))}
    n = lambda x: f"{int(x + .001):,}".replace(",", ".")  # noqa: E731
    assert [x for x in linhas if x.startswith("Dano ")] == danos and len(base) == quantos, (linhas, base)
    assert base["Força"] == ("18.450", "width: 56.3%;") and depois["Força"][0] == "18.460", (base, depois)  # 65.535 abriu a janela e não somou; 10 somou
    assert depois["Energia"] == base["Energia"], "somou mais pontos do que havia"
    if "Dano físico" in danos:
        assert linhas["Dano físico"][0] == f"{n(v['fismin'])} a {n(v['fismax'])}", (linhas, v)
    if classe == 0:
        assert linhas["Dano mágico"][0] == f"{n(v['magmin'])} a {n(v['magmax'])}", (linhas, v)
    velocidade = v["magico" if classe in (0, 20) else "ataque"]
    assert linhas["Velocidade de ataque"][0] == f"{n(velocidade)} de 200" and linhas["Defesa"][0] == n(v["defesafinal"]), (linhas, v)
    for linha, chave in (("Chance de crítico", "critico"), ("Chance de excelente", "excelente")):
        assert linhas[linha][0] == f"{v[chave] * 100:g}%".replace(".", ","), (linhas, v)
    recupera = nome.startswith("inv")
    assert linhas["Mana"][0].endswith("a cada 3 s") and not linhas["Vida"][1] and not com_vida["Mana"][1], (linhas, com_vida)
    if recupera:
        antes, com = (int(re.fullmatch(r"\+([\d.]+) a cada 7 s", x["Vida"][0])[1].replace(".", "")) for x in (linhas, com_vida))
        assert com > antes and com_vida["Vida"][1], ("Expandir Vida ligada tinha de aumentar a recuperação e deixar a vida azul", linhas, com_vida)
    else:
        assert linhas["Vida"] == com_vida["Vida"] == ("0", False), ("quem não recupera vida não pode ter o 0 em azul", linhas, com_vida)
    vip = nome.startswith("cav")
    assert linhas["Drop de itens"] == ("40%" if vip else "30%", vip), linhas
    return f"{quem}: {dict(linhas)}\n   {base}"


contas = [c + sufixo for c in CLASSES]
with ThreadPoolExecutor(3) as p:
    list(p.map(criar, contas))
    for r in p.map(conferir, contas):
        print("ok", r)
print("ok atributos: a janela mostra o que o servidor usa, abre pelo comando e pelo botão, cabe em toda classe, e o /add segue somando")
