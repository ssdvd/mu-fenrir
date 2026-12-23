import ctypes,sys,time,subprocess
from ctypes import wintypes as w
from PIL import Image
u=ctypes.WinDLL('user32'); g=ctypes.WinDLL('gdi32'); u.SetProcessDPIAware()
u.PostMessageW.argtypes=[w.HWND,w.UINT,ctypes.c_size_t,ctypes.c_ssize_t]
g.CreateCompatibleDC.restype=g.CreateCompatibleBitmap.restype=g.SelectObject.restype=u.GetDC.restype=ctypes.c_void_p
g.CreateCompatibleDC.argtypes=[ctypes.c_void_p]; g.CreateCompatibleBitmap.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_int]; g.SelectObject.argtypes=[ctypes.c_void_p]*2
u.PrintWindow.argtypes=[w.HWND,ctypes.c_void_p,w.UINT]; g.GetDIBits.argtypes=[ctypes.c_void_p,ctypes.c_void_p,w.UINT,w.UINT,ctypes.c_void_p,ctypes.c_void_p,w.UINT]
k32=ctypes.WinDLL('kernel32',use_last_error=True)
u.CreateDesktopW.restype=ctypes.c_void_p; u.SetThreadDesktop.argtypes=[ctypes.c_void_p]
desk=u.CreateDesktopW('mapateste',None,None,0,0x10000000,None); print('desktop',bool(desk),u.SetThreadDesktop(desk))
class SI(ctypes.Structure): _fields_=[('cb',w.DWORD),('r',w.LPWSTR),('d',w.LPWSTR),('t',w.LPWSTR)]+[(f'a{i}',w.DWORD) for i in range(8)]+[('s',w.WORD),('c',w.WORD),('p',ctypes.c_void_p),('i',w.HANDLE),('o',w.HANDLE),('e',w.HANDLE)]
class PI(ctypes.Structure): _fields_=[('h',w.HANDLE),('t',w.HANDLE),('pid',w.DWORD),('tid',w.DWORD)]
N='C:/Users/david/AppData/Local/Temp/claude/s/104769847583/scratchpad/'
def win():
    r=[]
    @ctypes.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    def f(h,l):
        p=w.DWORD(); u.GetWindowThreadProcessId(h,ctypes.byref(p))
        c=ctypes.create_unicode_buffer(99); u.GetClassNameW(h,c,99)
        if p.value==pid and c.value=='SDL_app': r.append(h)
        return True
    pid=int(open(N+'pid').read()); u.EnumWindows(f,0); return r[0] if r else None
def foto(n,esc=1.0):
    h=win(); rc=w.RECT(); u.GetClientRect(h,ctypes.byref(rc)); W,H=rc.right,rc.bottom
    d=u.GetDC(None); m=g.CreateCompatibleDC(d); b=g.CreateCompatibleBitmap(d,W,H); g.SelectObject(m,b); u.PrintWindow(h,m,3)
    bi=(ctypes.c_uint32*10)(40,W,(-H)&0xffffffff,1|(32<<16),0,0,0,0,0,0); buf=ctypes.create_string_buffer(W*H*4); g.GetDIBits(m,b,0,H,buf,bi,0)
    i=Image.frombuffer('RGB',(W,H),buf.raw,'raw','BGRX',0,1)
    if esc!=1: i=i.resize((int(W*esc),int(H*esc)))
    i.save(N+n+'.png'); print(n,W,H)
def lp(x,y): return (y<<16)|x
def mover(x,y): u.PostMessageW(win(),0x200,0,lp(x,y)); time.sleep(.15)
u.SetPropW.argtypes=[w.HWND,w.LPCWSTR,ctypes.c_void_p]
def pos(x,y,bt=4):
    h=win(); u.SetPropW(h,'fx',x); u.SetPropW(h,'fy',y); u.SetPropW(h,'fb',bt); u.PostMessageW(h,0x200,bt&3,lp(x,y))
def clicar(x,y,dir=False):
    a,b,k=(0x204,0x205,2) if dir else (0x201,0x202,1); h=win()
    pos(x,y); time.sleep(.2); pos(x,y,4|k); u.PostMessageW(h,a,k,lp(x,y)); time.sleep(.12); pos(x,y); u.PostMessageW(h,b,0,lp(x,y)); time.sleep(.3)
def pairar(x,y,n,esc=1): pos(x,y); time.sleep(.6); foto(n,esc)
def focar():
    h=win(); pos(640,600); u.PostMessageW(h,6,1,0); u.PostMessageW(h,7,0,0); time.sleep(.3)
def tecla(vk):
    h=win(); s=u.MapVirtualKeyW(vk,0); u.PostMessageW(h,0x100,vk,1|(s<<16)); time.sleep(.1); u.PostMessageW(h,0x101,vk,1|(s<<16)|(3<<30)); time.sleep(.25)
def texto(t):
    for c in t: u.PostMessageW(win(),0x102,ord(c),1); time.sleep(.04)
def abrir(pasta='C:/Users/david/AppData/Local/Temp/claude/s/104769847583/scratchpad/cliente',args=('connect','/u127.127.127.127','/p44406')):
    s=SI(); s.cb=ctypes.sizeof(s); s.d='WinSta0\\mapateste'; p=PI()
    ok=k32.CreateProcessW(None,ctypes.create_unicode_buffer(f'"{pasta}/Main.exe" '.replace('/',chr(92))+' '.join(args)),None,None,False,0,None,pasta.replace('/','\\'),ctypes.byref(s),ctypes.byref(p)); print('abriu',ok,p.pid); open(N+'pid','w').write(str(p.pid))
def fechar(): subprocess.run(['taskkill','/f','/pid',open(N+'pid').read()],capture_output=True)
if __name__=='__main__':
    exec(sys.stdin.read())
