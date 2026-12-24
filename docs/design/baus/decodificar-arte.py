import io,struct,sys
from pathlib import Path
from PIL import Image,ImageDraw
R=Path('C:/Users/david/repos/mu-fenrir/cliente/jogo/Data')
def abrir(n):
    for raiz in ('TexturePacks/fenrir/Interface','Interface'):
        for ext in ('.OZT','.OZJ'):
            p=R/raiz/(n+ext)
            if p.exists():
                b=p.read_bytes()
                if ext=='.OZJ': return Image.open(io.BytesIO(b[24:])).convert('RGBA'),raiz
                return Image.open(io.BytesIO(b[4:])).convert('RGBA'),raiz
    raise FileNotFoundError(n)
N='newui_item_back01 newui_item_back02-L newui_item_back02-R newui_item_back03 newui_msgbox_back newui_msgbox_top newui_msgbox_middle newui_msgbox_bottom newui_item_money3 newui_Bt_money01 newui_Bt_money02 newui_Bt_lock newui_Bt_lock02 newui_expansion_btn newui_button_ok newui_button_cancel newui_btn_empty newui_btn_empty_small newui_btn_empty_very_small newui_item_box newui_guild_tab01 newui_guild_tab02 newui_guild_tab03 Quest_tab01 Quest_tab02 Quest_tab03 newui_exit_00 newui_item_table01(L) newui_item_table01(R) newui_item_table02(L) newui_item_table02(R) newui_item_table03(Up) newui_item_table03(Dw) newui_item_table03(L) newui_item_table03(R)'.split()
folha=Image.new('RGBA',(1500,1000),(60,60,90,255)); d=ImageDraw.Draw(folha); x=y=a=0
for n in N:
    im,raiz=abrir(n); im.save(f'arte/{n}.png'); print(n,im.size,raiz[:7])
    m=im.copy(); m.thumbnail((230,230))
    if x+m.width>1490: x,y,a=0,y+a+16,0
    folha.paste(m,(x,y),m); d.text((x,y+m.height),n[6:26],fill='white'); x+=max(m.width,70)+10; a=max(a,m.height)
folha.save('folha.png')
