"""Testa a janela do Jerint (Devias), que o cliente fecha sem avisar o servidor: ela e os outros NPCs têm de abrir de novo.

Uso: testar_jerint.py <container do banco>

A conta é criada direto no banco. Só rodar em cópia de teste. Precisa da imagem do bot (testes/carga).
"""
import base64
import json
import os
import secrets
import subprocess
import sys
from pathlib import Path

BANCO = sys.argv[1]
IP, REDE = os.environ["IP_BOT"], os.environ.get("REDE_BOT", "").split()
manifesto = Path(__file__).parent.parent / "publico/site/app/estatico/atualizacao/versao.json"
SERIAL = json.loads(base64.b64decode(json.loads(manifesto.read_text())["dados"]))["serial"]
nome, SENHA = "jer" + secrets.token_hex(2), secrets.token_hex(8)
JERINT = "abriu: 36"  # 0x24, a janela dele no pacote


def sql(texto):
    r = subprocess.run(["docker", "exec", "-i", BANCO, "psql", "-qXAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "openmu"],
                       input=texto, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def jogar(*passos):
    r = subprocess.run(["docker", "run", "--rm", *REDE, "-e", "SERIAL=" + SERIAL, os.environ.get("IMAGEM_BOT", "mu-online-carga"),
                        IP, "45902", "roteiro", nome, SENHA, nome, *passos], capture_output=True, text=True, encoding="utf-8", timeout=90)
    assert r.returncode == 0, (r.stdout + r.stderr)[-900:]
    assert "morreu" not in r.stdout, "o personagem morreu, o teste não vale:\n" + r.stdout
    return r.stdout


def por(npc):
    """Fora do jogo, põe o personagem ao lado do NPC, em Devias. Os Elite Yeti em volta do Jerint batem: vai com defesa e vida de sobra."""
    sql(f"""update data."StatAttribute" s set "Value" = case when split_part(d."Designation", '||', 1) = 'Level' then 400 else 30000 end
        from config."AttributeDefinition" d, data."Character" c where d."Id" = s."DefinitionId" and c."Id" = s."CharacterId" and c."Name" = '{nome}'
          and split_part(d."Designation", '||', 1) in ('Level', 'Base Strength', 'Base Vitality', 'Base Agility', 'Base Energy', 'Current Health');
      update data."Character" set "CurrentMapId" = m."Id", "PositionX" = s."X1" + 1, "PositionY" = s."Y1" - 1
      from config."MonsterSpawnArea" s join config."MonsterDefinition" d on d."Id" = s."MonsterDefinitionId"
      join config."GameMapDefinition" m on m."Id" = s."GameMapId"
      where data."Character"."Name" = '{nome}' and d."Number" = {npc} and m."Number" = 2""")


sql(f"""insert into data."Account" ("Id", "LoginName", "PasswordHash", "SecurityCode", "EMail", "RegistrationDate", "State", "TimeZone", "VaultPassword", "IsVaultExtended")
  values (gen_random_uuid(), '{nome}', public.crypt('{SENHA}', public.gen_salt('bf', 8)), '', '', now(), 0, 0, '', false)""")
jogar()
falhas = 0


def conferir(titulo, saida, certo):
    global falhas
    falhas += not certo
    print("ok" if certo else "FALHOU", titulo, "" if certo else "\n" + saida, flush=True)


por(522)
s = jogar("falar:522", "falar:522", "entrar")
conferir("abre de novo sem andar (Esc ou Fechar), e o botão de entrar ainda responde", s, s.count(JERINT) == 2 and "guardião" in s)
por(522)
s = jogar("falar:522", "andar:1", "falar:522", "entrar")
conferir("abre de novo depois de andar", s, s.count(JERINT) == 2 and "guardião" in s)
por(522)
s = jogar("falar:522", "andar:1", "entrar")
conferir("depois de andar, entrar sem falar com ele não vale", s, s.count(JERINT) == 1 and "guardião" not in s)
print("TUDO OK" if not falhas else f"{falhas} falha(s)")
sys.exit(bool(falhas))
