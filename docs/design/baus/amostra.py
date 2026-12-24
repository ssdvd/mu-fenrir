"""Amostra das janelas do baú, do saldo e do teclado: montagem com a arte, as medidas e a letra do cliente. Uma unidade = 1 px de referência do jogo."""
import base64,functools,io,re,subprocess,sys
from pathlib import Path
from PIL import Image,ImageFilter
A=Path('arte'); I=Path('C:/Users/david/repos/mu-fenrir/publico/site/app/estatico/itens'); Z=2.5
def uri(im):
    b=io.BytesIO(); im.save(b,'PNG'); return 'data:image/png;base64,'+base64.b64encode(b.getvalue()).decode()
@functools.cache
def arte(n,caixa=None):  # caixa em unidades de referência; a arte do pacote é o dobro
    im=Image.open(A/f'{n}.png'); return uri(im.crop([v*2 for v in caixa]) if caixa else im)
@functools.cache
def icone(n):
    q=Path(__file__).parent/f'icones/{n}.webp'; im=Image.open(q if q.exists() else I/f'{n}.webp').convert('RGBA'); return uri(im.crop(im.getbbox()))
def p(x,y,w,h,src='',cls='',txt='',est=''):
    fundo=f"background-image:url({src});" if src else ''
    return f'<div class="{cls}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;{fundo}{est}">{txt}</div>'
def janela(titulo,dentro,x=0,extra=''):
    return f'<div class="janela" style="left:{x}px">'+p(0,0,190,429,arte('newui_msgbox_back',(0,0,190,429)))+p(0,0,190,64,arte('newui_item_back01'))+p(0,64,21,320,arte('newui_item_back02-L'))+p(169,64,21,320,arte('newui_item_back02-R'))+p(0,384,190,45,arte('newui_item_back03'))+p(0,11,190,14,'','titulo',titulo,extra)+dentro+'</div>'
def grade(x,y,c,l,itens):
    s=''
    for cx,cy,w,h,_ in itens: s+=p(x+cx*20,y+cy*20,w*20,h*20,'','cheia')
    s+=f'<div style="left:{x}px;top:{y}px;width:{c*20+1}px;height:{l*20+1}px;background-image:url({arte("newui_item_box")});background-size:20px 20px;background-repeat:repeat"></div>'
    fx,fy,fw,fh=x-4,y-3,c*20+9,l*20+9
    T='newui_item_table0'
    s+=p(fx,fy,14,14,arte(T+'1(L)'))+p(fx+fw-14,fy,14,14,arte(T+'1(R)'))+p(fx,fy+fh-14,14,14,arte(T+'2(L)'))+p(fx+fw-14,fy+fh-14,14,14,arte(T+'2(R)'))
    s+=p(fx+14,fy,fw-28,14,arte(T+'3(Up)'))+p(fx+14,fy+fh-14,fw-28,14,arte(T+'3(Dw)'))+p(fx,fy+14,14,fh-28,arte(T+'3(L)'))+p(fx+fw-14,fy+14,14,fh-28,arte(T+'3(R)'))
    for cx,cy,w,h,n in itens: s+=p(x+cx*20+1,y+cy*20+1,w*20-2,h*20-2,icone(n),'item')
    return s
def aba(x,y,t,estado):
    return p(x,y,32,20,arte('newui_guild_tab02'),'aba '+estado,f'<i></i><b>{t}</b>')
@functools.cache
def botao_saldo():
    b=Image.open(A/'newui_Bt_lock02.png').crop((0,0,72,58)); px=b.load()
    # Mesma moldura do botão do cadeado, com o miolo de ferro refeito e a joia por cima.
    miolo=Image.new('RGBA',(72,58))
    for y in range(58):
        for x in range(72): miolo.putpixel((x,y),tuple(int(v*.42) for v in px[14 if x<36 else 57,y][:3])+(255,))
    m=Image.new('L',(72,58)); m.paste(255,(15,9,57,46)); b.paste(miolo,(0,0),m.filter(ImageFilter.GaussianBlur(1.5)))
    j=Image.open(I/'14-13.webp').convert('RGBA'); j=j.crop(j.getbbox()); j.thumbnail((34,34)); b.alpha_composite(j,((72-j.width)//2,(54-j.height)//2)); return uri(b)
ROM=['I','II','III','IV','V','VI','VII','VIII','IX','X']  # rótulo das abas: para trocar por 1 a 10, mude aqui
def cadeado():
    im=Image.open(A/'newui_Bt_lock.png').crop((22,10,50,44)); px=im.load()  # o cadeado do botão do próprio baú, sem a moldura
    saida=Image.new('RGBA',im.size); q=saida.load()
    for y in range(im.height):
        for x in range(im.width):
            r,g,b,a=px[x,y]; ouro=max(0,min(1,(r-b-25)/60)); q[x,y]=(r,g,b,int(a*ouro))
    return uri(saida)
CADEADO=cadeado()
def abas(livres,ativa,sobre):
    # As liberadas dividem o espaço que sobra; as trancadas são estreitas. Com as 10 liberadas, 16 px cada.
    fina=13 if livres<10 else 0; larga=(160-fina*(10-livres))/livres; s=''; x=15
    for i in range(10):
        w=larga if i<livres else fina; e='ativa' if i==ativa else 'sobre' if i==sobre else ''
        if i<livres: s+=p(x,34,w,20,arte('newui_guild_tab02'),f'aba {e}',f'<i></i><b style="font-size:{(12 if i==ativa else 10) if w>20 else (9.5 if i==ativa else 9) if w>17 else 7.6}px">{ROM[i]}</b>')
        else: s+=p(x,34,w,20,arte('newui_guild_tab02'),f'aba trancada {e}',f'<i></i><u style="background-image:url({CADEADO})"></u>')
        x+=w
    return s
def bau(x,livres,ativa,sobre,itens,zen,titulo,dica=''):
    s=abas(livres,ativa,sobre)+grade(15,57,8,15,itens)
    s+=p(10,365,170,23,arte('newui_item_money3',(0,0,170,23)))+p(60,370,108,14,'','zen',zen)
    for bx,n in ((13,'newui_Bt_money01'),(50,'newui_Bt_money02'),(87,'newui_Bt_lock02')): s+=p(bx,391,36,29,arte(n,(0,0,36,29)))
    return janela(titulo,s+p(124,391,36,29,botao_saldo())+dica,x)
def secao(y,t): return p(12,y,166,14,'','secao',f'<i></i><b>{t}</b><i class="d"></i>')
def linha(y,ic,nome,q,sobre=False):
    return p(12,y,166,17,'','linha'+(' sobre' if sobre else '')+(' zero' if not q else ''),f'<u style="background-image:url({icone(ic)})"></u><span>{nome}</span><s></s><b>{q}</b>')
def saldo(x):
    J=[('14-13','Bênção',132),('14-14','Alma',87),('14-16','Vida',24),('14-22','Criação',9),('12-15','Caos',61),('14-31','Guardião',3),('14-42','Harmonia',0),('14-41','Pedra Preciosa',12),('14-43','Refino Inferior',4),('14-44','Refino Superior',1)]
    C=[('14-11','Caixa da Sorte',6),('12-32','Fita Vermelha',2),('12-34','Fita Azul',1),('14-32','Chocolate Rosa',5),('14-45','Abóbora da Sorte',3),('14-141','Estojo Brilhante',1)]
    s=p(11,31,168,386,'','fundo')+secao(35,'Joias')+''.join(linha(51+i*17.4,*j,sobre=i==1) for i,j in enumerate(J))
    s+=secao(231,'Caixas')+''.join(linha(247+i*17.4,*c) for i,c in enumerate(C))
    s+=p(12,396,166,12,'','nota','Inventário e todos os baús da conta')
    return janela('Saldo',s,x)
def teclado(x,altura_linha):
    s=p(4,5,222,230,arte('newui_msgbox_back',(0,0,222,150)),est='background-size:222px 150px;background-repeat:repeat;')+p(0,0,230,67,arte('newui_msgbox_top'))+p(0,67,230,123,arte('newui_msgbox_middle'))+p(0,190,230,50,arte('newui_msgbox_bottom'))
    s+=p(23,37,184,16,'','frase','Escolha uma nova senha')+p(23,53,184,16,'','frase','Escolha uma senha de 4 números')+p(23,76,184,14,'','digitos','**')
    for i,t in enumerate(list('7305916284')+['Del']):
        bx,by=(45+i%5*28,96+i//5*20) if i<10 else (101,136)
        s+=p(bx,by,26,18,arte('newui_btn_empty',(0,0,108,29)),'tecla',f'<b style="line-height:{altura_linha}px">{t}</b>')
    s+=p(30,190,54,30,arte('newui_button_ok',(0,0,108,60)))+p(146,190,54,30,arte('newui_button_cancel',(0,0,108,60)))
    return f'<div class="janela" style="left:{x}px;width:230px;height:240px">{s}</div>'
CSS=f"""@font-face{{font-family:P;src:url(file:///C:/Windows/Fonts/pala.ttf)}}@font-face{{font-family:P;font-weight:700;src:url(file:///C:/Windows/Fonts/palab.ttf)}}
*{{margin:0;box-sizing:border-box}}body{{background:radial-gradient(circle at 50% 40%,#2a211b,#0c0a09 75%);font-family:P;zoom:{Z};color:#e4dccb;overflow:hidden}}
div{{position:absolute;background-size:100% 100%;background-repeat:no-repeat}}.janela{{top:22px;width:190px;height:429px;filter:drop-shadow(0 3px 6px #000)}}
.titulo{{text-align:center;font:700 10px/14px P;color:#d8d8d8;text-shadow:0 0 1px #000,0 1px 1px #000}}.cheia{{background:rgba(80,128,128,.6)}}.item{{background-size:contain;background-position:center}}
.zen{{text-align:right;font:700 10px/14px P;color:#ffdc96;text-shadow:0 1px 1px #000}}
.aba{{border-radius:3px 3px 0 0}}.aba b{{position:absolute;inset:0;text-align:center;font:700 10px/21px P;color:#9a8d76;text-shadow:0 1px 1px #000}}.aba i{{position:absolute;inset:1px 1px 0;border-radius:3px 3px 0 0;border:.5px solid #5b554c;border-bottom:0}}
.aba.sobre b{{color:#fff0c8}}.aba.sobre i{{border-color:#c88230;background:linear-gradient(0deg,#f07a2860,#f07a2800 75%)}}
.aba.ativa b{{color:#ffdc78;font-size:12px;text-shadow:0 0 4px #ff7a18,0 1px 1px #000}}.aba.ativa i{{border-color:#e8dcc0;background:linear-gradient(0deg,#d2520cc0,#5a1c0490 45%,#1a0e0660);box-shadow:inset 0 1px 0 #fff6,0 0 4px #f07a2866}}
.aba.trancada{{filter:brightness(.62)}}.aba.trancada u{{position:absolute;left:0;right:0;top:4.5px;height:11px;background-size:contain;background-repeat:no-repeat;background-position:center;opacity:.8}}
.aba.trancada.sobre{{filter:brightness(1.15)}}.balao{{background:#0b0807ee;border:.6px solid #c88230;border-radius:2px;text-align:center;font:8px/11px P;padding-top:2px;color:#d8d0c0;z-index:5}}.balao b{{color:#ffdc78}}
.aviso{{text-align:center;font:9px/13px P;color:#a79c88}}.aviso b{{color:#8fc4ff;font-weight:400}}.ab,.cat{{text-align:center;font:9px/22px P;color:#b5b5b5}}.cat{{font-weight:700;line-height:26px}}.ab.sel,.cat.sel{{color:#fff}}
.pnome{{text-align:center;font:9.5px/13px P;color:#fff}}.pnome.novo{{color:#ffdc78;font-weight:700}}.ppreco{{text-align:center;font:9.5px/13px P;color:#ffeea1}}.btn{{text-align:center;font:9.5px/25px P;color:#fff}}.pag{{text-align:center;font:700 9.5px/13px P;color:#fff}}
.cart{{font:9px/13px P;color:#ffeea1;display:flex;justify-content:space-between}}.lin{{background:rgb(106,97,88);font:9.5px/13px P;color:#fff;padding-left:3px}}
.fundo{{background:#00000078;border-radius:4px}}.secao b{{position:absolute;left:0;right:0;text-align:center;font:700 10px/14px P;color:#f0a850}}.secao i{{position:absolute;top:7px;left:0;width:56px;height:1px;background:linear-gradient(90deg,#c8823000,#c88230)}}.secao i.d{{left:auto;right:0;transform:scaleX(-1)}}
.linha{{display:flex;align-items:center;font:10.5px/17px P;padding:0 5px 0 3px;border-left:2px solid #0000}}.linha u{{width:17px;height:16px;background-size:contain;background-repeat:no-repeat;background-position:center;margin-right:5px}}.linha s{{flex:1;margin:5px 5px 0;border-bottom:1px dotted #5e4a2c}}.linha b{{color:#ffdc78}}
.linha.zero{{opacity:.42}}.linha.zero b{{color:#9a907e}}.linha.sobre{{border-left-color:#f07a28;background:linear-gradient(90deg,#f07a2870,#f07a2800)}}.linha.sobre span{{color:#fff}}.nota{{text-align:center;font:8.5px/12px P;color:#9a907e}}
.frase{{text-align:center;font:10.5px/16px P;color:#fff}}.digitos{{text-align:center;font:700 11px/14px P;letter-spacing:4px;color:#ffdc78}}.tecla{{overflow:visible}}.tecla b{{position:absolute;left:0;right:0;top:0;text-align:center;font-weight:400;font-size:9px;color:#fff}}
.leg{{font:9px/12px P;color:#cdbf9f;text-align:center}}.leg b{{color:#ffb060}}.marca{{font:7px/9px P;color:#8b806c;text-align:center}}"""
def foto(nome,w,h,corpo):
    usadas={}
    corpo=re.sub(r'data:image/png;base64,[A-Za-z0-9+/=]+',lambda m:usadas.setdefault(m[0],f'@{len(usadas)}@'),corpo)
    corpo=re.sub(r'url\(@(\d+)@\)',r'var(--i\1)',corpo); raiz=':root{'+''.join(f'--i{v[1:-1]}:url({k});' for k,v in usadas.items())+'}'
    Path('t.html').write_text(f'<meta charset=utf-8><style>{raiz}{CSS}</style><body>{corpo}'+p(0,h-13,w,9,'','marca','Montagem com a arte, as medidas e a letra do cliente. Ainda não é uma captura do jogo rodando.'),encoding='utf-8')
    subprocess.run(['C:/Program Files/Google/Chrome/Application/chrome.exe','--headless=new','--disable-gpu','--hide-scrollbars','--allow-file-access-from-files',f'--user-data-dir={Path("chrome").resolve()}',f'--window-size={int(w*Z)},{int(h*Z)}',f'--screenshot={Path(nome).resolve()}',Path('t.html').resolve().as_uri()],check=True,capture_output=True,timeout=60)
leg=lambda x,w,t:p(x,5,w,12,'','leg',t)
i1=[(0,0,1,3,'0-5'),(1,0,2,3,'8-1'),(3,0,1,1,'14-13'),(4,0,1,1,'14-13'),(5,0,1,1,'14-14'),(6,0,1,1,'14-22'),(7,0,1,1,'12-15'),(3,1,2,2,'7-1'),(5,1,2,2,'11-1'),(0,3,2,3,'9-1'),(2,3,2,2,'10-1'),(4,3,1,1,'14-11'),(5,3,1,1,'14-45'),(6,3,1,1,'12-30')]
i2=[(0,0,1,1,'14-32'),(1,0,1,1,'12-32'),(2,0,1,1,'14-16'),(0,1,2,2,'6-4')]
aviso=lambda x,y,w,txt:p(x,y,w,13,'','aviso',txt)
dica=p(38,57,118,27,'','balao','<b>Baú III trancado</b><br>Baú Extra, na loja do jogo (X)')
foto('amostra-bau.png',640,496,leg(12,190,'<b>2 liberados</b>: como toda conta começa')+bau(12,2,0,2,i1,'12.450.000','Baú 1 (Aberto)',dica)
  +leg(225,190,'<b>5 liberados</b>: com 3 comprados')+bau(225,5,2,None,i2,'750.000','Baú 3 (Aberto)')
  +leg(438,190,'<b>10 liberados</b>: o máximo')+bau(438,10,7,None,i2[2:],'0','Baú 8 (Aberto)')
  +aviso(12,458,616,'Ao clicar em um trancado, o jogo avisa: <b>O baú 3 está trancado. O Baú Extra, na loja do jogo (tecla X), libera o próximo.</b>'))
def loja():
    P=[('14-162','Mochila Mágica',690),('14-163','Expansão do Baú',2490),('14-144','Baú Extra',1990),('14-169','Lutador da Fúria',500),('13-54','Reset de Força',250),('13-55','Reset de Agilidade',250),('13-56','Reset de Vitalidade',250),('13-57','Reset de Energia',250),('13-58','Reset de Comando',250)]
    s=p(0,0,640,429,arte('Ingame_shopback'))
    for i,n in enumerate(('W Coin (C)','W Coin (P)','Goblin','Enviar','Converter')): s+=p(95+i*77,0,76,23,arte('Ingame_Tab_Up',(0,0 if i else 23,76,23 if i else 46)),'ab'+('' if i else ' sel'),n)
    for i,n in enumerate(('Especial','Selos','Pergaminhos','Mascotes','Anéis','Bilhetes','Poções')):
        s+=p(13,31+i*33,73,27,arte('Ingame_Bt01',(0,0 if i else 54,73,27 if i else 81)),'cat'+('' if i else ' sel'),n)
        if i<6: s+=p(47,57+i*33,4,8,arte('Ingame_Deco_Center',(0,0,4,8)))
    s+=p(0,219,47,100,arte('Ingame_Deco_Dn'))
    for i,(ic,nome,preco) in enumerate(P):
        x,y=i%3*122,i//3*121
        if (I/f'{ic}.webp').exists(): s+=p(x+130,y+53,52,54,icone(ic),'item')
        s+=p(x+103,y+38,108,13,'','pnome'+(' novo' if nome=='Baú Extra' else ''),nome)+p(x+105,y+111,104,13,'','ppreco',f'{preco:,} W Coin'.replace(',','.'))
        s+=p(x+162,y+126,52,26,arte('Ingame_Bt03',(0,0,52,26)),'btn','Comprar')
    s+=p(231,397,20,23,arte('ingame_Bt_page_L',(0,0,20,23)))+p(307,397,20,23,arte('ingame_Bt_page_R',(0,0,20,23)))+p(251,402,56,13,'','pag','1 / 1')
    s+=p(498,21,122,13,'','pag','Personagem')
    for i,(a,b) in enumerate((('W Coin (C)','3.500'),('W Coin (P)','0'),('Pontos Goblin','1.200'))): s+=p(498,48+i*15,124,13,'','cart',f'<span>{a}</span><b>{b}</b>')
    for x,n in ((519,'Gift'),(546,'Cash'),(573,'Reset')): s+=p(x,94,25,25,arte(f'Ingame_Bt_{n}',(0,0,25,25)))
    s+=p(486,208,49,20,arte('ingame_Tab01'),'ab sel','Baú')+p(533,208,49,20,'','ab','Presentes')+p(492,231,96,13,'','pag','Item')+p(588,231,42,13,'','pag','Prazo')
    s+=p(490,245,131,13,'','lin','Baú Extra')+p(518,366,80,30,arte('IGS_Storage_Page'))+p(500,369,20,22,arte('IGS_Storage_Page_Left',(0,0,20,22)))+p(596,369,20,22,arte('IGS_Storage_Page_Right',(0,0,20,22)))+p(530,374,56,13,'','pag','1 / 1')
    s+=p(572,396,52,26,arte('Ingame_Bt03',(0,0,52,26)),'btn','Usar')+p(484,392,36,29,arte('newui_exit_00',(0,0,36,29)))
    return f'<div class="janela" style="left:10px;width:640px;height:429px">{s}</div>'
foto('amostra-loja.png',660,496,leg(10,640,'O <b>Baú Extra</b> na loja do jogo, categoria Especial')+loja()+aviso(10,458,640,'Cada um libera o próximo baú da conta, na hora e para sempre, até 10. Com 10, a compra é recusada sem cobrar. Não pode ser dado de presente.'))
foto('amostra-saldo.png',330,468,leg(70,190,'Janela de <b>saldo</b>, mouse sobre a Alma')+saldo(70))
foto('amostra-teclado.png',496,278,leg(12,230,'<b>Antes</b>: número na borda de baixo')+teclado(12,30)+leg(254,230,'<b>Depois</b>: número no centro')+teclado(254,18))
