"""Testa a página Notícias do painel do OpenMU e o que ela põe no site, pelo navegador.

Uso: testar_noticias.py <container do banco> <endereço do painel> <endereço do site> [pasta das fotos]. Apaga as notícias que cria, e só
elas: só rodar em cópia de teste. Precisa do Playwright com o Chromium.
"""
import json
import os
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request

from playwright.sync_api import expect, sync_playwright

BANCO, PAINEL, SITE, FOTOS = sys.argv[1], sys.argv[2].rstrip("/"), sys.argv[3].rstrip("/"), (sys.argv[4:] or [None])[0]
MARCA = secrets.token_hex(3)
TITULO = f"Torneio {MARCA} <b>de x1</b>"


def sql(texto, usuario="postgres"):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", usuario, "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    return r.stdout.strip() if r.returncode == 0 else "ERRO " + r.stderr


def buscar(endereco, dados=None):
    """Sem login e sem seguir para outra página."""
    class Parado(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a):
            return None
    pedido = urllib.request.Request(endereco, None if dados is None else json.dumps(dados).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.build_opener(Parado).open(pedido, timeout=20) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, ""


def no_site(condicao):
    """O site guarda a lista por 15 segundos."""
    for _ in range(25):
        nossas = [n for n in json.loads(buscar(SITE + "/api/noticias")[1]) if MARCA in n["titulo"]]
        if condicao(nossas):
            return nossas
        time.sleep(1)
    raise AssertionError(f"o site ficou com {nossas}")


def foto(pagina, nome):
    if FOTOS:
        os.makedirs(FOTOS, exist_ok=True)
        pagina.screenshot(path=f"{FOTOS}/{nome}.png", full_page=True)


for caminho, dados in (("", None), ("/lista", None), ("/salvar", {"titulo": "x"}), ("/apagar", 1), ("/arquivo/pagina.js", None)):
    assert buscar(PAINEL + "/noticias" + caminho, dados)[0] in (302, 401), caminho
print("ok sem login a tela não abre, não lê e não grava")
assert "permission denied" in sql("set role site; select * from noticias.noticias") and "permission denied" in sql("set role site; select noticias.apagar(1)")
print("ok o usuário de banco do site não chega aos rascunhos nem grava")

with sync_playwright() as p:
    navegador = p.chromium.launch(**({"channel": os.environ["CANAL_NAVEGADOR"]} if os.environ.get("CANAL_NAVEGADOR") else {}))
    contexto = navegador.new_context(locale="pt-BR", timezone_id="America/Sao_Paulo", viewport={"width": 1500, "height": 1000})
    pagina = contexto.new_page()
    erros = []
    try:
        pagina.goto(f"{PAINEL}/login")
        pagina.wait_for_load_state("networkidle")
        pagina.wait_for_timeout(3000)  # o painel manda a página pronta e só depois liga os botões, apagando o que já foi digitado
        pagina.locator("#login-name").fill("admin")
        pagina.locator("#login-password").fill(os.environ["OPENMU_ADMIN_PASSWORD"])
        pagina.locator("form button[type=submit]").click()
        menu = pagina.locator("#menu-noticias")
        expect(menu).to_be_visible(timeout=30_000)
        expect(pagina.locator('a.nav-link[href="accounts"]').first).to_be_attached()  # o menu original continua inteiro
        menu.scroll_into_view_if_needed()
        foto(pagina, "menu")
        with contexto.expect_page() as nova:
            menu.click()
        tela = nova.value
        tela.on("pageerror", lambda e: erros.append(str(e)))
        tela.on("console", lambda m: erros.append(m.text) if m.type == "error" and "409" not in m.text else None)
        expect(tela.locator("#lista-recado")).not_to_have_text("Buscando as notícias...")
        print("ok o menu do painel leva à tela")

        tela.locator("#publicar").click()
        expect(tela.locator("#aviso")).to_contain_text("título")
        tela.locator("#titulo").fill(TITULO)
        tela.locator("#resumo").fill("Chave única, melhor de três.")
        tela.locator("#inicio").fill("2030-01-10T19:00")
        tela.locator("#fim").fill("2030-01-10T18:00")
        tela.locator("#texto").fill("Venha **logo**.\n\n## Regras\n- Todas as classes\n- <img src=x onerror=alert(1)>\n\nVeja https://exemplo.com/a.")
        tela.locator('input[name="arte"][value="mago"]').check(force=True)
        tela.locator("#publicar").click()
        expect(tela.locator("#aviso")).to_contain_text("terminar depois")
        expect(tela.locator("#titulo")).to_have_value(TITULO)
        tela.locator("#fim").fill("2030-01-10T23:00")
        expect(tela.locator("#p-titulo")).to_have_text(TITULO)
        expect(tela.locator("#p-texto li")).to_have_count(2)
        expect(tela.locator("#p-texto img")).to_have_count(0)
        expect(tela.locator("#p-texto a")).to_have_attribute("href", "https://exemplo.com/a")
        print("ok recusa com o texto certo, sem perder o que foi escrito, e a prévia não aceita HTML")

        tela.locator("#rascunho").click()
        expect(tela.locator("#aviso")).to_contain_text("Rascunho salvo")
        assert sql(f"select count(*) || ' ' || count(publicada) || ' ' || min(autor) from noticias.noticias where titulo like '%{MARCA}%'") == "1 0 admin"
        no_site(lambda n: not n)
        tela.locator('input[name="fixada"]').check()
        tela.locator("#publicar").click()
        expect(tela.locator("#aviso")).to_contain_text("Publicada")
        foto(tela, "tela")
        [n] = no_site(bool)
        assert (n["titulo"], n["tipo"], n["arte"], n["fixada"]) == (TITULO, "evento", "mago", True) and n["inicio"].startswith("2030-01-10T22:00"), n
        print("ok o rascunho não aparece no site, e publicar põe no ar com a hora certa")

        site = contexto.new_page()
        site.on("pageerror", lambda e: erros.append(str(e)))
        site.goto(SITE + "/#noticias")
        cartaz = site.locator("#lista-noticias a").first
        expect(cartaz).to_contain_text(TITULO)
        expect(cartaz).to_contain_text("Começa em 10 de janeiro de 2030, às 19h")
        assert site.evaluate("scrollY") == 0
        foto(site, "site-lista")
        for aba, minimo in (("Atualizações", 1), ("Avisos", 0), ("Eventos", 1)):
            site.get_by_role("button", name=aba).click()
            site.wait_for_timeout(500)
            tipos = site.locator("#lista-noticias .assunto").evaluate_all("l => [...new Set(l.map((x) => x.dataset.tipo))]")
            assert len(tipos) <= 1 and site.locator("#lista-noticias a").count() >= minimo, (aba, tipos)
        site.locator("#lista-noticias a", has_text=MARCA).click()
        expect(site.locator("#materia h1")).to_have_text(TITULO)
        expect(site.locator("#noticia-texto li")).to_have_count(2)
        expect(site.locator("#noticia-texto img")).to_have_count(0)
        foto(site, "site-noticia")
        site.goto(SITE + "/#novidades")
        expect(site.get_by_role("button", name="Atualizações")).to_have_attribute("aria-pressed", "true")
        site.locator("#lista-noticias a").first.click()
        expect(site.locator("#materia h1")).to_contain_text("Versão ")
        site.goto(SITE + "/#inicio")
        expect(site.locator("#ultimas-lista a").first).to_contain_text(TITULO)
        site.goto(SITE + "/#noticia=999999999")
        expect(site.locator("#materia h1")).to_have_text("Não achamos esta notícia")
        print("ok o site mostra na lista, nas abas, aberta e na página inicial, e o endereço antigo continua valendo")

        antes = n["publicada"]
        tela.locator("#resumo").fill("Mudou o resumo.")
        tela.locator("#publicar").click()
        expect(tela.locator("#aviso")).to_contain_text("Mudanças salvas")
        [n] = no_site(lambda l: l and l[0]["resumo"] == "Mudou o resumo.")
        assert n["publicada"] == antes
        sql(f"update noticias.noticias set inicio = now() - interval '2 hours', fim = now() - interval '1 hour' where titulo like '%{MARCA}%'")
        no_site(lambda l: l and not l[0]["fixada"])
        print("ok editar não muda a data, e evento que terminou sai do topo sozinho")

        tela.locator("#rascunho").click()
        expect(tela.locator("#aviso")).to_contain_text("Fora do ar")
        no_site(lambda l: not l)
        tela.locator("#apagar").click()
        tela.locator("#apagar-nao").click()
        expect(tela.locator("#lista button", has_text=MARCA)).to_have_count(1)
        tela.locator("#apagar").click()
        tela.locator("#apagar-sim").click()
        expect(tela.locator("#aviso")).to_contain_text("Notícia apagada")
        assert sql(f"select count(*) from noticias.noticias where titulo like '%{MARCA}%'") == "0"
        print("ok tira do ar, e só apaga depois de confirmar")
        assert not erros, erros
    except BaseException:
        for i, aberta in enumerate(contexto.pages):
            foto(aberta, f"falha-{i}")
            print("endereço:", aberta.url, "\n", aberta.locator("body").inner_text()[:800])
        print("erros na página:", erros)
        raise
    finally:
        navegador.close()
        sql(f"delete from noticias.noticias where titulo like '%{MARCA}%'")
print("TUDO OK")
