"""Testa a troca da moeda para 1 Fenrir Coin por R$ 1: refaz o banco como era antes, roda o loja.sql de novo e confere cada valor.

Uso: testar_moeda.py <container do banco>. Muda os saldos de todas as contas: só rodar em cópia de teste.
"""
import secrets
import subprocess
import sys
from pathlib import Path

BANCO, SUFIXO = sys.argv[1], secrets.token_hex(3)
LOJA = (Path(__file__).parent.parent / "publico/backup/loja.sql").read_text(encoding="utf-8")


def sql(texto, *opcoes, falha=False):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", *opcoes, "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=120)
    if falha:
        assert r.returncode != 0, "devia falhar"
        return r.stderr
    assert r.returncode == 0, r.stderr[-1500:]
    return r.stdout.strip()


SALDOS = {"a": 1, "b": 9, "c": 10, "d": 2814, "e": 0}  # 2.814 é o que R$ 201 rendiam
for c, coins in SALDOS.items():
    sql(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
      values (gen_random_uuid(), 'mo{c}{SUFIXO}', '', '', '', now(), 0, 0, '', false);
      select mercado.abrir('mo{c}{SUFIXO}');
      select mercado.lancar("Id", 'premio', 0, 0, {coins}, null, 'teste', null, null) from data."Account" where "LoginName" = 'mo{c}{SUFIXO}'""")
conta = f"""(select "Id" from data."Account" where "LoginName" = 'mod{SUFIXO}')"""
ids = sql(f"""with a as (insert into mercado.anuncios (vendedor, vendedor_nome, item, dados, bencao, alma, coins, estado) values
    ({conta}, 'x', gen_random_uuid(), '{{}}', 0, 0, 45, 'aberto'), ({conta}, 'x', gen_random_uuid(), '{{}}', 3, 0, 0, 'aberto'), ({conta}, 'x', gen_random_uuid(), '{{}}', 0, 0, 45, 'vendido') returning id),
  d as (insert into loja.doacoes (conta, personagem, centavos, coins, dias, situacao) values ({conta}, 'x', 20100, 2814, 0, 'confirmada'), ({conta}, 'x', 5000, 0, 30, 'confirmada'),
    ({conta}, 'x', 2000, 200, 0, 'aberta') returning id)
  select string_agg(id::text, ',' order by id) from a union all select string_agg(id::text, ',' order by id) from d""").splitlines()

rodar = lambda: sql(LOJA, "--single-transaction")  # noqa: E731
sql("delete from preparo.aplicado where lote = 'moeda-de-um-real'; drop table if exists loja.moeda_antiga")
estado = f"""select (select string_agg(m.coins::text, ' ' order by a."LoginName") from mercado.contas m join data."Account" a on a."Id" = m.conta where a."LoginName" like 'mo_{SUFIXO}')
  || ' | ' || (select string_agg(coins::text, ' ' order by id) from mercado.anuncios where id in ({ids[0]})) || ' | ' || (select string_agg(coins::text, ' ' order by id) from loja.doacoes where id in ({ids[1]}))"""
assert sql(estado) == "1 9 10 2814 0 | 45 0 45 | 2814 0 200", sql(estado)
rodar()
assert sql(estado) == "1 1 1 282 0 | 5 0 45 | 282 0 20", sql(estado)
print("ok saldos, anúncios abertos e doações divididos por 10, para cima; anúncio vendido, preço em joia e VIP não mudam")
rodar()
assert sql(estado) == "1 1 1 282 0 | 5 0 45 | 282 0 20", "a conversão rodou duas vezes"
assert sql(f"""select count(*) from mercado.contas m where coins <> (select coalesce(sum(e.coins), 0) from mercado.extrato e where e.conta = m.conta) and m.conta in
  (select "Id" from data."Account" where "LoginName" like 'mo_{SUFIXO}')""") == "0", "o extrato não soma o saldo"
assert sql(f"select coins from loja.moeda_antiga where onde = 'conta' and id = {conta}::text") == "2814"
print("ok acontece uma vez só, o extrato soma o saldo e o valor de antes fica guardado")

faixas = {1: 1, 49: 49, 50: 55, 99: 108, 100: 115, 199: 228, 200: 240, 10000: 12000}
# Sem personagem, a conta não pode doar: aqui interessa só a conta do bônus, na mesma regra da função.
for reais, ganho in faixas.items():
    assert sql(f"select {reais} + {reais} * bonus / 100 from loja.bonus where ate_reais >= {reais} order by ate_reais limit 1") == str(ganho), reais
catalogo = sql("""select concat_ws('.', "ScriptSaleZone", "ScriptYear", "ScriptYearId") from config."CashShopConfiguration" """)
assert "sendo atualizada" in sql(f"select loja.cobrar_fenrir_coins('mod{SUFIXO}', 1, 'x')", falha=True)
assert "sendo atualizada" in sql(f"select loja.cobrar_fenrir_coins('mod{SUFIXO}', 1, 'x', '512.2026.1')", falha=True)
assert sql(f"select loja.cobrar_fenrir_coins('mod{SUFIXO}', 2, 'x', '{catalogo}')") == "280"
print("ok bônus de 10%, 15% e 20%, e o jogo com preços de antes não cobra")
sql(f"delete from mercado.anuncios where id in ({ids[0]}); delete from loja.doacoes where id in ({ids[1]})")
