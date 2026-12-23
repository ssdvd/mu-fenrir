"""Cópia de teste do jogo: arquivos grandes por hardlink, os que mudam são cópias."""
import os,shutil,sys
from pathlib import Path
sys.path.insert(0,'repo/launcher')
import programa
C=Path('C:/Users/david/repos/mu-online/cliente'); J=C/'jogo'; D=Path('cliente')
if not D.exists():
    for raiz,_,fs in os.walk(J):
        r=Path(raiz).relative_to(J); (D/r).mkdir(parents=True,exist_ok=True)
        for f in fs:
            if f in('Main.pdb','MuClient.lib','Main.map','Main.exe'): continue
            a,b=Path(raiz)/f,D/r/f
            if len(r.parts)==0 or 'RmlUi' in r.parts: shutil.copy2(a,b)
            else: os.link(a,b)
    t=(D/'config.ini.template').read_text(); (D/'config.ini.template').write_text(t.replace('Name=fenrir-dev','Name=fenrir-mapas').replace('Width=1280','Width=1920').replace('Height=720','Height=1080'))
o=(C/'Main.original.exe').read_bytes(); at=(J/'Main.exe').read_bytes()
p=programa.Programa(o); n=programa.nitidez(p,o); m=programa.mapa(p,o,n[0][0]+(len(programa.NITIDO)+15&~15))
b=bytearray(at)
for pos,tam,novo in m:
    assert at[pos:pos+tam]==o[pos:pos+tam] or not any(at[pos:pos+tam]),hex(pos)
    assert len(novo)==tam or not any(o[pos:pos+tam]); b[pos:pos+len(novo)]=novo
(D/'Main.exe').write_bytes(b); print(len(m),'trocas')
