// Só para teste: o cliente aberto na área isolada lê a posição do mouse e o foco que o jogo.py define, não os do David.
const u = Process.getModuleByName('user32.dll');
const f = (n, r, a) => new NativeFunction(u.getExportByName(n), r, a);
const getProp = f('GetPropW', 'pointer', ['pointer', 'pointer']);
const toScreen = f('ClientToScreen', 'int', ['pointer', 'pointer']);
const nx = Memory.allocUtf16String('fx'), ny = Memory.allocUtf16String('fy'), nb = Memory.allocUtf16String('fb');
let h = ptr(0);
Interceptor.attach(u.getExportByName('GetCursorPos'), {
  onEnter(a) { this.p = a[0]; },
  onLeave(r) {
    if (h.isNull()) return;
    this.p.writeS32(getProp(h, nx).toInt32()); this.p.add(4).writeS32(getProp(h, ny).toInt32());
    toScreen(h, this.p); r.replace(ptr(1));
  }
});
['GetForegroundWindow', 'GetFocus', 'GetActiveWindow', 'WindowFromPoint'].forEach(n => Interceptor.attach(u.getExportByName(n), { onLeave(r) { if (!h.isNull()) r.replace(h); } }));
['GetAsyncKeyState', 'GetKeyState'].forEach(n => Interceptor.attach(u.getExportByName(n), {
  onEnter(a) { this.k = a[0].toInt32(); },
  onLeave(r) { if (h.isNull()) return; const b = getProp(h, nb).toInt32(); if (this.k === 1) r.replace(ptr(b & 1 ? 0x8000 : 0)); if (this.k === 2) r.replace(ptr(b & 2 ? 0x8000 : 0)); }
}));
Interceptor.attach(u.getExportByName('DispatchMessageW'), {
  onEnter(a) { const w = a[0].readPointer(); if (h.isNull() && !getProp(w, nb).isNull()) { h = w; send('janela ' + w); } }
});
send('pronto');
Interceptor.replace(u.getExportByName('TrackMouseEvent'), new NativeCallback(() => 1, 'int', ['pointer']));
