// Os ícones de efeito como o cliente os mostra (MuMain 1.51.0): o que liga, o que apaga e quanto tempo falta em cada um.
// O cliente refaz o personagem quando ele entra em um mapa (0x12 dele mesmo), quando se transforma (0x45) e quando renasce (F3 04):
// nessa hora apaga todos os ícones e liga de novo só os que vêm na lista do pacote, sem o tempo. O C1 07 liga, desliga e, no formato
// estendido, dá o tempo.
using System.Collections.Concurrent;

sealed partial class Bot
{
    private const int EfeitosNoPacote = 26 + 27; // cabeçalho do 0x12 e aparência estendida

    private readonly ConcurrentDictionary<byte, long> _icones = new(); // efeito e quando acaba; 0 = sem tempo na tela
    private readonly ConcurrentDictionary<int, int> _golpes = new(); // golpes deste personagem por tipo (2 = excelente, 3 = crítico)
    private readonly ConcurrentQueue<string> _barras = new(); // relógio (ms), vida e mana de cada aviso que o servidor mandou
    private int _caidos;

    private void MostrarIcones()
        => Console.WriteLine($"icones: {DateTimeOffset.UtcNow.ToUnixTimeSeconds()} " + string.Join(' ', _icones.OrderBy(i => i.Key)
            .Select(i => $"{i.Key}={(i.Value == 0 ? "?" : Math.Round((i.Value - Environment.TickCount64) / 1000.0))}")));

    private void VerIcones(byte[] p, byte codigo, byte sub, bool longo)
    {
        switch (codigo)
        {
            case 0x12 when longo && p.Length > EfeitosNoPacote && (BitConverter.ToUInt16(p, 4) & 0x7FFF) == _id:
                _icones.Clear();
                foreach (var efeito in p.Skip(EfeitosNoPacote + 1).Take(p[EfeitosNoPacote]))
                {
                    _icones[efeito] = 0;
                }

                Console.WriteLine($"apareceu: {p[EfeitosNoPacote]} efeitos no pacote");
                break;
            case 0x26 when sub == 0xFF && p.Length >= 24:
                _barras.Enqueue($"{Environment.TickCount64}={BitConverter.ToUInt32(p, 4)}={BitConverter.ToUInt32(p, 12)}");
                break;
            case 0xF3 when sub == 0x04:
                _icones.Clear();
                break;
            case 0x07 when p.Length >= 7 && (((p[4] & 0x7F) << 8) | p[5]) == _id:
                if (p[3] != 1)
                {
                    _icones.TryRemove(p[6], out _);
                }
                else if (p.Length >= 12)
                {
                    var segundos = BitConverter.ToUInt32(p, 7);
                    _icones[p[6]] = segundos == 0 ? 0 : Environment.TickCount64 + (segundos * 1000L);
                }
                else
                {
                    _icones.TryAdd(p[6], 0);
                }

                break;
            case 0x2D when p.Length >= 17 && p[8] == 0: // poções e outros consumíveis
                _icones[p[16]] = Environment.TickCount64 + (BitConverter.ToUInt32(p, 12) * 1000L);
                break;
            case 0x11 when p.Length >= 16 && _monstros.ContainsKey(BitConverter.ToUInt16(p, 4)):
                _golpes.AddOrUpdate(p[3] & 0xF, 1, (_, n) => n + 1);
                break;
            case 0x20 when longo && p.Length > 5 && p[4] > 0 && (p[5] & 0x80) != 0: // item que acabou de cair
                Interlocked.Add(ref _caidos, p[4]);
                break;
        }
    }
}
