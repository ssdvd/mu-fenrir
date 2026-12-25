"""Testa poções nas cidades, pilha de 255 e a pergunta do reset, com um personagem de verdade.

Uso: testar_pocoes_reset.py <container do banco> [cidade] [pilha] [reset] [mercado] [maca]   (sem nomes, roda tudo)

As contas são criadas direto no banco. Só rodar em cópia de teste. Precisa da imagem do bot (testes/carga).
"""
import base64
import json
import os
import secrets
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BANCO = sys.argv[1]
IP, REDE = os.environ["IP_BOT"], os.environ.get("REDE_BOT", "").split()
# COMANDO_BOT troca a imagem por outro jeito de chamar o bot.
BOT = os.environ.get("COMANDO_BOT", "").split() or [os.environ.get("IMAGEM_BOT", "mu-online-carga")]
manifesto = Path(__file__).parent.parent / "publico/site/app/estatico/atualizacao/versao.json"
SERIAL = json.loads(base64.b64decode(json.loads(manifesto.read_text())["dados"]))["serial"]
sufixo, SENHA = secrets.token_hex(2), secrets.token_hex(8)
CASA = 12  # primeira casa da mochila


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def jogar(nome, *passos):
    r = subprocess.run(["docker", "run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, "-e", "LENTIDAO=" + os.environ.get("LENTIDAO", "1"), *BOT, IP, "45904", "roteiro", nome, SENHA, nome, *passos],
                       capture_output=True, text=True, encoding="utf-8", timeout=180)
    assert r.returncode == 0, (r.stdout + r.stderr)[-900:]
    return r.stdout


def criar(nome):
    sql(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
      values (gen_random_uuid(), '{nome}', public.crypt('{SENHA}', public.gen_salt('bf', 8)), '', '', now(), 0, 0, '', false)""")
    jogar(nome)


def por(nome, mapa, x, y, zen=10_000_000, itens=()):
    """Personagem fora do jogo: muda o lugar e o Zen e troca tudo o que há na mochila. itens = (casa, número da poção, quantidade)."""
    linhas = "".join(f"""insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
      select gen_random_uuid(), c."InventoryId", d."Id", {casa}, {q}, 0, false, 0, 0 from data."Character" c, config."ItemDefinition" d
      where c."Name" = '{nome}' and d."Group" = 14 and d."Number" = {n};""" for casa, n, q in itens)
    sql(f"""update data."Character" set "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = {mapa}), "PositionX" = {x}, "PositionY" = {y} where "Name" = '{nome}';
      update data."ItemStorage" set "Money" = {zen} where "Id" = (select "InventoryId" from data."Character" where "Name" = '{nome}');
      delete from data."Item" where "ItemSlot" >= 12 and "ItemStorageId" = (select "InventoryId" from data."Character" where "Name" = '{nome}');{linhas}""")


def mochila(nome):
    return dict(tuple(map(int, l.split("|"))) for l in sql(f"""select i."ItemSlot", i."Durability"::int from data."Item" i join data."Character" c
      on c."InventoryId" = i."ItemStorageId" where c."Name" = '{nome}' and i."ItemSlot" >= 12 order by 1""").split())


def zen(nome):
    return int(sql(f"""select s."Money" from data."ItemStorage" s join data."Character" c on c."InventoryId" = s."Id" where c."Name" = '{nome}'"""))


def casas_da_vida_grande(npc):
    return [int(c) for c in sql(f"""select i."ItemSlot" from data."Item" i join config."MonsterDefinition" m on m."MerchantStoreId" = i."ItemStorageId" and m."Number" = {npc}
      join config."ItemDefinition" d on d."Id" = i."DefinitionId" and d."Group" = 14 and d."Number" = 3 where i."Level" = 0 order by i."Durability" desc""").split()]


def cidade(caso):
    nome, lugar, npc, mapa, x, y, casa = caso
    criar(nome)
    por(nome, mapa, x, y)
    grande = casas_da_vida_grande(npc)[0]
    saida = jogar(nome, f"falar:{npc}", f"comprar:{grande}", "fechar")
    assert mochila(nome) == {CASA: 255} and zen(nome) == 10_000_000 - 255 * 1500, (lugar, saida, mochila(nome), zen(nome))
    return "compra em " + lugar


def pilha():
    nome = "pil" + sufixo
    criar(nome)
    grande, de_tres = casas_da_vida_grande(242)  # a Lala, em Noria, é quem vende o pacote de 3 da combinação
    por(nome, 3, 174, 124, itens=[(CASA, 3, 249)])
    # 249 + 3 + 3 fecha 255; os 3 seguintes abrem outra pilha, e o pacote de 255 sempre vem inteiro.
    s = jogar(nome, "falar:242", *[f"comprar:{de_tres}"] * 3, f"comprar:{grande}", "fechar")
    assert mochila(nome) == {CASA: 255, CASA + 1: 3, CASA + 2: 255} and zen(nome) == 10_000_000 - 264 * 1500, (s, mochila(nome), zen(nome))

    por(nome, 7, 25, 17, itens=[(CASA, 3, 200), (CASA + 1, 3, 100), (CASA + 2, 6, 20), (CASA + 3, 6, 30)])
    # Juntar passando do teto deixa a sobra; juntar na pilha cheia não faz nada; as de mana somam.
    s = jogar(nome, f"mover:{CASA}:{CASA + 1}", f"mover:{CASA}:{CASA + 1}", f"mover:{CASA + 2}:{CASA + 3}")
    assert mochila(nome) == {CASA: 45, CASA + 1: 255, CASA + 3: 50}, (s, mochila(nome))

    # Baú: guarda e tira a pilha cheia. Loja: vende 255 por um terço do preço.
    s = jogar(nome, "falar:240", f"guardar:{CASA + 1}:0", "fechar")
    assert mochila(nome) == {CASA: 45, CASA + 3: 50}, (s, mochila(nome))
    antes = zen(nome)
    s = jogar(nome, "falar:240", f"retirar:0:{CASA + 1}", "fechar", "esperar:1", "falar:253", f"vender:{CASA + 1}", "fechar")
    assert mochila(nome) == {CASA: 45, CASA + 3: 50} and zen(nome) - antes == 255 * 1500 // 3, (s, mochila(nome), zen(nome) - antes)
    # Pacote de 255 com pilha parcial: abre outra pilha e a parcial fica como estava. O preço de cada pacote vem por unidade.
    por(nome, 7, 25, 17, itens=[(CASA, 3, 100)])
    jogar(nome, "falar:253", *(f"comprar:{c}" for c in range(8)), "fechar")
    assert mochila(nome) == {CASA: 100, **{CASA + 1 + i: 255 for i in range(8)}}, mochila(nome)
    pago = 10_000_000 - zen(nome)
    # O mesmo total que o cliente mostra (PrecoDaPilha.cs): sem ele, a média sairia por 84.100.
    assert pago == 5100 + 20_400 * 3 + 84_150 * 2 + 382_500 * 2, pago
    # Sem Zen para o pacote: nada muda.
    por(nome, 7, 25, 17, 382_499, itens=[(CASA, 3, 100)])
    s = jogar(nome, "falar:253", "comprar:3", "fechar")
    assert "compra: recusada" in s and mochila(nome) == {CASA: 100} and zen(nome) == 382_499, (s, mochila(nome), zen(nome))
    # Mochila cheia: o pacote de 255 é recusado sem cobrar, e o de 3 ainda entra na pilha parcial.
    cheia = {CASA + i: 255 for i in range(64)} | {CASA: 100}
    por(nome, 3, 174, 124, itens=[(c, 3, q) for c, q in cheia.items()])
    s = jogar(nome, "falar:242", f"comprar:{grande}", f"comprar:{de_tres}", "fechar")
    assert "compra: recusada" in s and mochila(nome) == cheia | {CASA: 103} and zen(nome) == 10_000_000 - 4500, (s, mochila(nome), zen(nome))
    return "pilha: compra, junta, guarda, tira e vende sem passar de 255; pilha parcial, falta de Zen e mochila cheia"


def reset():
    nome = "rst" + sufixo
    criar(nome)
    NIVEL, RESETS = "560931ad-0901-4342-b7f4-fd2e2fcc0563", "89a891a7-f9f9-4ab5-af36-12056e53a5f7"
    dele = f"""(select "Id" from data."Character" where "Name" = '{nome}')"""

    def ficha():
        valor = lambda a: f"""(select "Value"::int from data."StatAttribute" where "DefinitionId" = '{a}' and "CharacterId" = {dele})"""
        return tuple(map(int, sql(f"""select {valor(NIVEL)}, {valor(RESETS)}, "LevelUpPoints" from data."Character" where "Name" = '{nome}'""").split("|")))

    def preparar(nivel, resets, dinheiro):
        por(nome, 0, 131, 127, dinheiro)
        sql(f"""update data."StatAttribute" set "Value" = case "DefinitionId" when '{NIVEL}' then {nivel} else {resets} end
          where "DefinitionId" in ('{NIVEL}', '{RESETS}') and "CharacterId" = {dele};
          update data."Character" set "LevelUpPoints" = 7 where "Name" = '{nome}'""")
        assert ficha() == (nivel, resets, 7), ficha()

    # O bônus inicial entrou na primeira vez que ele jogou, em criar(): 5 resets, os 1.000 pontos deles e 1.500 a mais.
    assert ficha() == (1, 5, 2500), ficha()
    intacto = (400, 100, 7)
    preparar(400, 100, 500_000_000)
    # Um sim sem pergunta não vale. A pergunta sem resposta é o que o servidor vê no não, no fechar e na queda.
    s = jogar(nome, "sim", "falar:371", "esperar:2")
    assert "janela: 15 1" in s and "Reset 101 de 500: custa 101.000.000 de Zen e rende 250 pontos." in s and "21.750 pontos" in s, s
    assert "saída" not in s and ficha() == intacto and zen(nome) == 500_000_000, (s, ficha())
    s = jogar(nome, "sim")
    assert "saída" not in s and ficha() == intacto, ("a pergunta de antes de sair ainda valia", s)
    s = jogar(nome, "falar:371", *["andar:1"] * 3, "sim")
    assert "se afastou" in s and "saída" not in s and ficha() == intacto, (s, ficha())
    por(nome, 0, 131, 127, 500_000_000)
    s = jogar(nome, "falar:371", "falar:257", "sim")
    assert "Feche as outras janelas" in s and "saída" not in s and ficha() == intacto, (s, ficha())
    por(nome, 0, 131, 127, 500_000_000)
    s = jogar(nome, "falar:371", "falar:371", "sim3", "sim")
    assert s.count("saída") == 1 and ficha() == (10, 101, 21_750) and zen(nome) == 399_000_000, (s, ficha(), zen(nome))
    for nivel, resets, dinheiro, motivo in ((399, 0, 10_000_000, "nível 400"), (400, 1, 1_999_999, "Falta Zen"), (400, 500, 2_000_000_000, "todos os 500")):
        preparar(nivel, resets, dinheiro)
        s = jogar(nome, "falar:371", "sim")
        assert motivo in s and "janela" not in s and ficha() == (nivel, resets, 7) and zen(nome) == dinheiro, (s, ficha())
    return "reset: pergunta, não, longe, outra janela, sim repetido (um reset só) e requisitos"


def mercado():
    nome, bau = "mer" + sufixo, f"00000000-0000-4000-8000-00000000{sufixo}"
    criar(nome)
    r = sql(f"""begin; insert into data."ItemStorage" ("Id", "Money") values ('{bau}', 0);
      update data."Account" set "VaultId" = '{bau}' where "LoginName" = '{nome}';
      insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
        select gen_random_uuid(), '{bau}', d."Id", d."Number", case d."Number" when 3 then 255 else 1 end, 0, false, 0, 0
        from config."ItemDefinition" d where d."Group" = 14 and d."Number" in (3, 6);
      select dados ->> 'numero' || '=' || coalesce(dados ->> 'quantidade', '') || coalesce(recusa, '') from site.mercado_itens('{nome}'); rollback""")
    assert r.split() == ["3=255", "6="], r
    return "mercado: mostra a pilha de 255 e aceita vender"


def maca():
    nome = "mac" + sufixo
    criar(nome)
    dele = f"""(select "Id" from data."Character" where "Name" = '{nome}')"""
    atributo = lambda x: f"""(select "Id" from config."AttributeDefinition" where split_part("Designation", '||', 1) = '{x}')"""

    def cura(numero):
        """Quanto de vida ganha no nível 120, bem abaixo do máximo, com um item destes (ou nenhum) na mochila."""
        por(nome, 0, 131, 127, itens=[(CASA, numero, 5)] if numero is not None else [])
        sql("".join(f"""update data."StatAttribute" set "Value" = {v} where "DefinitionId" = {atributo(a)} and "CharacterId" = {dele};"""
                    for a, v in (("Level", 120), ("Base Vitality", 3000), ("Current Health", 100))))
        s = jogar(nome, *([f"usar:{CASA}:0"] if numero is not None else []), "esperar:2")
        assert numero is None or mochila(nome) == {CASA: 4}, (numero, s, mochila(nome))
        return float(sql(f"""select "Value" from data."StatAttribute" where "DefinitionId" = {atributo("Current Health")} and "CharacterId" = {dele}""")) - 100

    nada, maca, pequena = cura(None), cura(0), cura(1)
    # 8% contra 10% da vida máxima. O que o personagem recupera sozinho entra nas três medidas.
    assert maca - nada > 100 and .7 < (maca - nada) / (pequena - nada) < .9, (nada, maca, pequena)
    return f"maçã: no nível 120 cura {maca - nada:.0f}, e a Pequena Poção de Cura, {pequena - nada:.0f}"


# Lugar onde o personagem entra, ao lado do vendedor, e a primeira casa das poções na loja dele.
CIDADES = [(n + sufixo, *resto) for n, *resto in (
    ("are", "Arena", 253, 6, 99, 116, 0), ("atl", "Atlans", 253, 7, 25, 17, 0), ("aid", "Aida", 253, 33, 86, 10, 0),
    ("kan", "Kanturu Relíquias", 253, 38, 76, 103, 0), ("vul", "Vulcanus", 253, 63, 121, 131, 0), ("cry", "Crywolf", 251, 34, 145, 16, 96),
    ("dev", "Devias", 245, 2, 0, 0, 0), ("nor", "Noria", 242, 3, 0, 0, 0), ("elv", "Elveland", 415, 51, 0, 0, 0))]
for i, c in enumerate(CIDADES):
    if c[4] == 0:  # as que já vendiam: entra no lugar do NPC, lido do banco
        x, y = map(int, sql(f"""select s."X1", s."Y1" from config."MonsterSpawnArea" s join config."MonsterDefinition" d on d."Id" = s."MonsterDefinitionId"
          join config."GameMapDefinition" m on m."Id" = s."GameMapId" where d."Number" = {c[2]} and m."Number" = {c[3]} limit 1""").split("|"))
        CIDADES[i] = (*c[:4], x, y, c[6])
assert sql("""select string_agg("Number"::text, ' ' order by "Number") from config."ItemDefinition" where "Group" = 14 and "Durability" = 255 and "Number" < 41""") \
    == "0 1 2 3 4 5 6 7 8 35 36 37 38 39 40"
assert sql("""select string_agg(distinct d."Number" || '+' || i."Level" || '=' || i."Durability", ' ') from data."Item" i join config."ItemDefinition" d on d."Id" = i."DefinitionId"
  join config."MonsterDefinition" m on m."MerchantStoreId" = i."ItemStorageId" where d."Group" = 14 and d."Number" <= 8 and i."Durability" <> 255""") == "3+0=3", "poção fora do pacote de 255"
falhas = 0
with ThreadPoolExecutor(int(os.environ.get("AO_MESMO_TEMPO", 3))) as p:  # três por vez: é o limite de contas por IP
    partes = [(cidade, c) for c in CIDADES] + [(pilha,), (reset,), (mercado,), (maca,)]
    for tarefa in [p.submit(*f) for f in partes if not sys.argv[2:] or f[0].__name__ in sys.argv[2:]]:
        try:
            print("ok", tarefa.result(), flush=True)
        except Exception as e:  # mostra todas as falhas de uma vez
            falhas += 1
            print("FALHOU", repr(e).replace("\\n", "\n"), flush=True)
print("TUDO OK" if not falhas else f"{falhas} falha(s)")
sys.exit(bool(falhas))
