"""Testa, com jogadores robôs: as falas dos guardas, o Lahap perto dos baús, a loja arrumada de quem vende poção e a abertura das caixas.

Uso: testar_itens_npcs.py <container do banco>. Só rodar em cópia de teste. Precisa da imagem do bot (testes/carga).
"""
import base64
import json
import os
import re
import secrets
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).parent.parent
BANCO, IP, REDE = sys.argv[1], os.environ["IP_BOT"], os.environ.get("REDE_BOT", "").split()
BOT = os.environ.get("IMAGEM_BOT", "mu-online-carga")
SERIAL = json.loads(base64.b64decode(json.loads((RAIZ / "publico/site/app/estatico/atualizacao/versao.json").read_text())["dados"]))["serial"]
sufixo, SENHA = secrets.token_hex(2), secrets.token_hex(8)


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def jogar(nome, *passos):
    r = subprocess.run(["docker", "run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, BOT, IP, "45904", "roteiro", nome, SENHA, nome, *passos],
                       capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert r.returncode == 0, (r.stdout + r.stderr)[-900:]
    return r.stdout


def criar(nome):
    sql(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
      values (gen_random_uuid(), '{nome}', public.crypt('{SENHA}', public.gen_salt('bf', 6)), '', '', now(), 0, 0, '', false)""")
    jogar(nome)


def ir(nome, mapa, x, y):
    sql(f"""update data."Character" set "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = {mapa} and "Discriminator" = 0),
      "PositionX" = {x}, "PositionY" = {y} where "Name" = '{nome}'""")


def guardas():
    nome = "gua" + sufixo
    criar(nome)
    fonte = (RAIZ / "publico/jogo/trava/Guardas.cs").read_text(encoding="utf-8")
    vistos = []
    for npc, mapa, x, y in ((249, 0, 133, 90), (247, 0, 116, 123), (247, 2, 221, 77), (239, 6, 67, 138), (224, 34, None, None)):
        if x is None:  # em Crywolf: ao lado de onde ele nasce
            x, y = map(int, sql(f"""select a."X1" + 1, a."Y1" + 1 from config."MonsterSpawnArea" a join config."MonsterDefinition" m on m."Id" = a."MonsterDefinitionId"
              join config."GameMapDefinition" g on g."Id" = a."GameMapId" where m."Number" = {npc} and g."Number" = {mapa} limit 1""").split("|"))
        ir(nome, mapa, x, y)
        s = jogar(nome, f"falar:{npc}", f"falar:{npc}")
        falas = re.findall(r"^fala: (.+)$", s, re.M)
        assert len(falas) >= 2 and all(f'"{f}"' in fonte for f in falas) and "implementado" not in s, (npc, mapa, s)
        vistos.append(f"{npc} no mapa {mapa}")
    return "guardas falam: " + ", ".join(vistos)


def lahap():
    lugares = [tuple(map(int, l.split("|"))) for l in sql("""select g."Number", a."X1", a."Y1" from config."MonsterSpawnArea" a
      join config."GameMapDefinition" g on g."Id" = a."GameMapId" join config."MonsterDefinition" m on m."Id" = a."MonsterDefinitionId"
      where m."Number" = 256 order by 1, 2""").split()]
    assert len(lugares) == 9 and len({m for m, *_ in lugares}) == 9, lugares  # um por mapa
    longe = sql("""select g."Number" from config."MonsterSpawnArea" b join config."MonsterDefinition" m on m."Id" = b."MonsterDefinitionId" and m."Number" = 240
      join config."GameMapDefinition" g on g."Id" = b."GameMapId" where not exists (select from config."MonsterSpawnArea" a join config."MonsterDefinition" l
      on l."Id" = a."MonsterDefinitionId" and l."Number" = 256 where a."GameMapId" = b."GameMapId" and g."Id" = a."GameMapId")""")
    assert not longe, "cidade com baú e sem Lahap: " + longe
    nome = "lah" + sufixo
    criar(nome)
    for mapa, x, y in lugares:  # o personagem entra no lugar do baú, a três casas
        bx, by = map(int, sql(f"""select a."X1", a."Y1" from config."MonsterSpawnArea" a join config."MonsterDefinition" m on m."Id" = a."MonsterDefinitionId" and m."Number" = 240
          join config."GameMapDefinition" g on g."Id" = a."GameMapId" where g."Number" = {mapa} order by abs(a."X1" - {x}) + abs(a."Y1" - {y}) limit 1""").split("|"))
        ir(nome, mapa, (bx + x) // 2, (by + y) // 2)
        s = jogar(nome, "falar:256", "fechar")
        assert "abriu:" in s, (mapa, x, y, s)
    return f"Lahap abre a janela nos {len(lugares)} lugares, um por cidade, e toda cidade com baú tem o dele"


def lojas():
    sys.path.insert(0, str(RAIZ / "launcher"))
    import vendedores
    tamanhos, tem = vendedores.ler()["tamanhos"], {}
    for l in sql("""select m."Number", i."ItemSlot", d."Group" || '-' || d."Number" || '+' || i."Level" || case when d."Group" = 14 and d."Number" = 3 and i."Durability" = 3 then 'x3' else '' end
        from config."MonsterDefinition" m join data."Item" i on i."ItemStorageId" = m."MerchantStoreId" join config."ItemDefinition" d on d."Id" = i."DefinitionId" """).split():
        npc, casa, item = l.split("|")
        tem.setdefault(int(npc), []).append((int(casa), item))
    quer = vendedores.montar()
    assert set(tem) == set(quer), set(tem) ^ set(quer)
    for npc, casas in tem.items():
        assert sorted(casas) == sorted(quer[npc]), (npc, set(casas) ^ set(quer[npc]))
        vendedores.conferir(npc, casas, tamanhos)
    convites = sql("""select count(*) from data."Item" i join config."MonsterDefinition" m on m."MerchantStoreId" = i."ItemStorageId" join config."ItemDefinition" d on d."Id" = i."DefinitionId"
      where d."Group" = 13 and d."Number" in (16, 17, 18, 29, 49, 50, 51) or d."Group" = 14 and d."Number" in (17, 18, 19)""")
    fora = sql("""select string_agg(d."Name", ', ') from data."Item" i join config."MonsterDefinition" m on m."MerchantStoreId" = i."ItemStorageId" join config."ItemDefinition" d on d."Id" = i."DefinitionId"
      where m."Number" >= 590 and not d."IsActive" """)
    assert convites == "0" and not fora, (convites, fora)
    # O que o convite tem no lugar do NPC: cai de monstro.
    assert sql("""select count(*) from config."DropItemGroup" g join config."GameMapDefinitionDropItemGroup" x on x."DropItemGroupId" = g."Id" where g."Id" = 'f3e41701-0007-4000-8000-000000000001'""") > "50"
    # O Illusion Temple não existe no OpenMU 0.10.1: as peças não caem e o Goblin do Caos não monta o convite.
    templo = sql("""select count(*) from config."GameMapDefinitionDropItemGroup" x join config."DropItemGroupItemDefinition" y on y."DropItemGroupId" = x."DropItemGroupId"
      join config."ItemDefinition" d on d."Id" = y."ItemDefinitionId" where d."Group" = 13 and d."Number" in (49, 50, 51)""")
    receita = sql("""select count(*) from config."ItemCrafting" c join config."MonsterDefinition" m on m."Id" = c."MonsterDefinitionId" where c."Number" = 37""")
    assert (templo, receita) == ("0", "0"), (templo, receita)
    return f"{len(tem)} lojas sem casa vazia no meio, sem item em cima de outro e sem convite de evento"


def classes():
    """Cada vendedor de classe, nas quatro cidades: aparece, abre e vende o primeiro e o último item."""
    sys.path.insert(0, str(RAIZ / "launcher"))
    import vendedores
    quer = vendedores.montar()
    nome = "cla" + sufixo
    criar(nome)
    dele = f"""(select "InventoryId" from data."Character" where "Name" = '{nome}')"""
    npcs = list(vendedores.APARENCIA)
    for mapa, (cidade, pontos, _) in vendedores.LUGARES.items():
        falta = dict(zip(npcs, pontos))
        while falta:  # de cada vez, os que estão perto do primeiro: os outros ficam fora da tela
            x, y = next(iter(falta.values()))
            metade = [n for n, (a, b) in falta.items() if max(abs(a - x), abs(b - y)) <= 7]
            falta = {n: p for n, p in falta.items() if n not in metade}
            ir(nome, mapa, x + 1, y - 1)
            sql(f"""delete from data."Item" where "ItemSlot" >= 12 and "ItemStorageId" = {dele}; update data."ItemStorage" set "Money" = 1000000000 where "Id" = {dele}""")
            passos = [p for n in metade for p in (f"falar:{n}", f"comprar:{max(quer[n])[0]}", f"comprar:{min(quer[n])[0]}", "fechar")]
            s = jogar(nome, *passos)
            assert "fora da tela" not in s and s.count("compra: casa") == 2 * len(metade), (cidade, metade, s)
    return "7 vendedores de classe abrem e vendem em Lorencia, Devias, Noria e Elvenland"


def caixas():
    nome = "cai" + sufixo
    criar(nome)
    ir(nome, 0, 135, 125)
    dele = f"""(select "InventoryId" from data."Character" where "Name" = '{nome}')"""
    niveis = [8, 9, 10, 11, 12] * 4
    sql(f"""delete from data."Item" where "ItemSlot" >= 12 and "ItemStorageId" = {dele};""" + "".join(
        f"""insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
        select gen_random_uuid(), {dele}, d."Id", {12 + i}, 1, {n}, false, 0, 0 from config."ItemDefinition" d where d."Group" = 14 and d."Number" = 11;""" for i, n in enumerate(niveis)))
    s = jogar(nome, *(f"largar:{12 + i}" for i in range(len(niveis))))
    blocos = s.split("> largar:")[1:]
    chao = [re.findall(r"^chão: (\w+)$", b, re.M) for b in blocos]
    # 14-15 é o zen no chão; o pacote traz grupo e número do item logo depois da posição.
    assert all(len(c) == 1 for c in chao), s
    sobrou = sql(f"""select count(*) from data."Item" where "ItemSlot" >= 12 and "ItemStorageId" = {dele}""")
    assert sobrou == "0", (sobrou, s)
    tamanhos = {len(c[0]) // 2 for c in chao}
    return f"{len(niveis)} Kundun abertas: um item no chão em cada uma (pacotes de {sorted(tamanhos)} bytes), e a caixa some"


falhas = 0
with ThreadPoolExecutor(3) as p:  # três contas por IP
    for tarefa in [p.submit(f) for f in (guardas, lahap, lojas, classes, caixas) if not sys.argv[2:] or f.__name__ in sys.argv[2:]]:
        try:
            print("ok", tarefa.result(), flush=True)
        except Exception as e:  # mostra todas as falhas de uma vez
            falhas += 1
            print("FALHOU", repr(e).replace("\\n", "\n")[:3000], flush=True)
print("TUDO OK" if not falhas else f"{falhas} falha(s)")
sys.exit(bool(falhas))
