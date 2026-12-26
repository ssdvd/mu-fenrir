// Modo "itens": um personagem segue passos e mostra os itens que caem perto dele, um JSON por linha. Usado por testes/testar_fases_jogo.py.
// Passos: dizer:<texto>  largar:<casa>  falar:<número do NPC>:<tipo da janela, 3 é a Chaos Machine>  por:<casa do inventário>:<casa da máquina>
//         pegar:<grupo-número> (os que caíram perto; o servidor só entrega a até 3 casas)
//         misturar:<número da receita>  fechar  kanturu (pede para entrar no evento)  esperar:<milissegundos>
using System.Collections.Concurrent;
using System.Net;
using System.Numerics;
using System.Text.Json;
using MUnique.OpenMU.Network.Packets;
using MUnique.OpenMU.Network.Packets.ClientToServer;

sealed partial class Bot
{
    private readonly ConcurrentDictionary<int, ushort> _porTipo = new();
    private readonly ConcurrentDictionary<ushort, string> _noChao = new();
    private bool _mostrarItens;
    private ItemStorageKind _deposito;

    public async Task ItensAsync(IPAddress ip, int porta, string[] passos)
    {
        _mostrarItens = true;
        using var prazo = new CancellationTokenSource(TimeSpan.FromSeconds(60));
        await EntrarAsync(ip, porta, prazo.Token);
        if (!NoJogo)
        {
            throw new InvalidOperationException(Falha);
        }

        await Task.Delay(1500);
        foreach (var passo in passos)
        {
            var p = passo.Split(':', 2);
            var n = p[0] is "dizer" or "pegar" || p.Length < 2 ? [] : p[1].Split(':').Select(int.Parse).ToArray();
            switch (p[0])
            {
                case "dizer": await _conexao!.SendPublicChatMessageAsync(personagem!, p[1]); break;
                case "largar": await _conexao!.SendDropItemRequestAsync(_x, _y, (byte)n[0]); break;
                case "pegar":
                    foreach (var id in _noChao.Where(i => i.Value == p[1]).Select(i => i.Key))
                    {
                        await _conexao!.SendPickupItemRequestAsync(id);
                        await Task.Delay(300);
                    }

                    break;
                case "falar":
                    _deposito = (ItemStorageKind)n[1];
                    await _conexao!.SendTalkToNpcRequestAsync(_porTipo[n[0]]);
                    await Task.Delay(700); // a janela abre meio segundo depois do clique
                    break;
                case "por": await _conexao!.SendItemMoveRequestExtendedAsync(ItemStorageKind.Inventory, (byte)n[0], _deposito, (byte)n[1]); break;
                case "misturar": await _conexao!.SendChaosMachineMixRequestAsync((ChaosMachineMixRequest.ChaosMachineMixType)n[0], 0); break;
                case "kanturu": await _conexao!.SendKanturuEnterRequestAsync(); break;
                case "fechar": await _conexao!.SendCraftingDialogCloseRequestAsync(); break;
                case "esperar": await Task.Delay(n[0]); break;
                default: throw new ArgumentException(passo);
            }

            await Task.Delay(300);
        }
    }

    private void VerItens(byte[] p, byte codigo, bool longo)
    {
        switch (codigo)
        {
            case 0x13 when longo: // NPCs e monstros na tela
                for (int i = 0, pos = 5; i < p[4] && pos + 10 <= p.Length; i++, pos += 10 + p[pos + 9])
                {
                    _porTipo[((p[pos + 2] & 0x7F) << 8) | p[pos + 3]] = (ushort)(((p[pos] & 0x7F) << 8) | p[pos + 1]);
                }

                break;
            case 0x20 when longo: // caíram itens
                for (int i = 0, pos = 5; i < p[4] && pos + 9 <= p.Length; i++)
                {
                    var novo = (p[pos] & 0x80) != 0;
                    var d = p.AsSpan(pos + 4);
                    int Tem(int bandeira) => (p[pos + 8] & bandeira) != 0 ? 1 : 0;
                    var excelentes = Tem(0x08) == 1 ? BitOperations.PopCount((uint)(d[5 + Tem(0x01)] & 0x3F)) : 0;
                    if (novo)
                    {
                        _noChao[(ushort)(((p[pos] & 0x7F) << 8) | p[pos + 1])] = $"{d[0] >> 4}-{((d[0] & 0xF) << 8) | d[1]}";
                        Console.WriteLine(JsonSerializer.Serialize(new { item = $"{d[0] >> 4}-{((d[0] & 0xF) << 8) | d[1]}", nivel = d[2], excelentes, ancient = Tem(0x10) == 1, socket = Tem(0x80) == 1 }));
                    }

                    var tamanho = 5 + Tem(0x01) + Tem(0x08) + Tem(0x10) + Tem(0x20);
                    pos += 4 + tamanho + (Tem(0x80) == 1 ? 1 + (d[tamanho] & 0xF) : 0);
                }

                break;
            case 0x17 when (((p[3] & 0x7F) << 8) | p[4]) == _id: Console.WriteLine("morreu"); break;
            case 0x1C when !longo && p.Length > 8 && p[3] != 0: Console.WriteLine($"mapa: {(p[5] << 8) | p[6]}"); break;
            case 0x2F: Console.WriteLine("zen"); break;
            case 0x86: Console.WriteLine($"mistura: {p[3]}"); break;
        }
    }
}
