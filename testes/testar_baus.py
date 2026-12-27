"""Testa os vários baús por conta com jogadores de verdade: troca, Zen, senha, queda no meio e se algum item some ou se repete.

Uso: testar_baus.py <container do banco> [container do jogo]. Com o do jogo, também mata o servidor no meio (só em cópia de teste).
Variáveis: IP_BOT, REDE_BOT e IMAGEM_BOT como nos outros testes; ROBO troca o comando inteiro que roda o robô.
"""
import json
import os
import random
import secrets
import shlex
import subprocess
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).parent.parent
sys.path.insert(0, str(RAIZ / "launcher"))
import loja as catalogo  # noqa: E402

BANCO, JOGO = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None
IP = os.environ["IP_BOT"]
SERIAL = os.environ.get("SERIAL")
if not SERIAL:
    import base64
    manifesto = RAIZ / "publico/site/app/estatico/atualizacao/versao.json"
    SERIAL = json.loads(base64.b64decode(json.loads(manifesto.read_text())["dados"]))["serial"]
ROBO = shlex.split(os.environ.get("ROBO", "")) or ["docker", "run", "--rm", "-i", *os.environ.get("REDE_BOT", "").split(), "-e", "SERIAL=" + SERIAL, os.environ.get("IMAGEM_BOT", "mu-online-carga")]
SENHA, sufixo = secrets.token_hex(8), secrets.token_hex(2)
demoras = []
W = 100000


def na_loja(chave):
    """Do catálogo (launcher/textos/loja.json), na aba Fenrir Coins: "pacote opção moeda", como o robô pede, o número da opção e o preço."""
    _, pacotes, produtos = catalogo.montar()
    pacote, opcao = next(p for p in pacotes if p["chave"] == chave)["seq"], produtos[chave]["opcoes"][0]
    return f"{pacote} {opcao['seq']} {catalogo.MOEDAS['C'][1]}", opcao["seq"], opcao["preco"]


(BAU_EXTRA, OPCAO_EXTRA, PRECO), (EXPANSAO, OPCAO_EXPANSAO, PRECO_EXPANSAO) = na_loja("bau-extra"), na_loja("bau")


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


class Jogador:
    def __init__(self, conta, porta="45904"):
        self.conta, self.avisos = conta, []
        self.p = subprocess.Popen([*ROBO, IP, porta, "bau", conta, SENHA, conta], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
        self.entrou = self.ler()

    def ler(self):
        visto = None
        for linha in self.p.stdout:
            linha = linha.strip()
            if linha == "pronto":
                return visto or True
            if linha.startswith("aviso: "):
                if not linha.endswith(("entrou no jogo.", "entered the game.")):  # anúncio de outro jogador
                    self.avisos.append(linha[7:])
            elif linha.startswith("{"):
                visto = json.loads(linha)
            elif linha.startswith(("presente: ", "troca: ")):
                self.avisos.append(linha)
            elif linha.startswith("falhou"):
                return False
        return None

    def mandar(self, *ordens):
        """Sem esperar resposta do servidor: os pedidos saem colados, como em um clique rápido ou com a rede ruim."""
        self.p.stdin.write("".join(o + "\n" for o in ordens))
        self.p.stdin.flush()
        for _ in ordens:
            r = self.ler()
        return r

    def ver(self, espera=700):
        v = self.mandar(f"esperar {espera}", "ver")
        assert v["erros"] == 0, (self.conta, v, self.avisos[-5:])
        return v

    def abrir(self, n=None):
        if n:
            self.mandar(f"diz /bau {n}")
        self.mandar("guardiao")
        v = self.ver()
        assert v["janela"], (v, self.avisos)
        return v

    def trocar(self, n, *junto):
        """Pede o baú n (com outros pedidos colados) e espera ele abrir: a primeira vez depois de ligar o servidor demora mais."""
        self.avisos.clear()
        inicio = time.time()
        self.mandar(f"diz /bau {n}", *junto)
        while not any(f"Baú {n} de" in a for a in self.avisos):
            assert time.time() - inicio < 15, (self.conta, n, self.avisos, self.mandar("ver"))
            self.mandar("esperar 50")
        demoras.append(time.time() - inicio)
        return self.ver(300)

    def sair(self):
        self.p.stdin.close()
        self.p.wait(30)
        esperar_saida(self.conta)

    def cair(self):
        self.p.stdin.write("cair\n")
        self.p.stdin.flush()
        self.p.wait(30)
        esperar_saida(self.conta)


def esperar_saida(conta):
    """O jogo só solta a conta depois de gravar. Entrar de novo é a prova de que gravou."""
    for _ in range(30):
        r = subprocess.run([*ROBO, IP, "45904", "entrar", conta, SENHA], capture_output=True, text=True, timeout=60).stdout.strip()
        if r == "1":
            time.sleep(1)
            return
        time.sleep(.5)
    raise AssertionError(f"{conta} não saiu do jogo ({r})")


def retrato(conta):
    """Tudo que a conta tem: cada item com o conteúdo inteiro, e o Zen somado. Não olha em que baú está."""
    itens = sql(f"""select i."Id", d."Group", d."Number", i."Level", i."Durability", i."HasSkill", i."SocketCount",
        (select string_agg(l."ItemOptionId"::text || l."Level" || l."Index", ',' order by l."ItemOptionId", l."Index") from data."ItemOptionLink" l where l."ItemId" = i."Id"),
        (select string_agg(j."ItemOfItemSetId"::text, ',' order by j."ItemOfItemSetId") from data."ItemItemOfItemSet" j where j."ItemId" = i."Id")
      from baus_teste.depositos s join data."Item" i on i."ItemStorageId" = s.id join config."ItemDefinition" d on d."Id" = i."DefinitionId" where s.conta = '{conta}' order by 1""").splitlines()
    assert len({i.split("|")[0] for i in itens}) == len(itens)
    return itens, int(sql(f"""select sum(m."Money") from baus_teste.depositos s join data."ItemStorage" m on m."Id" = s.id where s.conta = '{conta}'"""))


def onde(conta):
    """{(depósito, casa): grupo-número+nível}. Depósito 0 é o inventário."""
    return {(int(a), int(b)): c for a, b, c in (x.split("|") for x in sql(f"""select s.numero, i."ItemSlot", d."Group" || '-' || d."Number" || '+' || i."Level"
      from baus_teste.depositos s join data."Item" i on i."ItemStorageId" = s.id join config."ItemDefinition" d on d."Id" = i."DefinitionId" where s.conta = '{conta}'""").splitlines())}


# Item sem dono é item perdido, mesmo que a linha exista. O OpenMU já traz alguns de fábrica (prêmios de missão).
ORFAOS = """select count(*) from data."Item" where "ItemStorageId" is null"""
de_fabrica = sql(ORFAOS)

sql("""create schema if not exists baus_teste;
create or replace view baus_teste.depositos as
  select a."LoginName" conta, 0 numero, c."InventoryId" id from data."Account" a join data."Character" c on c."AccountId" = a."Id"
  union all select "LoginName", 1, "VaultId" from data."Account" where "VaultId" is not null
  union all select a."LoginName", b.numero, b.deposito from baus.baus b join data."Account" a on a."Id" = b.conta""")
contas = {n: f"{n}{sufixo}" for n in ("troca", "clique", "queda", "pin", "caos", "raro", "loja", "junto", "morte", "arruma", "recusa", "par", "cola")}
sql("\n".join(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{c}', public.crypt('{SENHA}', public.gen_salt('bf', 6)), '', '', now(), 0, 0, '{"1234" if n == "pin" else ""}', {str(n == "raro").lower()});""" for n, c in contas.items()))
with ThreadPoolExecutor(2) as p:
    assert all(p.map(lambda c: (j := Jogador(c)).entrou and (j.sair() or True), contas.values()))
# Ao lado do guardião de Lorencia. Baú 1 com uma espada excelente com sorte e adicional, uma armadura, joias soltas, pacotes e caixas.
sql(f"""update data."Character" c set "PositionX" = 146, "PositionY" = 113, "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = 0 order by "Discriminator" limit 1)
  from data."Account" a where a."Id" = c."AccountId" and a."LoginName" like '%{sufixo}';
do $$ declare a record; v uuid; n int := 0; begin for a in select * from data."Account" where "LoginName" like '%{sufixo}' loop
  v := gen_random_uuid(); insert into data."ItemStorage" ("Id", "Money") values (v, 5000000);
  update data."Account" set "VaultId" = v where "Id" = a."Id";
  update data."ItemStorage" set "Money" = 1000000 where "Id" in (select "InventoryId" from data."Character" where "AccountId" = a."Id");
  insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
    select gen_random_uuid(), v, d."Id", x.casa, d."Durability", x.nivel, false, 0, 0 from (values (0, 5, 9, 0), (8, 1, 7, 1), (14, 13, 0, 3), (14, 13, 0, 4), (12, 30, 2, 5), (14, 14, 0, 6),
      (12, 31, 0, 7), (14, 11, 0, 11), (14, 11, 12, 12), (14, 22, 0, 13), (12, 15, 0, 14), (12, 32, 0, 15)) x(g, n, nivel, casa)
    join config."ItemDefinition" d on d."Group" = x.g and d."Number" = x.n;
end loop; end $$;
insert into data."ItemOptionLink" ("Id", "ItemOptionId", "ItemId", "Level", "Index")
  select gen_random_uuid(), o."Id", i."Id", case when t."Name" like 'Option|%' then 4 else 0 end, 0 from data."Item" i join data."Account" a on a."VaultId" = i."ItemStorageId"
  join config."ItemDefinition" d on d."Id" = i."DefinitionId" and d."Group" = 0 join config."ItemDefinitionItemOptionDefinition" l on l."ItemDefinitionId" = d."Id"
  join config."IncreasableItemOption" o on o."ItemOptionDefinitionId" = l."ItemOptionDefinitionId" join config."ItemOptionType" t on t."Id" = o."OptionTypeId"
  where a."LoginName" like '%{sufixo}' and (t."Name" like 'Luck%' or t."Name" like 'Option|%' or t."Name" like 'Excellent%' and o."Number" in (4, 6));""")
# Conta "raro": baú expandido e, na parte de baixo dele, conjunto antigo com bônus, três soquetes com bônus, harmonia e opção de guardião.
sql(f"""create temp table novos as select gen_random_uuid() id, a."VaultId" bau, d."Id" def, x.* from data."Account" a, (values (0, 2, 0, 120, 'antigo'), (0, 26, 3, 121, 'soquete'), (0, 5, 0, 122, 'harmonia'),
  (0, 22, 0, 123, 'guardiao')) x(g, n, soquetes, casa, tipo) join config."ItemDefinition" d on d."Group" = x.g and d."Number" = x.n where a."LoginName" = '{contas["raro"]}';
insert into data."Item" ("Id", "ItemStorageId", "DefinitionId", "ItemSlot", "Durability", "Level", "HasSkill", "SocketCount", "PetExperience")
  select id, bau, def, casa, 40, 11, false, soquetes, 0 from novos;
insert into data."ItemItemOfItemSet" ("ItemId", "ItemOfItemSetId") select n.id, s."Id" from novos n join config."ItemOfItemSet" s on s."ItemDefinitionId" = n.def and s."AncientSetDiscriminator" = 1 where tipo = 'antigo';
insert into data."ItemOptionLink" ("Id", "ItemOptionId", "ItemId", "Level", "Index")
  select gen_random_uuid(), s."BonusOptionId", n.id, 1, 0 from novos n join config."ItemOfItemSet" s on s."ItemDefinitionId" = n.def and s."AncientSetDiscriminator" = 1 where tipo = 'antigo'
  union all select gen_random_uuid(), o.id, n.id, o.nivel, o.i from novos n cross join lateral (
    select op."Id" id, split_part(ot."Name", '||', 1) nome, case when ot."Name" like 'Jewel of Harmony%' then 3 when ot."Name" like 'Socket Option%' then 1 else 0 end nivel,
      (row_number() over (partition by ot."Id" order by op."Number", op."Id") - 1)::int i from config."ItemDefinitionItemOptionDefinition" l
    join config."IncreasableItemOption" op on op."ItemOptionDefinitionId" = l."ItemOptionDefinitionId" join config."ItemOptionType" ot on ot."Id" = op."OptionTypeId" where l."ItemDefinitionId" = n.def) o
  where n.tipo = 'soquete' and (o.nome = 'Socket Option' and o.i < 3 or o.nome = 'Socket Bonus Option' and o.i = 0) or n.tipo = 'harmonia' and o.nome = 'Jewel of Harmony Option' and o.i = 0
    or n.tipo = 'guardiao' and o.nome = 'Guardian Option';""")
tipos = sql(f"""select string_agg(x, ' ') from (select i."ItemSlot" || ':' || count(l.*) || '/' || (select count(*) from data."ItemItemOfItemSet" j where j."ItemId" = i."Id") x
  from data."Item" i join data."Account" a on a."VaultId" = i."ItemStorageId" left join data."ItemOptionLink" l on l."ItemId" = i."Id" where a."LoginName" = '{contas["raro"]}' and i."ItemSlot" >= 120 group by i."Id" order by 1) y""")
assert tipos == "120:1/1 121:4/0 122:1/0 123:2/0", tipos
# Os testes de troca usam 5 baús; os da loja começam com os 2 de toda conta.
sql(f"""insert into baus.contas select "Id", 5 from data."Account" where "LoginName" like '%{sufixo}' and "LoginName" not in ('{contas["loja"]}', '{contas["junto"]}');
select loja.creditar("Id", {W}, 'teste') from data."Account" where "LoginName" in ('{contas["loja"]}', '{contas["junto"]}')""")
# A conta "raro" já tinha a expansão antiga, da conta inteira: a rotina do servidor a mantém no baú 1. Ela também tem um item embaixo do baú 3.
sql((RAIZ / "publico/backup/baus.sql").read_text(encoding="utf-8"))
assert sql(f"""select string_agg(numero::text, ',') from baus.expandidos e join data."Account" a on a."Id" = e.conta where a."LoginName" = '{contas["raro"]}'""") == "1"
antes = {c: retrato(c) for c in contas.values()}
assert len(antes[contas["troca"]][0]) >= 12 and any("," in i for i in antes[contas["troca"]][0]), antes[contas["troca"]]
print(f"ok preparo: {len(contas)} contas com 12 itens no baú de sempre")


def conferir(conta, texto):
    depois = retrato(conta)
    assert depois == antes[conta], (texto, set(antes[conta][0]) ^ set(depois[0]), antes[conta][1], depois[1])
    assert sql(ORFAOS) == de_fabrica, texto
    print("ok", texto)


def livre(ocupadas, usadas):
    """Uma casa do inventário (12 a 75) para item de 1x1."""
    return next(c for c in range(75, 11, -1) if c not in ocupadas and c not in usadas)


def troca():
    c = contas["troca"]
    j = Jogador(c)
    v1 = j.abrir()
    assert len(v1["itens"]) == 12 and v1["zenBau"] == 5000000 and any("Baú 1 de 5" in a for a in j.avisos), (v1, j.avisos)
    espada = v1["itens"]["0"]
    v = j.trocar(2)
    assert v["janela"] and v["itens"] == {} and v["zenBau"] == 0, (v, j.avisos)
    j.mandar("mover 2 0 2 0", "zen guardar 1", "zen tirar 1")
    v = j.ver()
    assert v["janela"] and v["zen"] == 1000000, "o segundo aviso de fechamento fechou o baú novo no servidor"
    v = j.trocar(1)
    assert v["itens"] == v1["itens"], "o baú 1 voltou diferente"
    print("ok troca com a janela aberta: baú 2 vazio, baú 1 volta igual")
    # Do baú 1 para o 2 passando pelo inventário, com a espada cheia de opções, um pacote de joias e Zen.
    j.mandar("mover 2 3 2 130")
    assert "130" not in j.ver()["itens"], "usou a parte de baixo sem ter o baú expandido"
    j.mandar("mover 2 0 0 36", "mover 2 5 0 75", "zen tirar 2000000")
    assert len(j.ver()["itens"]) == 10
    j.trocar(2)
    j.mandar("mover 0 36 2 0", "mover 0 75 2 119", "zen guardar 1500000")
    v2 = j.ver()
    assert v2["itens"]["0"] == espada and set(v2["itens"]) == {"0", "119"} and v2["zenBau"] == 1500000 and v2["zen"] == 1500000, v2
    assert j.trocar(5, "diz /bau 11", "diz /bau 9", "diz /bau x", "diz /bau")["itens"] == {} and sum("número de 1 a 10" in a for a in j.avisos) == 3, j.avisos
    assert sum("baú 9 está trancado" in a for a in j.avisos) == 1, j.avisos
    j.avisos.clear()
    j.mandar("diz /saldo")
    j.ver()
    saldo = " ".join(a[a.index("Joias:" if "Joias:" in a else "Caixas:"):] for a in j.avisos)
    for parte in ("Bênção 32", "Alma 11", "Criação 1", "Caos 1", "Caixa da Sorte 1", "Kundun +5 1", "Fita Vermelha 1"):
        assert parte in saldo, (parte, saldo)
    print("ok /saldo soma inventário e todos os baús:", saldo)
    v = j.ver()
    assert (v["aberto"], v["liberados"]) == (5, 5) and v["saldo"]["Bênção"] == "32" and v["saldo"]["Harmonia"] == "0" and v["saldo"]["Kundun +5"] == "1", v
    assert v["saldo"]["Joias"] == v["saldo"]["Caixas"] == "-" and "Kundun +1" not in v["saldo"], v
    print("ok a tela recebe o baú aberto, quantos estão liberados e o saldo")
    j.mandar("diz /bau 6")
    v = j.ver()
    assert any("baú 6 está trancado" in a for a in j.avisos) and v["aberto"] == 5 and v["janela"], (v, j.avisos)
    j.sair()
    casas = onde(c)
    assert casas[(2, 0)] == "0-5+9" and casas[(2, 119)] == "12-30+2" and (1, 0) not in casas and (1, 5) not in casas, casas
    conferir(c, "itens, opções e Zen iguais depois de sair")
    # O saldo sem abrir nenhum baú extra (lido do banco) e o conteúdo na entrada seguinte.
    j = Jogador(c)
    j.mandar("diz /saldo")
    j.mandar("esperar 700")
    assert all(parte in " ".join(j.avisos) for parte in saldo.replace("Caixas:", "|Caixas:").split(" |")), (j.avisos, saldo)
    v = j.abrir(2)
    assert v["itens"] == v2["itens"] and v["zenBau"] == 1500000, (v, v2)
    j.mandar("fechar", "esperar 300")
    assert not j.ver()["janela"]
    assert j.abrir(1)["zenBau"] == 3000000
    j.sair()
    conferir(c, "outra entrada mostra o mesmo, e o baú fechado e reaberto também")


def colados():
    """Cada pedido é tratado inteiro antes do seguinte. Na 1.6.0, um segundo inscrito na conexão (Inatividade.cs) fazia o jogo ler um pedido por cima do outro."""
    j = Jogador(contas["cola"])
    j.mandar("esperar 3000")  # a escuta da inatividade entra na conexão até um segundo depois do jogador
    j.avisos.clear()
    for _ in range(30):  # o primeiro consulta o banco, e os outros se juntam atrás dele
        j.mandar("diz /bau 9", "diz /bau 11", "diz /bau 8", "diz /bau x", "diz /bau 7", "esperar 100")
    j.ver(1000)
    esperado = ["baú 9 está trancado", "número de 1 a 10", "baú 8 está trancado", "número de 1 a 10", "baú 7 está trancado"] * 30
    trocadas = [(n, a) for n, (e, a) in enumerate(zip(esperado, j.avisos)) if e not in a]
    assert len(j.avisos) == len(esperado) and not trocadas, (len(j.avisos), len(trocadas), trocadas[:4])
    j.sair()
    print("ok 150 pedidos colados respondidos um a um, na ordem")


def clique():
    c = contas["clique"]
    j = Jogador(c)
    j.abrir()
    # Item pego do baú 1 e solto depois do pedido de troca: o servidor recusa, o cliente adia o fechamento e a troca acontece em seguida.
    v = j.trocar(2, "mover 2 3 0 75", "mover 2 4 0 74")
    assert v["itens"] == {} and v["parados"] == 0, (v, j.avisos)
    assert len(j.trocar(1)["itens"]) == 12, "um item saiu do baú errado"
    # Mover e trocar colados: o movimento vale, porque chegou antes.
    j.mandar("mover 2 3 0 75", "diz /bau 3", "zen tirar 1000", "diz /bau 4", "diz /bau 2")
    v = j.ver(1500)
    assert v["itens"] == {} and v["zenBau"] == 0 and "Baú 2 de 5" in j.avisos[-1], (v, j.avisos)
    # Fechar no mesmo instante da troca.
    j.mandar("diz /bau 1", "fechar")
    v = j.ver(1200)
    j.mandar("fechar", "esperar 500")
    assert not j.ver()["janela"]
    j.abrir(1)
    j.sair()
    casas = onde(c)
    assert casas[(0, 75)] == "14-13+0" and (1, 3) not in casas and len([k for k in casas if k[0] == 1]) == 11, casas
    conferir(c, "cliques durante a troca não movem nada para o baú errado")


def queda():
    c = contas["queda"]
    for rodada, ordens in enumerate((["diz /bau 2"], ["mover 2 3 0 75", "diz /bau 2"], ["mover 2 4 0 74", "diz /bau 2", "mover 0 74 2 8", "mover 0 75 2 9"])):
        j = Jogador(c)
        j.abrir(1)
        j.mandar(*ordens)
        j.cair()
        assert retrato(c) == antes[c], (rodada, onde(c))
    conferir(c, "queda da conexão no meio da troca, 3 vezes")
    # A mesma conta não entra duas vezes, nem pelo outro servidor.
    j = Jogador(c)
    j.abrir(3)
    # Com VIP, para a recusa no Odin ser por já estar no jogo.
    sql(f"""insert into data."AccountAttributeGrant" ("Id", "AttributeId", "AccountId", "Value", "ValidUntil") select gen_random_uuid(), '195474d6-59a2-4033-9c30-8628ecc0097e', "Id", 1, now() + interval '1 day'
      from data."Account" where "LoginName" = '{c}'""")
    segundo = Jogador(c, "45902")
    assert segundo.entrou is False, "a mesma conta entrou duas vezes"
    segundo.p.stdin.close()
    sql(f"""delete from data."AccountAttributeGrant" where "AccountId" = (select "Id" from data."Account" where "LoginName" = '{c}')""")
    j.mandar("mover 0 75 2 0") if (0, 75) in onde(c) else None
    j.ver()
    j.sair()
    conferir(c, "a conta não entra duas vezes, então dois personagens nunca dividem o baú")


def pin():
    c = contas["pin"]
    j = Jogador(c)
    j.abrir()
    j.mandar("mover 2 3 0 75", "zen tirar 1000")
    assert len(j.ver()["itens"]) == 12, "tirou item com o baú trancado"
    j.trocar(2)
    j.mandar("zen guardar 5000")
    assert j.ver()["zenBau"] == 5000
    j.mandar("zen tirar 5000")
    assert j.ver()["zenBau"] == 5000, "tirou Zen do baú 2 trancado"
    j.mandar("pin 1111", "zen tirar 5000")
    assert j.ver()["zenBau"] == 5000, "senha errada abriu"
    j.mandar("pin 1234", "zen tirar 5000")
    assert j.ver()["zenBau"] == 0, "a senha certa não abriu o baú 2"
    j.trocar(1)
    j.mandar("mover 2 3 0 75")
    assert len(j.ver()["itens"]) == 11
    j.sair()
    conferir(c, "uma senha só protege todos os baús")


def especiais():
    c = contas["raro"]
    j = Jogador(c)
    v = j.abrir()
    raros = {n: v["itens"][str(120 + n)] for n in range(4)}
    # Bits do pacote: 0x10 conjunto antigo, 0x80 soquete, 0x20 harmonia, 0x40 guardião.
    assert [bool(int(raros[n][8:10], 16) & bit) for n, bit in enumerate((0x10, 0x80, 0x20, 0x40))] == [True] * 4, raros
    j.mandar(*[f"mover 2 {120 + n} 0 {36 + n}" for n in raros])
    assert not {str(120 + n) for n in raros} & set(j.ver()["itens"])
    sql(f"""insert into baus.expandidos select "Id", 3 from data."Account" where "LoginName" = '{c}'""")
    assert j.trocar(3)["expandido"]
    j.mandar("mover 0 36 2 0", "mover 0 37 2 1", "mover 0 38 2 200", "mover 0 39 2 215")  # nas duas metades do baú 3
    esperado = {"0": raros[0], "1": raros[1], "200": raros[2], "215": raros[3]}
    assert j.ver()["itens"] == esperado, (j.ver(), esperado)
    j.trocar(1)
    assert j.trocar(3)["itens"] == esperado
    j.sair()
    j = Jogador(c)
    v = j.abrir(3)
    assert v["itens"] == esperado, (v, esperado)
    j.cair()
    conferir(c, "conjunto antigo, soquetes, harmonia, guardião e baú expandido no baú 3, iguais depois de sair")


def contas_da_loja(c):
    """(liberados, Baú Extra sem usar, expandidos, Expansão sem usar, Fenrir Coins). A regra que nunca pode falhar: toda Fenrir Coin gasta virou um baú
    liberado, um baú expandido ou um item guardado, e nada disso apareceu sem ser pago. Nada pode sobrar na W Coin (C), que é só a passagem."""
    guardado = """(select count(*) from data."CashShopStorageItem" s where s."AccountId" = a."Id" and s."PriceSequence" = %d)"""
    r = tuple(int(x) for x in sql(f"""select baus.liberados(a."Id"), {guardado % OPCAO_EXTRA}, (select count(*) from baus.expandidos e where e.conta = a."Id"), {guardado % OPCAO_EXPANSAO}, m.coins, a."WCoinC"
      from data."Account" a join mercado.contas m on m.conta = a."Id" where "LoginName" = '{c}'""").split("|"))
    assert r[5] == 0, ("sobrou na moeda de passagem", r)
    r = r[:5]
    assert W - r[4] == PRECO * (r[0] - 2 + r[1]) + PRECO_EXPANSAO * (r[2] + r[3]), ("cobrou e entregou diferente", r)
    return r


def loja():
    c = contas["loja"]
    j = Jogador(c)
    v = j.abrir()
    assert (v["aberto"], v["liberados"], v["expandido"]) == (1, 2, False), v
    j.mandar("diz /bau 3")
    v = j.ver()
    assert any("baú 3 está trancado" in a and "loja" in a for a in j.avisos) and len(v["itens"]) == 12 and v["aberto"] == 1, (v, j.avisos)
    j.mandar("mover 2 3 0 75")
    j.trocar(2)
    j.mandar("mover 0 75 2 0", "fechar", "diz /bau 3", "guardiao")
    v = j.ver()
    assert v["aberto"] == 2 and set(v["itens"]) == {"0"}, v
    j.mandar("fechar", "loja", "esperar 500")
    # Presente recusado sem cobrar; compra cobrada uma vez; o mesmo item usado cinco vezes juntas libera um só.
    j.avisos.clear()
    j.mandar(f"presente {BAU_EXTRA} {contas['junto']}", f"presente {EXPANSAO} {contas['junto']}", "esperar 900")
    respostas = [a for a in j.avisos if a.startswith("presente: ")]
    assert len(respostas) == 2 and "presente: 0" not in respostas and contas_da_loja(c) == (2, 0, 0, 0, W), j.avisos
    j.mandar(f"comprar {BAU_EXTRA}", "esperar 700")
    assert contas_da_loja(c)[:4] == (2, 1, 0, 0)
    j.mandar(*[f"usar 0 {OPCAO_EXTRA}"] * 5, "esperar 900")
    assert contas_da_loja(c)[:4] == (3, 0, 0, 0) and any("Baú 3 liberado" in a for a in j.avisos), j.avisos
    j.mandar("diz /bau 3", "guardiao")
    v = j.ver()
    assert (v["aberto"], v["liberados"], v["expandido"], v["itens"]) == (3, 3, False, {}), v
    print("ok toda conta começa com 2, baú trancado não abre, e o Baú Extra libera o 3 na hora, uma vez só, mesmo com 5 cliques juntos")
    # Expansão: só para quem tem os 10. Quem comprou antes dessa regra ainda usa as que guardou, uma por baú, de I em diante.
    j.mandar("fechar", "esperar 300", f"comprar {EXPANSAO}", "esperar 700")
    assert contas_da_loja(c)[:4] == (3, 0, 0, 0) and any("já tem os 10 baús. Você tem 3" in a for a in j.avisos), j.avisos
    sql(f"""insert into data."CashShopStorageItem" ("Id", "AccountId", "ProductSequence", "PriceSequence", "IsGift", "AddedAt")
      select gen_random_uuid(), a."Id", p."ProductSequence", p."PriceSequence", false, now() from data."Account" a, generate_series(1, 3),
      (select * from config."CashShopProduct" where "PriceSequence" = {OPCAO_EXPANSAO} limit 1) p where a."LoginName" = '{c}'; update mercado.contas set coins = coins - 3 * {PRECO_EXPANSAO} where conta = (select "Id" from data."Account" where "LoginName" = '{c}')""")
    assert contas_da_loja(c)[:4] == (3, 0, 0, 3), contas_da_loja(c)
    j.mandar(f"usar 0 {OPCAO_EXPANSAO}", "esperar 700")
    assert contas_da_loja(c)[:4] == (3, 0, 1, 2) and any("Baú I expandido" in a for a in j.avisos), j.avisos
    j.mandar("diz /bau 1", "guardiao")
    v = j.ver()
    assert v["expandido"] and v["aberto"] == 1, v
    j.mandar("mover 2 4 2 200")
    assert "200" in j.ver()["itens"], "a parte de baixo do baú 1 não abriu"
    v = j.trocar(2)
    assert not v["expandido"], v
    j.mandar("mover 2 0 2 130")
    assert set(j.ver()["itens"]) == {"0"}, "o baú 2 aceitou item na parte de baixo sem ter a expansão"
    assert "200" in j.trocar(1)["itens"]
    j.mandar("fechar", "esperar 300", *[f"usar 0 {OPCAO_EXPANSAO}"] * 6, "esperar 1200")
    assert contas_da_loja(c)[:4] == (3, 0, 3, 0), j.avisos
    j.mandar("diz /bau 2", "guardiao")
    assert j.ver()["expandido"]
    j.mandar("mover 2 0 2 130")
    assert set(j.ver()["itens"]) == {"130"}
    # A entrega geral do grupo 14 põe o item na mochila: aqui ele tem de virar expansão e mais nada.
    assert sql("""select count(*) from data."Item" i join config."ItemDefinition" d on d."Id" = i."DefinitionId" where d."Group" = 14 and d."Number" in (144, 163)""") == "0", "o item da loja sobrou na mochila"
    print("ok a Expansão vale para um baú por compra, na ordem, e a parte de baixo aparece só nos expandidos")
    # Doze compras coladas: só cabem as que levam a 10, contando as não usadas. As outras não cobram.
    j.mandar("fechar", "esperar 300", *[f"comprar {BAU_EXTRA}"] * 12, "esperar 1500")
    assert contas_da_loja(c)[:4] == (3, 7, 3, 0), contas_da_loja(c)
    j.mandar(*[f"usar 0 {OPCAO_EXTRA}"] * 9, "esperar 1500", f"comprar {BAU_EXTRA}", "esperar 700")
    assert contas_da_loja(c)[:4] == (10, 0, 3, 0) and any("Você já tem os 10 baús" in a for a in j.avisos), j.avisos
    # Com os 10, a Expansão volta à venda. Já há 3 expandidos: cabem 7, por mais que se compre junto.
    j.mandar(*[f"comprar {EXPANSAO}"] * 9, "esperar 1500")
    assert contas_da_loja(c)[:4] == (10, 0, 3, 7), contas_da_loja(c)
    j.mandar(f"usar 0 {OPCAO_EXPANSAO}", "esperar 700")
    assert contas_da_loja(c)[:4] == (10, 0, 4, 6) and any("Baú IV expandido" in a for a in j.avisos), j.avisos
    for n in (10, 7):
        j.mandar(f"diz /bau {n}", "guardiao")
        v = j.ver()
        assert (v["aberto"], v["liberados"], v["expandido"]) == (n, 10, False), v
        j.mandar("fechar", "esperar 300")
    j.sair()
    conferir(c, "12 compras juntas param em 10 baús sem cobrar a mais, e os itens seguem iguais")


def corrida():
    """O banco recusa a gravação bem na hora do uso: nada pode valer pela metade. Depois, quedas em pontos sorteados de compra e uso."""
    c, dado = contas["junto"], random.Random(int(os.environ.get("SEMENTE", "7")))
    j = Jogador(c)
    j.mandar("loja", "esperar 500", f"comprar {BAU_EXTRA}", "esperar 700")
    assert contas_da_loja(c)[:2] == (2, 1)
    sql(f"""create function baus_teste.falhar{sufixo}() returns trigger language plpgsql as 'begin raise exception ''falha de propósito''; end';
create trigger falhar{sufixo} before delete on data."CashShopStorageItem" for each row when (old."AccountId" = '{sql(f"""select "Id" from data."Account" where "LoginName" = '{c}'""")}')
  execute function baus_teste.falhar{sufixo}()""")
    j.mandar(f"usar 0 {OPCAO_EXTRA}", "esperar 900", f"usar 0 {OPCAO_EXTRA}", "esperar 300")
    assert contas_da_loja(c)[:2] == (2, 1)
    assert any("assim que o jogo salvar" in a for a in j.avisos) and not any("liberado!" in a for a in j.avisos), j.avisos
    sql(f'drop trigger falhar{sufixo} on data."CashShopStorageItem"')
    j.sair()
    assert contas_da_loja(c)[:2] == (3, 0)
    print("ok com o banco falhando no uso, nada vale pela metade; quando ele volta, libera uma vez")
    for _ in range(4):
        j = Jogador(c)
        ordens = [dado.choice([f"comprar {BAU_EXTRA}", f"comprar {EXPANSAO}", f"usar 0 {OPCAO_EXTRA}", f"usar 1 {OPCAO_EXTRA}", f"usar 0 {OPCAO_EXPANSAO}", f"usar 1 {OPCAO_EXPANSAO}", f"diz /bau {dado.randint(1, 10)}", "guardiao", "fechar", "loja", "esperar 30"]) for _ in range(25)]
        j.mandar("loja", "esperar 400", *ordens)
        j.cair()
        contas_da_loja(c)
    # Várias liberações ao mesmo tempo direto no banco: cada uma conta uma vez e nenhuma passa de 10.
    conta = sql(f"""select "Id" from data."Account" where "LoginName" = '{c}'""")
    sql(f"update baus.contas set liberados = 3 where conta = '{conta}'")
    def liberar(_):
        try:
            return int(sql(f"select baus.liberar('{conta}')"))
        except AssertionError as e:
            assert "já tem os 10 baús" in str(e), e
            return None
    with ThreadPoolExecutor(12) as p:
        r = list(p.map(liberar, range(12)))
    assert sorted(x for x in r if x) == list(range(4, 11)) and r.count(None) == 5, r
    sql(f"delete from baus.expandidos where conta = '{conta}'; update baus.contas set liberados = 5 where conta = '{conta}'")
    with ThreadPoolExecutor(12) as p:
        r = list(p.map(lambda _: subprocess.run(["docker", "exec", BANCO, "psql", "-qXAt", "-U", "postgres", "-d", "openmu", "-c", f"select baus.expandir('{conta}')"],
                                                capture_output=True, text=True, encoding="utf-8").stdout.strip(), range(12)))
    assert sorted(x for x in r if x) == ["1", "2", "3", "4", "5"], r
    conferir(c, "quedas no meio de compras e usos; 12 liberações simultâneas param em 10 e 12 expansões param nos liberados")


def caos():
    """Pedidos sorteados e colados, sem esperar, com quedas. Vale qualquer resultado, menos item perdido, repetido ou alterado."""
    c, dado = contas["caos"], random.Random(int(os.environ.get("SEMENTE", "7")))
    total = 0
    for _ in range(6):
        j = Jogador(c)
        j.abrir(dado.randint(1, 5))
        for _ in range(25):
            ordens = ["guardiao", "esperar 60"]
            for _ in range(dado.randint(3, 9)):
                casa, inv = dado.randint(0, 15), dado.randint(68, 75)  # o /organizar enche as primeiras casas: o sorteio também tira delas e guarda mais embaixo
                ordens.append(dado.choice([f"mover 2 {casa} 0 {inv}"] * 4 + [f"mover 0 {inv} 2 {casa}", f"mover 0 {dado.randint(12, 23)} 2 {dado.randint(16, 100)}"] * 2 + [f"diz /bau {dado.randint(1, 5)}"] * 5 + ["diz /organizar", "diz /organizar bau"] +
                                          ["esperar 60"] * 3 + [f"mover 2 {casa} 2 {dado.randint(0, 24)}", f"zen guardar {dado.randint(1, 9999)}", f"zen tirar {dado.randint(1, 9999)}", "fechar"]))
            total += len(ordens)
            j.mandar(*ordens, f"esperar {dado.choice((0, 20, 150))}")
        j.cair() if dado.random() < .7 else j.sair()
        assert retrato(c) == antes[c], onde(c)
    baus = {k[0] for k in onde(c)}
    assert len(baus) >= 4, f"o sorteio não espalhou os itens: {baus}"
    conferir(c, f"{total} pedidos sorteados em {len(baus)} lugares, com quedas")


def arruma():
    """/organizar no baú e na mochila: só os lugares mudam, e um pedido feito com os lugares antigos não pega o item errado."""
    c = contas["arruma"]
    # Baú 1 expandido e mochila com duas extensões (casas 76 a 139).
    sql(f"""insert into baus.expandidos (conta, numero) select "Id", 1 from data."Account" where "LoginName" = '{c}';
        update data."Character" set "InventoryExtensions" = 2 where "AccountId" = (select "Id" from data."Account" where "LoginName" = '{c}')""")
    j = Jogador(c)

    def pedir(texto, resposta, *junto):
        j.avisos.clear()
        j.mandar(f"diz {texto}", *junto)
        v = j.ver(1200)
        assert any(resposta in a for a in j.avisos), (texto, resposta, j.avisos)
        return v

    pedir("/organizar bau", "Abra o baú")
    j.abrir()
    # Bagunça: a espada para o meio, joias para o fundo e uma para cada canto da mochila.
    j.mandar("mover 2 0 2 60", "mover 2 5 2 239", "mover 2 13 2 130", "mover 2 3 0 75", "mover 2 4 0 110")
    v = j.ver()
    assert v["parados"] == 0 and len(v["itens"]) == 10, v
    v = pedir("/organizar bau", "Baú organizado")
    assert v["janela"] and v["zenBau"] == 5000000 and v["aberto"] == 1, v
    # Espada (1 x 3) e armadura (2 x 3) no canto, e os oito pequenos nas casas seguintes.
    assert sorted(map(int, v["itens"])) == [0, 1, 3, 4, 5, 6, 7, 11, 12, 13], v["itens"]
    pedir("/organizar bau", "Espere um pouco")
    j.mandar("esperar 2500")
    pedir("/organizar bau", "já está organizado")
    j.mandar("esperar 2500")
    v = pedir("/organizar", "Inventário organizado")
    assert v["janela"] and len(v["itens"]) == 10, "a mochila, com o baú aberto, mexeu no baú"
    j.mandar("mover 2 0 2 60", "mover 2 60 2 0")
    v = j.ver()
    assert v["parados"] == 0 and "0" in v["itens"], "o baú não ficou aberto no servidor"
    j.mandar("fechar", "esperar 300")
    j.sair()
    casas = onde(c)
    na_mochila = sorted(k[1] for k in casas if k[0] == 0 and k[1] >= 12)
    assert max(na_mochila) < 75 and na_mochila[0] == 12 and sum(v == "14-13+0" for k, v in casas.items() if k[0] == 0) == 2, casas
    conferir(c, "organizar o baú e a mochila só muda os lugares")
    # Pedido atrasado: o cliente ainda não viu a lista nova e larga e move pela casa antiga. Nada pode sair do lugar.
    j = Jogador(c)
    j.mandar("mover 0 12 0 70", "esperar 300", "segurar")
    pedir("/organizar", "Inventário organizado", "largar 12", "mover 0 12 0 60", "largar 70")
    j.mandar("esperar 2500")
    pedir("/organizar", "Espere um pouco")
    j.mandar("responder", "esperar 200", "mover 0 12 0 60", "esperar 300")
    j.sair()
    casas = onde(c)
    assert (0, 60) in casas and (0, 12) not in casas, ("depois da resposta, mover devia voltar a valer", casas)
    conferir(c, "pedido com o lugar antigo é recusado até o cliente ver a lista nova")
    # Organizar e trocar de baú no mesmo instante, nas duas ordens: vale a troca, e o baú 1 fica inteiro.
    j = Jogador(c)
    j.abrir(1)
    j.mandar("mover 2 0 2 60", "esperar 300")
    v = j.trocar(2, "diz /organizar bau")
    assert v["itens"] == {} and any("Espere o baú" in a for a in j.avisos), (v, j.avisos)
    j.trocar(1)
    j.avisos.clear()
    j.mandar("esperar 3000", "diz /organizar bau", "diz /bau 2", "diz /organizar")
    v = j.ver(1500)
    assert v["janela"] and v["aberto"] == 2 and v["itens"] == {} and v["parados"] == 0, (v, j.avisos)
    assert len(j.trocar(1)["itens"]) == 10
    # Cliques repetidos: só o primeiro vale.
    j.mandar("esperar 3000")
    j.avisos.clear()
    j.mandar(*["diz /organizar bau"] * 6)
    v = j.ver(1500)
    assert v["janela"] and len(v["itens"]) == 10 and sum("Espere" in a for a in j.avisos) == 5, (v, j.avisos)
    j.sair()
    conferir(c, "organizar e trocar de baú juntos, e 6 cliques seguidos, não perdem nada")
    # Queda logo depois de organizar.
    j = Jogador(c)
    j.abrir(1)
    j.mandar("mover 2 0 2 60", "esperar 300", "diz /organizar bau", "esperar 30")
    j.cair()
    conferir(c, "queda no meio de organizar")


def recusas():
    """/organizar durante troca, loja pessoal e máquina do caos: recusa com aviso, nada muda, e volta a valer depois."""
    c, outro = contas["recusa"], contas["par"]
    j, k = Jogador(c), Jogador(outro)

    def pedir(resposta):
        j.avisos.clear()
        j.mandar("esperar 3100", "diz /organizar", "esperar 500")
        assert any(resposta in a for a in j.avisos), (resposta, j.avisos)

    j.abrir()
    j.mandar("mover 2 3 0 75", "mover 2 4 0 60", "esperar 300", "fechar", "esperar 500")
    j.mandar(f"pedirtroca {outro}", "esperar 500")
    k.mandar("esperar 100")
    assert "troca: pedido" in k.avisos, ("o pedido de troca não chegou", j.avisos, k.avisos)
    pedir("durante uma troca")
    k.mandar("aceitartroca", "esperar 700")
    j.mandar("esperar 100")
    assert "troca: resposta 1" in j.avisos, ("a troca não abriu", j.avisos)
    j.mandar("mover 0 75 1 0", "esperar 300")
    pedir("durante uma troca")
    j.mandar("cancelartroca", "esperar 700", "abrirloja", "esperar 500")
    pedir("Feche a sua loja pessoal")
    j.mandar("fecharloja", "esperar 500")
    j.sair()
    k.sair()
    casas = onde(c)
    assert casas[(0, 75)] == casas[(0, 60)] == "14-13+0", ("a recusa mudou algum lugar", casas)
    conferir(c, "organizar é recusado na troca e com a loja pessoal aberta")
    conferir(outro, "e quem estava do outro lado da troca também fica igual")
    sql(f"""update data."Character" set "PositionX" = 179, "PositionY" = 102, "CurrentMapId" = (select "Id" from config."GameMapDefinition" where "Number" = 3 and "Discriminator" = 0)
      where "AccountId" = (select "Id" from data."Account" where "LoginName" = '{c}')""")
    j = Jogador(c)
    j.mandar("esperar 1500", "npc 238", "esperar 900", "mover 0 75 3 0", "esperar 300")
    pedir("Feche a janela aberta")
    j.mandar("mover 3 0 0 75", "esperar 300", "fecharmaquina", "esperar 1500")
    pedir("Inventário organizado")
    j.sair()
    casas = onde(c)
    assert (0, 75) not in casas and (0, 60) not in casas and sum(v == "14-13+0" for x, v in casas.items() if x[0] == 0) == 2, casas
    conferir(c, "organizar é recusado na máquina do caos e volta a valer depois dela")


# O jogo lê o catálogo e os plugins quando sobe: sem reiniciar depois do "banco preparado", os testes da loja falhariam por outro motivo.
assert sql(f"""select string_agg(p."PriceSequence" || ':' || p."Price", ' ' order by p."Price") from config."CashShopProduct" p join config."CashShopPackage" c on c."Id" = p."CashShopPackageId"
  where c."PackageSequence" in ({BAU_EXTRA.split()[0]}, {EXPANSAO.split()[0]})""") == f"{OPCAO_EXPANSAO}:{PRECO_EXPANSAO} {OPCAO_EXTRA}:{PRECO}", "o banco está com outro catálogo"
assert sql("""select "IsActive" from config."PlugInConfiguration" where "TypeId" = '1f7f1a32-63de-429d-96a5-2eeb1b0f2b5b'""") == "f", "a expansão de fábrica, da conta inteira, está ligada"
testes = [colados, troca, clique, queda, pin, especiais, caos, loja, corrida, arruma, recusas]
if os.environ.get("SO"):  # só estas partes, por nome
    testes = [t for t in testes if t.__name__ in os.environ["SO"].split()]
# O jogo aceita 3 contas por IP. Em cópia com esse limite desligado, JUNTOS=5 roda tudo ao mesmo tempo.
with ThreadPoolExecutor(int(os.environ.get("JUNTOS", "2"))) as p:
    falhas = [e for e in (f.exception() for f in [p.submit(t) for t in testes]) if e]
for e in falhas:
    traceback.print_exception(e, limit=-2)
if falhas:
    sys.exit(f"{len(falhas)} FALHAS")

if demoras:
    print(f"ok {len(demoras)} trocas medidas: a mais lenta levou {max(demoras):.1f} s, a do meio {sorted(demoras)[len(demoras) // 2]:.2f} s")

if JOGO:
    c = contas["morte"]
    j = Jogador(c)
    j.abrir()
    j.mandar("mover 2 3 0 75")
    j.trocar(2)
    j.mandar("mover 0 75 2 0", "zen guardar 700")
    j.ver()
    subprocess.run(["docker", "kill", JOGO], check=True, capture_output=True)
    j.p.kill()
    conferir(c, "servidor morto no meio: tudo volta junto ao último salvamento")
    print("o jogo ficou parado; ligue de novo com docker start", JOGO)
print("TUDO OK")
