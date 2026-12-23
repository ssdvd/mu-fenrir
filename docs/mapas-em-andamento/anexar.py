import frida,time,sys
pid=int(open('pid').read()); s=frida.attach(pid); fim=[0]
s.on('detached',lambda *a:fim.__setitem__(0,1))
k=s.create_script(open('mouse.js',encoding='utf-8').read()); k.on('message',lambda m,d:print(m,flush=True)); k.load()
while not fim[0]: time.sleep(1)
