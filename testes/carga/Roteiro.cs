// Modo "roteiro": um personagem segue passos escritos na linha de comando e mostra o que o servidor respondeu, um evento por linha.
// Uso: carga <ip> <porta> roteiro <conta> <senha> <personagem> <passo>...
// Passos: falar:<tipo do NPC>  fechar  comprar:<casa da loja>  vender:<casa>  mover:<de>:<para>  guardar:<de>:<para>  retirar:<de>:<para>
//         cacar:<número do monstro>:<segundos> (bate em todos os desse tipo na tela)  sim  sim3 (três de uma vez)  andar:<direção>  esperar:<segundos>
using System.Collections.Concurrent;
using System.Net;
using System.Text;
using MUnique.OpenMU.Network.Packets;
using MUnique.OpenMU.Network.Packets.ClientToServer;

sealed partial class Bot
{
    private readonly ConcurrentDictionary<int, ushort> _npcs = new();
    private readonly ConcurrentDictionary<ushort, int> _tipos = new();
    private bool _roteiro;

    public async Task RoteiroAsync(IPAddress ip, int porta, string[] passos)
    {
        _roteiro = true;
        using var prazo = new CancellationTokenSource(TimeSpan.FromSeconds(60));
        await EntrarAsync(ip, porta, prazo.Token);
        if (!NoJogo)
        {
            throw new InvalidOperationException(Falha);
        }

        await Task.Delay(1500);
        foreach (var passo in passos)
        {
            Console.WriteLine("> " + passo);
            var p = passo.Split(':');
            byte N(int i) => byte.Parse(p[i]);
            var c = _conexao!;
            switch (p[0])
            {
                case "falar" when !_npcs.TryGetValue(int.Parse(p[1]), out _):
                    Console.WriteLine("npc fora da tela");
                    break;
                case "falar":
                    await c.SendTalkToNpcRequestAsync(_npcs[int.Parse(p[1])]);
                    await Task.Delay(700); // a loja abre meio segundo depois do clique
                    break;
                case "fechar": await c.SendCloseNpcRequestAsync(); break;
                case "comprar": await c.SendBuyItemFromNpcRequestAsync(N(1)); break;
                case "vender": await c.SendSellItemToNpcRequestAsync(N(1)); break;
                case "mover": await c.SendItemMoveRequestExtendedAsync(ItemStorageKind.Inventory, N(1), ItemStorageKind.Inventory, N(2)); break;
                case "guardar": await c.SendItemMoveRequestExtendedAsync(ItemStorageKind.Inventory, N(1), ItemStorageKind.Vault, N(2)); break;
                case "retirar": await c.SendItemMoveRequestExtendedAsync(ItemStorageKind.Vault, N(1), ItemStorageKind.Inventory, N(2)); break;
                case "sim": await c.SendLeoHelperItemRequestAsync(); break;
                case "sim3": await Task.WhenAll(Enumerable.Range(0, 3).Select(_ => c.SendLeoHelperItemRequestAsync().AsTask())); break;
                case "cacar":
                    for (var ate = Environment.TickCount64 + (1000 * N(2)); NoJogo && Environment.TickCount64 < ate;)
                    {
                        foreach (var id in _monstros.Keys.Where(id => _tipos.GetValueOrDefault(id, -1) == N(1)))
                        {
                            await c.SendHitRequestAsync(id, 120, 0);
                        }

                        await Task.Delay(250);
                    }

                    break;
                case "andar": await AndarAsync(N(1)); await Task.Delay(1500); break;
                case "esperar": await Task.Delay(1000 * N(1)); break;
                default: throw new ArgumentException(passo);
            }

            await Task.Delay(300);
        }
    }

    private void Contar(byte[] p, byte codigo, byte sub, bool longo)
    {
        switch (codigo)
        {
            case 0x13 when longo:
                for (int i = 0, pos = 5; i < p[4] && pos + 10 <= p.Length; i++, pos += 10 + p[pos + 9])
                {
                    var id = (ushort)(((p[pos] & 0x7F) << 8) | p[pos + 1]);
                    var tipo = ((p[pos + 2] & 0x7F) << 8) | p[pos + 3];
                    _npcs[tipo] = id;
                    _tipos[id] = tipo;
                }

                break;
            case 0x01: Console.WriteLine("fala: " + Encoding.UTF8.GetString(p, 5, p.Length - 5).Trim('\0')); break;
            case 0xF3 when sub == 0x40: Console.WriteLine($"janela: {p[4]} {p[5]}"); break;
            case 0x16 when p.Length >= 14: // monstro morto: tipo dele e XP ganha
                Console.WriteLine($"xp: {_tipos.GetValueOrDefault((ushort)(p[12] | ((p[13] & 0x7F) << 8)), -1)} {BitConverter.ToUInt32(p, 4)}");
                break;
            case 0x32: Console.WriteLine(p[3] == 0xFF ? "compra: recusada" : $"compra: casa {p[3]}"); break;
            case 0x33: Console.WriteLine($"venda: {p[3]}"); break;
            case 0x2A: Console.WriteLine($"quantidade: casa {p[3]} = {p[4]}"); break;
            case 0xF1 when sub == 0x02: Console.WriteLine($"saída: {p[4]}"); break;
        }
    }
}
