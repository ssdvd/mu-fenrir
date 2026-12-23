"""Grava em textos/servidor-habilidades.json as habilidades que o jogador pode ter, como estão no banco do OpenMU (só leitura).

Uso: python launcher/extrair-habilidades.py <container do Postgres>
O gerar-pacote.py usa este arquivo para exigir descrição de todas e para calcular os valores por nível dos talentos de mestre.
"""
import json
import subprocess
import sys
from pathlib import Path

SQL = """set default_transaction_read_only = on;
select json_agg(h order by numero) from (
  select s."Number" numero, split_part(s."Name", '||', 1) nome, s."AttackDamage" dano, s."Range" alcance,
    (select json_agg(c."Number" order by c."Number") from config."SkillCharacterClass" x join config."CharacterClass" c on c."Id" = x."CharacterClassId" where x."SkillId" = s."Id") classes,
    m."MaximumLevel" nivel_maximo, m."ValueFormula" valor, m."DisplayValueFormula" exibido, r."Number" substitui
  from config."Skill" s left join config."MasterSkillDefinition" m on m."Id" = s."MasterDefinitionId" left join config."Skill" r on r."Id" = m."ReplacedSkillId"
  where exists (select from config."SkillCharacterClass" x where x."SkillId" = s."Id")) h;"""


def main() -> None:
    saida = subprocess.run(["docker", "exec", "-i", sys.argv[1], "sh", "-c", 'psql -q -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d openmu -At'],
                           input=SQL.encode(), capture_output=True, check=True).stdout
    linhas = [json.dumps({k: v for k, v in h.items() if v is not None}, ensure_ascii=False) for h in json.loads(saida)]
    destino = Path(__file__).parent / "textos/servidor-habilidades.json"
    destino.write_text("[\n " + ",\n ".join(linhas) + "\n]\n", encoding="utf-8", newline="\n")
    print(f"{destino.name}: {len(linhas)} habilidades")


main()
