"""Testa no jogo o nível dos anéis e pendentes excelentes: de monstro, de boss e de caixa. Uso: testar_aneis.py <container do banco> <do jogo>

Para não depender da sorte, põe o +4 em 100%, uma aranha que só dá excelente e a Kundun +5 com um anel, um pendente e uma arma; no fim desfaz.
As chances de verdade são medidas em testes/fases. Reinicia o jogo duas vezes: só rodar em cópia de teste. Precisa da imagem do bot (testes/carga).
"""
import base64
import json
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path

BANCO, JOGO = sys.argv[1:3]
REDE, BOT = os.environ["REDE_BOT"].split(), os.environ.get("IMAGEM_BOT", "mu-online-carga")
SERIAL = json.loads(base64.b64decode(json.loads((Path(__file__).parent.parent / "publico/site/app/estatico/atualizacao/versao.json").read_text())["dados"]))["serial"]
NOME, SENHA = "ane" + secrets.token_hex(2), secrets.token_hex(8)
PLUGIN, CACA, GRUPO, ARANHA, EROHIM = "7c0c1e52-54d3-4c0b-9e9e-4d55414e4549", "7c0c1e52-54d3-4c0b-9e9e-455843414341", "7e57e000-0000-4000-8000-00000000a4e1", 3, 295
PECAS = "((13, 8), (13, 12), (0, 0))"  # Anel do Gelo, Pendente do Raio e Kris


def docker(*args, entrada=None):
    r = subprocess.run(["docker", *args], input=entrada, capture_output=True, text=True, encoding="utf-8", timeout=180)
    assert r.returncode == 0, (r.stdout + r.stderr)[-900:]
    return r.stdout.strip()


def sql(texto):
    return docker("exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-1", "-U", "postgres", "-d", "openmu", entrada=texto)


def reiniciar():
    docker("restart", JOGO)
    fim = time.time() + 300
    while docker("inspect", "-f", "{{.State.Health.Status}}", JOGO) != "healthy":
        assert time.time() < fim, "não voltou em 5 minutos"
        time.sleep(3)


def jogar(*passos):
    ip = docker("inspect", "-f", '{{(index .NetworkSettings.Networks "' + REDE[1] + '").IPAddress}}', JOGO)
    saida = docker("run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, BOT, ip, "45904", "itens", NOME, SENHA, NOME, *passos)
    time.sleep(2)
    return [json.loads(linha) for linha in saida.splitlines() if linha.startswith('{"item"')]


def conferir(origem, itens):
    exc = [i for i in itens if i["excelentes"]]
    joias, outros = [i for i in exc if i["item"].startswith("13-")], [i for i in exc if not i["item"].startswith("13-")]
    assert joias and all(i["nivel"] == 4 for i in joias) and all(i["nivel"] == 0 for i in outros), (origem, exc)
    print(f"ok {origem}: {len(joias)} anéis e pendentes +4 e {len(outros)} armas +0", flush=True)


sql(f"""create schema teste_aneis;
create table teste_aneis.plugin as select "CustomConfiguration" c from config."PlugInConfiguration" where "TypeId" = '{PLUGIN}';
create table teste_aneis.caixa as select x.* from config."ItemDropItemGroupItemDefinition" x join config."ItemDropItemGroup" g on g."Id" = x."ItemDropItemGroupId"
  join config."ItemDefinition" d on d."Id" = g."ItemDefinitionId" where d."Group" = 14 and d."Number" = 11 and g."SourceItemLevel" = 12;
update config."PlugInConfiguration" set "CustomConfiguration" = '{{"Mais1": 0, "Mais2": 0, "Mais3": 0, "Mais4": 100}}' where "TypeId" = '{PLUGIN}';
update config."PlugInConfiguration" set "CustomConfiguration" = '{{"Full": 100, "DuasOpcoes": 0}}' where "TypeId" = '{CACA}';
delete from config."ItemDropItemGroupItemDefinition" x using teste_aneis.caixa c where c."ItemDropItemGroupId" = x."ItemDropItemGroupId";
insert into config."ItemDropItemGroupItemDefinition" ("ItemDropItemGroupId", "ItemDefinitionId") select distinct c."ItemDropItemGroupId", d."Id" from teste_aneis.caixa c, config."ItemDefinition" d
  where (d."Group", d."Number") in {PECAS};
insert into config."DropItemGroup" ("Id", "GameConfigurationId", "Description", "Chance", "ItemType") select '{GRUPO}', "Id", 'teste', 1, 2 from config."GameConfiguration";
insert into config."DropItemGroupItemDefinition" ("DropItemGroupId", "ItemDefinitionId") select '{GRUPO}', "Id" from config."ItemDefinition" where ("Group", "Number") in {PECAS};
insert into config."MonsterDefinitionDropItemGroup" ("MonsterDefinitionId", "DropItemGroupId") select "Id", '{GRUPO}' from config."MonsterDefinition" where "Number" = {ARANHA};
insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{NOME}', public.crypt('{SENHA}', public.gen_salt('bf', 6)), '', '', now(), 2, 0, '', false)""")
try:
    assert json.loads(sql("select c from teste_aneis.plugin")) == {"Mais1": 25, "Mais2": 18, "Mais3": 12, "Mais4": 5}
    reiniciar()
    jogar("esperar:500")
    # Um mapa sem monstros, em uma casa com o chão em volta livre.
    t = bytes.fromhex(sql("""select encode("TerrainData", 'hex') from config."GameMapDefinition" where "Number" = 45 and "Discriminator" = 0"""))[3:]
    x, y = next((x, y) for x in range(20, 235) for y in range(20, 235) if not any(t[a + b * 256] for a in range(x - 4, x + 5) for b in range(y - 4, y + 5)))
    dele = f"""(select "InventoryId" from data."Character" where "Name" = '{NOME}')"""
    sql(f"""update data."Character" set "CharacterStatus" = 32, "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = 45 and "Discriminator" = 0),
      "PositionX" = {x}, "PositionY" = {y} where "Name" = '{NOME}';
    update data."StatAttribute" s set "Value" = 32767 from config."AttributeDefinition" a, data."Character" c where a."Id" = s."DefinitionId" and c."Id" = s."CharacterId"
      and c."Name" = '{NOME}' and split_part(a."Designation", '||', 1) in ('Base Vitality', 'Base Agility', 'Current Health');
    delete from data."Item" where "ItemSlot" >= 12 and "ItemStorageId" = {dele};
    insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
      select gen_random_uuid(), {dele}, d."Id", 12 + i, 1, 12, false, 0, 0 from config."ItemDefinition" d, generate_series(0, 19) i where d."Group" = 14 and d."Number" = 11""")
    da_caca = jogar(*[f"dizer:/createmonster {ARANHA}"] * 12, "esperar:1000", "dizer:/killall", "esperar:2500")
    conferir("monstro comum", da_caca)
    assert all(i["excelentes"] == 2 for i in da_caca if i["excelentes"]), ("com o full em 100%, todo excelente de monstro tem 2 opções", da_caca)
    conferir("caixa de Kundun", jogar(*(f"largar:{12 + i}" for i in range(20)), "esperar:1000"))
    do_boss = []
    for _ in range(6):
        do_boss += jogar(f"dizer:/createmonster {EROHIM}", "esperar:1500", "dizer:/killall", "esperar:2500")
    conferir("boss (Erohim)", do_boss)
finally:
    sql(f"""update config."PlugInConfiguration" set "CustomConfiguration" = (select c from teste_aneis.plugin) where "TypeId" = '{PLUGIN}';
    update config."PlugInConfiguration" set "CustomConfiguration" = '{{"Full": 2, "DuasOpcoes": 5}}' where "TypeId" = '{CACA}';
    delete from config."ItemDropItemGroupItemDefinition" x using teste_aneis.caixa c where c."ItemDropItemGroupId" = x."ItemDropItemGroupId";
    insert into config."ItemDropItemGroupItemDefinition" select * from teste_aneis.caixa;
    delete from config."MonsterDefinitionDropItemGroup" where "DropItemGroupId" = '{GRUPO}';
    delete from config."DropItemGroupItemDefinition" where "DropItemGroupId" = '{GRUPO}';
    delete from config."DropItemGroup" where "Id" = '{GRUPO}';
    drop schema teste_aneis cascade""")
    reiniciar()
print("TUDO OK")
