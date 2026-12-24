// Modo "party": os personagens entram juntos, o primeiro chama os outros para a party e mata os monstros, e só o último pega o Zen.
// Uso: carga <ip> <porta> party <senha> <segundos> <personagem>...   (conta com o mesmo nome do personagem; "solo:" antes do nome = sem party)
// Mostra um JSON com o tamanho da party, o Zen que caiu, o que foi pego do chão e em quantas vezes.
using System.Collections.Concurrent;
using System.Net;
using System.Text;
using System.Text.Json;
using MUnique.OpenMU.Network.Packets.ClientToServer;

sealed partial class Bot
{
    private readonly ConcurrentDictionary<ushort, (byte X, byte Y)> _lugares = new();
    private readonly ConcurrentDictionary<ushort, (byte X, byte Y, uint Zen)> _zenNoChao = new();
    private readonly ConcurrentDictionary<string, ushort> _vistos = new(); // o número de cada personagem na tela deste
    private bool _party;
    private int _membros, _vezes;
    private long _caiu, _pego;

    public static async Task PartyAsync(IPAddress ip, int porta, string senha, int segundos, string[] nomes)
    {
        var solo = nomes[0].StartsWith("solo:");
        var bots = nomes.Select(n => n.Replace("solo:", "")).Select(n => new Bot(0, n, senha, n) { _party = true }).ToArray();
        using var prazo = new CancellationTokenSource(TimeSpan.FromSeconds(segundos + 60));
        foreach (var bot in bots)
        {
            await bot.EntrarAsync(ip, porta, prazo.Token);
        }

        await Task.Delay(2000);
        var (forte, pega) = (bots[0], bots[^1]);
        foreach (var outro in solo ? [] : bots[1..])
        {
            await forte._conexao!.SendPartyInviteRequestAsync(forte._vistos[outro._nome]);
            await Task.Delay(1000);
        }

        var fim = Environment.TickCount64 + (segundos * 1000L);
        while (Environment.TickCount64 < fim && bots.All(b => b.NoJogo && !b._morto))
        {
            // Só bate em quem está ao alcance de quem pega: o Zen cai onde o monstro morre e só se pega a 3 casas.
            foreach (var (id, l) in forte._lugares.Where(m => forte._monstros.ContainsKey(m.Key) && pega.Perto(m.Value.X, m.Value.Y)).Take(3))
            {
                await forte._conexao!.SendHitRequestAsync(id, 120, 0);
            }

            foreach (var (id, _) in pega._zenNoChao.Where(z => pega.Perto(z.Value.X, z.Value.Y)))
            {
                await pega._conexao!.SendPickupItemRequestAsync(id);
            }

            await Task.Delay(300);
        }

        Console.WriteLine(JsonSerializer.Serialize(new
        {
            membros = forte._membros, caiu = pega._caiu, pego = pega._pego, vezes = pega._vezes,
            falhas = bots.Select(b => b.Falha ?? (b._morto ? "morreu" : null)).ToArray(),
        }));
        foreach (var bot in bots)
        {
            await bot.SairAsync();
        }
    }

    private bool Perto(byte x, byte y) => Math.Abs(x - _x) <= 2 && Math.Abs(y - _y) <= 2;

    private async Task VerPartyAsync(byte[] p, byte codigo, byte sub, bool longo)
    {
        switch (codigo)
        {
            case 0x12 when longo && p.Length >= 26:
                _vistos[Encoding.ASCII.GetString(p, 16, 10).TrimEnd('\0')] = (ushort)(BitConverter.ToUInt16(p, 4) & 0x7FFF);
                break;
            case 0x13 when longo:
                for (int i = 0, pos = 5; i < p[4] && pos + 10 <= p.Length; i++, pos += 10 + p[pos + 9])
                {
                    _lugares[(ushort)(((p[pos] & 0x7F) << 8) | p[pos + 1])] = (p[pos + 4], p[pos + 5]);
                }

                break;
            case 0xD4 when p.Length > 9: _lugares[(ushort)(((p[3] & 0x7F) << 8) | p[4])] = (p[7], p[8]); break;
            case 0x15 when p.Length >= 7: _lugares[(ushort)(((p[3] & 0x7F) << 8) | p[4])] = (p[5], p[6]); break;
            case 0x40: await _conexao!.SendPartyInviteResponseAsync(true, (ushort)(((p[3] & 0x7F) << 8) | p[4])); break;
            case 0x42 when sub == 0x01: _membros = p[4]; break;
            case 0x2F:
                var zen = BitConverter.ToUInt32(p, 8);
                _zenNoChao[BitConverter.ToUInt16(p, 4)] = (p[6], p[7], zen);
                Interlocked.Add(ref _caiu, zen);
                break;
            case 0x21 when longo: // saiu do chão: o que estava longe venceu, o que estava perto foi pego
                for (int i = 0, pos = 5; i < p[4] && pos + 2 <= p.Length; i++, pos += 2)
                {
                    if (_zenNoChao.TryRemove((ushort)(((p[pos] & 0x7F) << 8) | p[pos + 1]), out var z) && Perto(z.X, z.Y))
                    {
                        Interlocked.Add(ref _pego, z.Zen);
                        Interlocked.Increment(ref _vezes);
                    }
                }

                break;
        }
    }
}
