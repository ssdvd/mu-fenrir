"""Testa as Fenrir Coins na tela "Moedas" do painel do OpenMU, pelo navegador.

Uso: testar_painel_moedas.py <container do banco> <endereço do painel> [pasta das fotos]. Cria uma conta de teste e a apaga no fim: só
rodar em cópia de teste. Precisa do Playwright com o Chromium.
"""
import os
import secrets
import subprocess
import sys

from playwright.sync_api import expect, sync_playwright

BANCO, PAINEL, FOTOS = sys.argv[1], sys.argv[2].rstrip("/"), (sys.argv[3:] or [None])[0]
CONTA = "pnl" + secrets.token_hex(3)
APAGAR = f"""delete from data."ItemStorage" where "Id" in (select deposito from mercado.contas m join data."Account" a on a."Id" = m.conta where a."LoginName" = '{CONTA}');
  delete from mercado.extrato e using data."Account" a where a."Id" = e.conta and a."LoginName" = '{CONTA}';
  delete from mercado.contas m using data."Account" a where a."Id" = m.conta and a."LoginName" = '{CONTA}';
  delete from data."CashShopCoinGrant" g using data."Account" a where a."Id" = g."AccountId" and a."LoginName" = '{CONTA}';
  delete from vip.entregas e using data."Account" a where a."Id" = e.conta and a."LoginName" = '{CONTA}';
  delete from data."AccountAttributeGrant" g using data."Account" a where a."Id" = g."AccountId" and a."LoginName" = '{CONTA}';
  delete from data."Account" where "LoginName" = '{CONTA}'"""


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def foto(pagina, nome):
    if FOTOS:
        os.makedirs(FOTOS, exist_ok=True)
        pagina.screenshot(path=f"{FOTOS}/{nome}.png", full_page=True)


def conceder(pagina, moeda, valor, motivo):
    pagina.locator("#coinType").select_option(label=moeda)
    pagina.locator("#amount").fill(str(valor))
    pagina.locator("#reason").fill(motivo)
    pagina.get_by_role("button", name="Conceder moedas").click()


sql(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{CONTA}', 'x', '', '', now(), 0, 0, '', false)""")
with sync_playwright() as p:
    navegador = p.chromium.launch()
    pagina = navegador.new_context(locale="pt-BR", viewport={"width": 1280, "height": 800}, device_scale_factor=2).new_page()
    try:
        pagina.goto(f"{PAINEL}/login?returnUrl=accounts/{CONTA}/cash-shop")
        pagina.wait_for_load_state("networkidle")
        pagina.locator("#login-name").fill("admin")
        pagina.locator("#login-password").fill(os.environ["OPENMU_ADMIN_PASSWORD"])
        pagina.locator("form button[type=submit]").click()
        expect(pagina.locator("h1")).to_contain_text(CONTA, timeout=30_000)
        # O painel manda a página pronta e só depois liga os botões, apagando o que já foi digitado.
        pagina.wait_for_load_state("networkidle")
        pagina.wait_for_timeout(4000)
        moedas = [m.strip() for m in pagina.locator("#coinType option").all_text_contents()]
        assert moedas == ["Fenrir Coins", "Pontos Goblin", "VIP (dias)"], moedas
        print("ok as moedas da tela:", moedas)

        conceder(pagina, "Fenrir Coins", 250, "vencedor do evento")
        expect(pagina.locator("#saldo-fenrir")).to_have_text("250")
        linha = pagina.locator("#concessoes tbody tr").first
        expect(linha).to_contain_text("vencedor do evento")
        expect(linha).to_contain_text("admin")
        assert sql(f"""select e.coins || ' ' || e.autor || ' ' || e.personagem || ' ' || m.coins from mercado.extrato e join mercado.contas m on m.conta = e.conta
          join data."Account" a on a."Id" = e.conta where a."LoginName" = '{CONTA}'""") == f"250 admin {CONTA} 250"
        print("ok concede, mostra e registra quem concedeu")

        conceder(pagina, "Fenrir Coins", -251, "engano")
        expect(pagina.get_by_text("só tem 250 Fenrir Coins")).to_be_visible()
        foto(pagina, "recusa")
        conceder(pagina, "Fenrir Coins", 5, "")
        expect(pagina.get_by_text("Diga o motivo")).to_be_visible()
        expect(pagina.locator("#saldo-fenrir")).to_have_text("250")
        conceder(pagina, "Fenrir Coins", -50, "correção de engano")
        expect(pagina.locator("#saldo-fenrir")).to_have_text("200")
        print("ok recusa com o texto certo e corrige com valor negativo")

        conceder(pagina, moedas[1], 40, "brinde")
        expect(pagina.locator("#concessoes tbody tr")).to_have_count(3)
        assert sql(f"""select g."CoinType" || ' ' || g."Amount" || ' ' || (g."AppliedAt" is null) from data."CashShopCoinGrant" g
          join data."Account" a on a."Id" = g."AccountId" where a."LoginName" = '{CONTA}'""") == "2 40 true"
        print("ok os Pontos Goblin seguem o caminho do OpenMU")
        expect(pagina.locator("#vip-ate")).to_have_text("Não é VIP")
        conceder(pagina, "VIP (dias)", 30, "vencedor do evento")
        expect(pagina.locator("#vip-ate")).to_contain_text("Até ")
        expect(pagina.locator("#concessoes tbody tr").first).to_contain_text("VIP (dias)")
        conceder(pagina, "VIP (dias)", 5, "")
        expect(pagina.get_by_text("Diga o motivo").last).to_be_visible()
        assert sql(f"""select string_agg(round(extract(epoch from g."ValidUntil" - now()) / 86400)::text, ' ') || ' ' || (select autor || ' ' || dias from vip.entregas where conta = min(a."Id"::text)::uuid)
          from data."AccountAttributeGrant" g join data."Account" a on a."Id" = g."AccountId" where a."LoginName" = '{CONTA}'""") == "30 30 admin 30"
        foto(pagina, "vip")
        conceder(pagina, "VIP (dias)", -31, "engano")
        expect(pagina.locator("#vip-ate")).to_have_text("Não é VIP")
        print("ok dá e tira VIP pelo painel, com motivo e registro")
        pagina.wait_for_timeout(6000)  # os avisos somem
        foto(pagina, "moedas")

        # O resto do painel continua sendo criado como antes, e o botão da lista de contas leva à tela.
        pagina.goto(f"{PAINEL}/accounts")
        expect(pagina.locator('a[href*="/cash-shop"]').first).to_be_visible(timeout=30_000)
        foto(pagina, "contas")
        print("ok a lista de contas leva à tela de moedas")
    except BaseException:
        foto(pagina, "falha")
        print("endereço:", pagina.url, "\n", pagina.locator("body").inner_text()[:1500])
        raise
    finally:
        navegador.close()
        sql(APAGAR)
print("TUDO OK")
