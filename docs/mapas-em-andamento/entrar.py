import os
LOG=os.environ['APPDATA']+'/MuMain/fenrir-mapas/MuError.log'
def esperar(txt,maximo):
    f=time.time()+maximo
    while time.time()<f:
        if open(LOG,'rb').read()[ini:].count(txt.encode()): return True
        time.sleep(.2)
    print('nao veio',txt)
fechar(); time.sleep(.5); ini=os.path.getsize(LOG); abrir()
if os.path.getsize(LOG)<ini: ini=0
while not win(): time.sleep(.3)
subprocess.Popen([N+'venv/Scripts/python.exe',N+'anexar.py'],stdout=open('frida.log','w'),stderr=subprocess.STDOUT)
if os.path.getsize(LOG)<ini: ini=0
esperar('Success Receive Server List',40); time.sleep(1.5)
exec(open('login.py').read())
