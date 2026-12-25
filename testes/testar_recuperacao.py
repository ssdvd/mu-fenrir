"""Testa a recuperação de senha no ensaio, com banco, jogo e site de verdade, menos o envio do e-mail: o link sai do próprio site.

Uso: testar_recuperacao.py <container do banco> <container do site> <url do site>. Só rodar em cópia de teste.
"""
import http.cookiejar
import json
import secrets
import subprocess
import sys
import urllib.error
import urllib.request

BANCO, SITE, URL = sys.argv[1], sys.argv[2], sys.argv[3].rstrip("/")
sufixo = secrets.token_hex(2)
UMA, OUTRA, GM, SEM = "rec" + sufixo, "red" + sufixo, "reg" + sufixo, "res" + sufixo
EMAIL, SENHA, NOVA = f"rec{sufixo}@exemplo.com", secrets.token_hex(8), secrets.token_hex(8)


navegador = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def rodar(*comando, entrada=None):
    r = subprocess.run(["docker", "exec", "-i", *comando], input=entrada, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr[-600:]
    return r.stdout.strip()


def sql(texto, *opcoes):
    return rodar(*opcoes, BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu", entrada=texto)


def pedir(caminho, dados):
    req = urllib.request.Request(URL + caminho, json.dumps(dados).encode(), {"Content-Type": "application/json", "Origin": URL})
    try:
        with navegador.open(req, timeout=20) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def contas(email):
    """As contas do e-mail, vistas pelo usuário de banco do site."""
    return sorted(x.split("|")[0] for x in sql(f"set role site; select * from site.recuperar('{email}')").splitlines())


sql("".join(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{nome}', public.crypt('{SENHA}', public.gen_salt('bf', 10)), '', '{email}', now(), {estado}, 0, '', false);"""
            for nome, email, estado in ((UMA, EMAIL.title(), 0), (OUTRA, EMAIL, 0), (GM, EMAIL, 2), (SEM, "", 0))))
assert contas(EMAIL) == [UMA, OUTRA], contas(EMAIL)
assert contas("") == [] and contas("%") == [] and contas("ninguem" + EMAIL) == []
print("ok banco: acha as contas do e-mail, sem as da equipe nem as que não têm e-mail")

def link(conta, email):
    """A chave do link que o site mandaria."""
    return rodar(SITE, "python", "-c", "import sys; from app import principal as p; "
                 "print(p.recuperacoes.dumps([sys.argv[2], next(c['marca'] for c in p.consultar('select * from site.recuperar(%s)', sys.argv[1]) if c['usuario'] == sys.argv[2])]))",
                 email, conta)


chave = link(UMA, EMAIL)
assert pedir("/api/recuperar/conta", {"chave": chave}) == (200, {"usuario": UMA})
assert pedir("/api/recuperar/conta", {"chave": chave[:-2] + "xx"})[0] == 410
assert pedir("/api/recuperar/senha", {"chave": chave, "nova": "curta"})[0] == 400
codigo, corpo = pedir("/api/recuperar/senha", {"chave": chave, "nova": NOVA})
assert codigo == 200, corpo
assert pedir("/api/recuperar/senha", {"chave": chave, "nova": SENHA})[0] == 410, "o link serviu duas vezes"
assert pedir("/api/entrar", {"usuario": UMA, "senha": SENHA})[0] == 401
assert pedir("/api/entrar", {"usuario": UMA, "senha": NOVA})[0] == 200
assert pedir("/api/entrar", {"usuario": OUTRA, "senha": SENHA})[0] == 200, "mexeu na outra conta do mesmo e-mail"
print("ok site: o link troca a senha uma vez só, e só da conta dele")

assert pedir("/api/entrar", {"usuario": SEM, "senha": SENHA})[0] == 200
assert pedir("/api/email", {"email": "errado" + EMAIL, "senha": "outra-senha"})[0] == 401
assert pedir("/api/email", {"email": "errado" + EMAIL, "senha": SENHA})[0] == 200
antigo = link(SEM, "errado" + EMAIL)
assert pedir("/api/email", {"email": "certo" + EMAIL, "senha": SENHA})[0] == 200
assert contas("certo" + EMAIL) == [SEM] and contas("errado" + EMAIL) == []
assert pedir("/api/recuperar/conta", {"chave": antigo})[0] == 410, "o link do e-mail errado continuou valendo"
assert pedir("/api/recuperar/conta", {"chave": link(SEM, "certo" + EMAIL)})[0] == 200
print("ok site: conta sem e-mail cadastra um, e corrigir o endereço mata o link antigo")

# O ensaio não tem a senha da caixa: nada sai daqui.
codigo, corpo = pedir("/api/recuperar", {"email": EMAIL})
assert codigo == 503 and "suporte@" in corpo["detail"], (codigo, corpo)
print("ok site: sem a senha da caixa, manda escrever para o suporte")
