"""Testa o launcher de verdade (só no Windows), numa pasta descartável e contra um site local.

Uso: python testes/testar_launcher.py <pasta de teste>. Na primeira vez baixa cerca de 900 MB do GitHub e 290 MB da Webzen.
"""
import base64
import functools
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PASTA = Path(sys.argv[1]).resolve()
SITE = Path(tempfile.mkdtemp())
shutil.copytree(RAIZ / "publico/site/app/estatico", SITE, dirs_exist_ok=True)
MANIFESTO = SITE / "atualizacao/versao.json"
NOVIDADES = SITE / "novidades.json"
LAUNCHER = SITE.parent / (SITE.name + "-MU-Fenrir.exe")
shutil.copy(SITE / "atualizacao/MU-Fenrir.exe", LAUNCHER)


class Servidor(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Servidor, directory=str(SITE)))
threading.Thread(target=web.serve_forever, daemon=True).start()
ORIGEM = f"http://127.0.0.1:{web.server_port}/"


# Configuração de um jogador de mentira: a do jogo instalado neste PC não entra no teste.
APPDATA = Path(tempfile.mkdtemp())
CONFIG = APPDATA / "MuMain/mu-fenrir/config.ini"
CONFIG.parent.mkdir(parents=True)


def rodar(*args, origem=ORIGEM):
    registro = PASTA / "launcher.log"
    registro.unlink(missing_ok=True)
    codigo = subprocess.run([str(LAUNCHER), "--silencioso", "--pasta", str(PASTA), "--origem", origem, *args], timeout=1800, env={**os.environ, "APPDATA": str(APPDATA)}).returncode
    return codigo, registro.read_text(encoding="utf-8")


def dados():
    return json.loads(base64.b64decode(json.loads(MANIFESTO.read_text())["dados"]))


def serial_no_exe():
    d = dados()["exe"]["posicao"]
    return (PASTA / "Main.exe").read_bytes()[d:d + 16].decode()


def conferir(nome, ok, detalhe=""):
    print(("ok " if ok else "FALHA ") + nome, "" if ok else detalhe, flush=True)
    if not ok:
        sys.exit(1)


# Quem mexeu nas opções que saíram da janela volta ao padrão, e só nelas.
MEXIDA = ("[LOGIN]\r\nEncryptedUsername=\xe9x=1\r\n[UI]\r\nLocale=en\r\nFont=DejaVu Sans\r\nRmlTheme=modern\r\nUIScalePercent=125\r\n"
          "[Render]\r\n; nota\r\nTexturePack=\r\nUseS6PlayerModels=0\r\nLook=Enhanced\r\nSharpness=100\r\n")
CERTA = MEXIDA.replace("DejaVu Sans", "").replace("modern", "fenrir").replace("TexturePack=", "TexturePack=fenrir").replace("Models=0", "Models=1")
CONFIG.write_bytes(MEXIDA.encode("latin-1"))
codigo, log = rodar()
conferir("instala ou atualiza", codigo == 0 and serial_no_exe() == dados()["serial"], log)
programa = (PASTA / "Main.exe").read_bytes()
conferir("textos e título novos no programa", b"MU Fenrir\0" in programa and "Lembrar usuário\0".encode("utf-16le") in programa)
conferir("tema e texturas no lugar", (PASTA / "Data/Interface/RmlUi/themes/fenrir/main_frame.rcss").exists() and (PASTA / "Data/TexturePacks/fenrir/Logo/MU-logo.OZT").exists())
AUDIO = json.loads((SITE / "atualizacao/audio.json").read_text(encoding="utf-8"))
conferir("sons e músicas no lugar", all((PASTA / a[0]).stat().st_size == a[4] for a in AUDIO["arquivos"]) and "Parte dos sons" not in log, log)
modelo = (PASTA / "config.ini.template").read_text(encoding="utf-8-sig")
conferir("configuração usa o tema", "RmlTheme=fenrir" in modelo and "[Render]\nTexturePack=fenrir" in modelo and "Name=mu-fenrir" in modelo, modelo)
conferir("opções retiradas voltam ao padrão, o resto fica", CONFIG.read_bytes() == CERTA.encode("latin-1"), CONFIG.read_bytes())
CONFIG.write_bytes(b"[UI]\r\nLocale=pt\r\n")
codigo, log = rodar()
conferir("opção que falta na configuração entra", all(x in CONFIG.read_text() for x in ("[UI]\nRmlTheme=fenrir\nFont=\nLocale=pt\n", "[Render]\nUseS6PlayerModels=1\nTexturePack=fenrir\n")), CONFIG.read_text())
gravada = CONFIG.stat().st_mtime_ns
codigo, log = rodar()
conferir("configuração certa não é regravada", CONFIG.stat().st_mtime_ns == gravada)
codigo, log = rodar()
conferir("sem novidade, não baixa nada", codigo == 0 and "Baixando" not in log and "Atualizando" not in log, log)

(PASTA / "Data/Local/ServerList.json").write_text("{}")
with open(PASTA / "Main.exe", "r+b") as f:
    f.seek(dados()["exe"]["posicao"])
    f.write(b"k1Pk2jcET48mxL3b")
codigo, log = rodar()
conferir("arquivo e serial mexidos voltam ao certo", codigo == 0 and "Baixando" not in log and serial_no_exe() == dados()["serial"]
         and "Odin (VIP)" in (PASTA / "Data/Local/ServerList.json").read_text(encoding="utf-8"), log)

antigo, serial_antigo = MANIFESTO.read_text(), serial_no_exe()
novo_env = {**os.environ, "FENRIR_PUBLICO": str(SITE)}


def publicar():
    maior = ".".join([*dados()["versao"].split(".")[:2], str(int(dados()["versao"].split(".")[2]) + 1)])
    novidades = [v for v in json.loads(NOVIDADES.read_text(encoding="utf-8")) if "data" in v]
    NOVIDADES.write_text(json.dumps([{"resumo": "teste", "novo": ["teste"]}, *novidades]), encoding="utf-8")
    subprocess.run([sys.executable, str(RAIZ / "launcher/publicar.py"), maior], env=novo_env, check=True, stdout=subprocess.DEVNULL)
    return maior


maior = publicar()
codigo, log = rodar()
conferir("versão nova troca só o necessário", codigo == 0 and "Baixando" not in log and f"ok {maior}" in log and serial_no_exe() != serial_antigo, log)

som = PASTA / "Data/Sound/iButtonClick.wav"
som.unlink()
lista = (SITE / "atualizacao/audio.json").read_bytes()
(SITE / "atualizacao/audio.json").write_text(json.dumps({**AUDIO, "url": "http://127.0.0.1:9/fora.zip"}), encoding="utf-8")
publicar()
codigo, log = rodar()
conferir("fonte dos sons fora do ar não impede o jogo", codigo == 0 and "Parte dos sons" in log and not som.exists() and serial_no_exe() == dados()["serial"], log)
(SITE / "atualizacao/audio.json").write_bytes(lista)
publicar()
codigo, log = rodar()
conferir("som que faltou volta depois", codigo == 0 and som.exists() and "Parte dos sons" not in log, log)
codigo, log = rodar()
conferir("com o som completo, não baixa de novo", codigo == 0 and "Baixando" not in log and "Conferindo sons" not in log, log)

certo = MANIFESTO.read_text()
MANIFESTO.write_text(antigo)
codigo, log = rodar("--jogar")
conferir("recusa manifesto antigo reapresentado", codigo == 1 and "mais antiga" in log, log)

falso = json.loads(certo)
d = json.loads(base64.b64decode(falso["dados"]))
d["pacotes"][0]["url"] = "http://mal.exemplo/virus.tar.gz"
MANIFESTO.write_text(json.dumps({**falso, "dados": base64.b64encode(json.dumps(d).encode()).decode()}))
codigo, log = rodar("--jogar")
conferir("recusa manifesto sem assinatura válida", codigo == 1 and "não foi assinada" in log, log)

MANIFESTO.write_text(certo)
codigo, log = rodar("--jogar", origem="http://127.0.0.1:9/")
conferir("sem site não abre o jogo", codigo == 1 and "Não consegui falar com o site" in log, log)

with open(SITE / "atualizacao/MU-Fenrir.exe", "ab") as f:
    f.write(b"x")
(PASTA / "MU-Fenrir.exe").unlink()
codigo, log = rodar()
conferir("recusa launcher diferente do assinado", codigo == 1 and not (PASTA / "MU-Fenrir.exe").exists(), log)
shutil.copy(LAUNCHER, SITE / "atualizacao/MU-Fenrir.exe")

(PASTA / "Data/Interface/RmlUi/themes/fenrir/main_frame.rcss").unlink()
(PASTA / "Data/Local/Por/slide_por.bmd").write_bytes(b"x")
shutil.rmtree(PASTA / "originais")
(PASTA / "shaders").rename(PASTA / "shaders-sumiu")
codigo, log = rodar("--reparar")
conferir("reparar refaz pasta apagada", codigo == 0 and (PASTA / "shaders").is_dir() and "Baixando programa" in log and (PASTA / "Data/Interface/RmlUi/themes/fenrir/main_frame.rcss").exists()
         and (PASTA / "Data/Local/Por/slide_por.bmd").stat().st_size > 1000 and b"MU Fenrir\0" in (PASTA / "Main.exe").read_bytes(), log)
shutil.rmtree(PASTA / "shaders-sumiu")
print("TUDO OK")
