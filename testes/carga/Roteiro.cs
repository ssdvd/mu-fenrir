// Modo "roteiro": um personagem segue passos escritos na linha de comando e mostra o que o servidor respondeu, um evento por linha.
// Uso: carga <ip> <porta> roteiro <conta> <senha> <personagem> <passo>...
// LENTIDAO=4 no ambiente multiplica as pausas entre os passos, para máquina ocupada.
// Passos: falar:<tipo do NPC>  fechar  comprar:<casa da loja>  vender:<casa>  mover:<de>:<para>  guardar:<de>:<para>  retirar:<de>:<para>
//         cacar:<número do monstro>:<segundos> (bate em todos os desse tipo na tela)
//         largar:<casa> (joga no chão, sem sair do lugar; caixa abre)
//         usar:<casa da joia>:<casa do item>  diz:<texto ou comando>  helper:ligar|desligar  maquina:<casa da mochila>:<casa da máquina do caos>  devolver:<casa da máquina>:<casa da mochila>  combinar:<número>
//         medir:<número do monstro>:<segundos>:<x>:<y> (só bate nos que estão a 4 casas ou mais desse ponto, e mostra onde cada um
//         morreu, onde caiu o que ele deixou e onde e quando renasceu)
//         desafiar:<personagem>  aceitar:<personagem>  recusar:<personagem>  bater:<personagem>:<segundos>  teleporte:<número na lista>  onde (mostra o lugar)
//         combo:<personagem>:<habilidade>:<habilidade>:<habilidade>:<vezes>  (em bater e combo, #<número> no lugar do personagem é o monstro mais perto)
//         aguardar:<número> (até chegar esse aviso de duelo: 1 resposta, 3 encerrado, 7 começou, 12 acabou)
//         portal:<número>  magia:<número> (em si mesmo)  trocar:<personagem>[:novo] (volta à seleção e entra com ele)  icones (os efeitos na tela)
//         contas (golpes por tipo e itens que caíram)
//         sim  sim3 (três de uma vez)  andar:<direção>  esperar:<segundos>  entrar (botão da janela do Jerint)
using System.Collections.Concurrent;
using System.Net;
using System.Text;
using MUnique.OpenMU.Network.Packets;
using MUnique.OpenMU.Network.Packets.ClientToServer;

sealed partial class Bot
{
    private readonly ConcurrentDictionary<int, ushort> _npcs = new();
    private readonly ConcurrentDictionary<ushort, int> _tipos = new();
    private readonly ConcurrentDictionary<ushort, (byte X, byte Y, long Chegada)> _casas = new();
    private readonly ConcurrentDictionary<int, bool> _duelo = new(); // avisos de duelo que já chegaram
    private readonly StringBuilder _tela = new(); // a janela pronta (JanelaPronta.cs) que está chegando
    private bool _roteiro, _medir, _naTela;
    private TaskCompletionSource _voltou = new();

    private static async Task AteAsync(Func<bool> pronto, int segundos, string oque)
    {
        for (var ate = Environment.TickCount64 + (1000 * segundos); !pronto(); await Task.Delay(100))
        {
            if (Environment.TickCount64 > ate)
            {
                throw new TimeoutException(oque);
            }
        }
    }

    public async Task RoteiroAsync(IPAddress ip, int porta, string[] passos)
    {
        _roteiro = true;
        _party = passos.Any(p => p.Split(':')[0] is "convidar" or "desafiar" or "aceitar" or "recusar" or "bater" or "combo"); // só assim guarda quem está na tela
        using var prazo = new CancellationTokenSource(TimeSpan.FromSeconds(60));
        await EntrarAsync(ip, porta, prazo.Token);
        if (!NoJogo)
        {
            throw new InvalidOperationException(Falha);
        }

        var lentidao = int.Parse(Environment.GetEnvironmentVariable("LENTIDAO") ?? "1");
        Task Pausa(int ms) => Task.Delay(ms * lentidao);
        await Pausa(1500);
        foreach (var passo in passos)
        {
            Console.WriteLine("> " + passo);
            var p = passo.Split(':');
            byte N(int i) => byte.Parse(p[i]);
            var c = _conexao!;
            for (var i = 0; p[0] == "falar" && i < 100 && !_npcs.ContainsKey(int.Parse(p[1])); i++)
            {
                await Task.Delay(200); // o NPC ainda não apareceu na tela
            }

            switch (p[0])
            {
                case "falar" when !_npcs.TryGetValue(int.Parse(p[1]), out _):
                    Console.WriteLine("npc fora da tela");
                    break;
                case "falar":
                    await c.SendTalkToNpcRequestAsync(_npcs[int.Parse(p[1])]);
                    await Pausa(700); // a loja abre meio segundo depois do clique
                    break;
                case "fechar": await c.SendCloseNpcRequestAsync(); break;
                case "comprar": await c.SendBuyItemFromNpcRequestAsync(N(1)); break;
                case "vender": await c.SendSellItemToNpcRequestAsync(N(1)); break;
                case "mover": await c.SendItemMoveRequestExtendedAsync(ItemStorageKind.Inventory, N(1), ItemStorageKind.Inventory, N(2)); break;
                case "guardar": await c.SendItemMoveRequestExtendedAsync(ItemStorageKind.Inventory, N(1), ItemStorageKind.Vault, N(2)); break;
                case "retirar": await c.SendItemMoveRequestExtendedAsync(ItemStorageKind.Vault, N(1), ItemStorageKind.Inventory, N(2)); break;
                case "largar": await c.SendDropItemRequestAsync(_x, _y, N(1)); break;
                case "diz": await c.SendPublicChatMessageAsync(personagem!, passo[4..]); await Pausa(700); break;
                case "usar": await c.SendConsumeItemRequestAsync(N(1), N(2), ConsumeItemRequest.FruitUsage.AddPoints); break; // joia na casa 1, item na casa 2
                case "combinar": await c.SendChaosMachineMixRequestAsync((ChaosMachineMixRequest.ChaosMachineMixType)N(1), 0); await Pausa(700); break;
                case "devolver": await c.SendItemMoveRequestExtendedAsync(ItemStorageKind.ChaosMachine, N(1), ItemStorageKind.Inventory, N(2)); break;
                case "helper": await c.SendMuHelperStatusChangeRequestAsync(p[1] != "ligar"); break;
                case "maquina": await c.SendItemMoveRequestExtendedAsync(ItemStorageKind.Inventory, N(1), ItemStorageKind.ChaosMachine, N(2)); break;
                case "sim": await c.SendLeoHelperItemRequestAsync(); break;
                case "sim3": await Task.WhenAll(Enumerable.Range(0, 3).Select(_ => c.SendLeoHelperItemRequestAsync().AsTask())); break;
                case "medir":
                    _medir = true;
                    bool Longe(ushort id) => _casas.TryGetValue(id, out var l) && Environment.TickCount64 > l.Chegada && Math.Max(Math.Abs(l.X - N(3)), Math.Abs(l.Y - N(4))) >= 4;
                    for (var ate = Environment.TickCount64 + (1000 * N(2)); NoJogo && Environment.TickCount64 < ate;)
                    {
                        foreach (var id in _monstros.Keys.Where(id => _tipos.GetValueOrDefault(id, -1) == N(1) && Longe(id)))
                        {
                            await c.SendHitRequestAsync(id, 120, 0);
                        }

                        await Task.Delay(250);
                    }

                    break;
                case "cacar":
                    for (var ate = Environment.TickCount64 + (1000 * N(2)); NoJogo && Environment.TickCount64 < ate;)
                    {
                        foreach (var id in _monstros.Keys.Where(id => _tipos.GetValueOrDefault(id, -1) == int.Parse(p[1])))
                        {
                            await c.SendHitRequestAsync(id, 120, 0);
                        }

                        await Task.Delay(250);
                    }

                    break;
                case "entrar": await c.SendEnterEmpireGuardianEventAsync(1); break;
                case "andar": await AndarAsync(N(1)); await Pausa(1500); break;
                case "convidar": await c.SendPartyInviteRequestAsync(_vistos[p[1]]); break;
                case "aguardar": await AteAsync(() => _duelo.ContainsKey(N(1)), 100, passo); break;
                case "desafiar":
                    await AteAsync(() => _vistos.ContainsKey(p[1]), 30, passo);
                    await c.SendDuelStartRequestAsync(_vistos[p[1]], p[1]);
                    break;
                case "aceitar" or "recusar": // espera o pedido chegar
                    await AteAsync(() => _duelo.ContainsKey(2), 60, passo);
                    await c.SendDuelStartResponseAsync(p[0] == "aceitar", System.Buffers.Binary.BinaryPrimitives.ReverseEndianness(_vistos[p[1]]), p[1]); // como o cliente real, 0.11
                    break;
                case "bater": // no outro personagem, enquanto o tempo não acaba
                    for (var ate = Environment.TickCount64 + (1000 * N(2)); NoJogo && Environment.TickCount64 < ate;)
                    {
                        if (Alvo(p[1]) is { } alvo)
                        {
                            await c.SendHitRequestAsync(alvo, 120, 0);
                        }

                        await Task.Delay(250);
                    }

                    break;
                case "combo": // três habilidades seguidas no outro personagem, tantas vezes; as de área vão no pedido delas
                    await AteAsync(() => Alvo(p[1]) is not null, 30, passo);
                    for (var vez = 0; NoJogo && vez < N(5); vez++)
                    {
                        foreach (var habilidade in p[2..5].Select(ushort.Parse))
                        {
                            await (habilidade is 41 or 42 or 232 or (>= 330 and <= 333) or 337
                                ? c.SendAreaSkillAsync(habilidade, _x, _y, 0, Alvo(p[1])!.Value, (byte)vez)
                                : c.SendTargetedSkillAsync(habilidade, Alvo(p[1])!.Value));
                            await Task.Delay(700); // as três cabem nos 3 segundos do combo
                        }

                        await Pausa(1500);
                    }

                    break;
                case "teleporte": await c.SendWarpCommandRequestAsync(0, N(1)); break; // da lista do M
                case "portal": await c.SendEnterGateRequestAsync(ushort.Parse(p[1]), 0, 0); break;
                case "magia": await c.SendTargetedSkillAsync(ushort.Parse(p[1]), _id); break;
                case "icones": MostrarIcones(); break;
                case "barras": // o que a vida e a mana mostraram na tela por tantos segundos
                    _barras.Clear();
                    await c.SendPublicChatMessageAsync(personagem!, $"/espia gastar {p[2]}");
                    await Pausa(1000 * N(1));
                    Console.WriteLine($"barras: {string.Join(' ', _barras)}");
                    break;
                case "contas": Console.WriteLine($"contas: itens {_caidos} golpes {string.Join(' ', _golpes.Select(g => $"{g.Key}={g.Value}"))}"); break;
                case "trocar":
                    _voltou = new(TaskCreationOptions.RunContinuationsAsynchronously);
                    await c.SendLogOutAsync(LogOutType.BackToCharacterSelection);
                    await _voltou.Task.WaitAsync(TimeSpan.FromSeconds(20));
                    _icones.Clear();
                    await c.SendRequestCharacterListAsync(0);
                    await Pausa(1000);
                    if (p.Length > 2) // ":novo" cria o personagem antes
                    {
                        await c.SendCreateCharacterAsync(p[1], CharacterClassNumber.DarkKnight);
                        await Pausa(2000);
                    }

                    await c.SendSelectCharacterAsync(p[1]);
                    await Pausa(1500);
                    break;
                case "onde": Console.WriteLine($"lugar: {_x} {_y}"); break;
                case "esperar": await Pausa(1000 * N(1)); break;
                default: throw new ArgumentException(passo);
            }

            await Pausa(300);
        }
    }

    private ushort? Alvo(string quem) => quem[0] != '#' ? (_vistos.TryGetValue(quem, out var id) ? id : null)
        : _tipos.Where(t => t.Value == int.Parse(quem[1..])).Select(t => (ushort?)t.Key)
            .MinBy(t => Math.Max(Math.Abs(_casas[t!.Value].X - _x), Math.Abs(_casas[t!.Value].Y - _y)));

    private void Medida(string que, int id, byte x, byte y)
    {
        if (_medir)
        {
            Console.WriteLine($"{que}: {Environment.TickCount64} {id} {x} {y}");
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
                    _casas[id] = (p[pos + 4], p[pos + 5], 0);
                    Medida("nasceu", id, p[pos + 4], p[pos + 5]);
                }

                break;
            case 0xD4 when p.Length >= 9: // andou: a casa de chegada, e quando ele com certeza já está nela (no servidor ele vai casa por casa)
                _casas[(ushort)(((p[3] & 0x7F) << 8) | p[4])] =
                    (p[7], p[8], Environment.TickCount64 + 500 + (800 * Math.Max(Math.Abs(p[7] - p[5]), Math.Abs(p[8] - p[6]))));
                break;
            case 0x17 when _medir && _casas.TryGetValue((ushort)(((p[3] & 0x7F) << 8) | p[4]), out var aqui):
                Medida("morto", ((p[3] & 0x7F) << 8) | p[4], aqui.X, aqui.Y);
                break;
            case 0x2F: Medida("caiu", 0, p[6], p[7]); break; // Zen
            case 0x20 when _medir && longo && p[4] > 0: Medida("caiu", 1, p[7], p[8]); break; // item
            case 0x01: Console.WriteLine("fala: " + Encoding.UTF8.GetString(p, 5, p.Length - 5).Trim('\0')); break;
            case 0x17 when (((p[3] & 0x7F) << 8) | p[4]) == _id:
                Console.WriteLine("morreu");
                var autor = (ushort)(((p[7] & 0x7F) << 8) | p[8]);
                Console.WriteLine(_tipos.TryGetValue(autor, out var monstro) ? $"por monstro {monstro}" : $"por jogador {_vistos.FirstOrDefault(v => v.Value == autor).Key}");
                break;
            case 0x19 when p.Length >= 9 && (((p[5] & 0x7F) << 8) | p[6]) == _id: Console.WriteLine($"usei: {(p[3] << 8) | p[4]}"); break; // 59 é o combo
            case 0x30: Console.WriteLine($"abriu: {p[3]}"); break;
            case 0xF7: Console.WriteLine($"guardião: {sub}"); break;
            case 0xF3 when sub == 0x40: Console.WriteLine($"janela: {p[4]} {p[5]}"); break;
            case 0x16 when p.Length >= 14: // monstro morto: tipo dele e XP ganha
                Console.WriteLine($"xp: {_tipos.GetValueOrDefault((ushort)(p[12] | ((p[13] & 0x7F) << 8)), -1)} {BitConverter.ToUInt32(p, 4)}");
                break;
            case 0xAA:
                _duelo[sub] = true;
                Console.WriteLine($"duelo: {sub} {Convert.ToHexString(p, 4, p.Length - 4)}");
                break;
            case 0x46 when p[1] > 4 && !longo: Console.WriteLine("terreno: " + Convert.ToHexString(p)); break;
            case 0xBD when sub == 0x09: Console.WriteLine($"soma: {p[4]}"); break; // o que a janela da máquina do caos soma à chance
            case 0x82 when p[1] == 9 && p[3] == 17: Console.WriteLine($"tela: vip {p[4]} poção {p[5]} helper {p[6] | (p[7] << 8)} de {p[8]}"); break; // NaTela.cs
            case 0x32: Console.WriteLine(p[3] == 0xFF ? "compra: recusada" : $"compra: casa {p[3]}"); break;
            case 0x33: Console.WriteLine($"venda: {p[3]}"); break;
            case 0x20: Console.WriteLine("chão: " + Convert.ToHexString(p)); break;
            case 0x23: Console.WriteLine($"largou: {p[3]}"); break;
            case 0xF5 when longo && sub == 0x01: // lista de comandos; a marcada com @eventos é uma janela pronta, e a verdadeira vem logo depois
                string Campo(int inicio, int tamanho) => Encoding.UTF8.GetString(p, inicio, tamanho).Split('\0')[0];
                _naTela = p[5] == 0 ? Campo(9, 32) == "@eventos" : _naTela;
                if (_naTela)
                {
                    _tela.Append(Campo(89, 256));
                }

                if (p[5] + 1 == p[6] && _tela.Length > 0)
                {
                    Console.WriteLine(_naTela ? $"janela pronta: {_tela}" : $"lista depois da janela: {p[6]}");
                    _ = _naTela ? null : _tela.Clear();
                }

                break;
            case 0x2A: Console.WriteLine($"quantidade: casa {p[3]} = {p[4]}"); break;
            case 0xF1 when sub == 0x02:
                Console.WriteLine($"saída: {p[4]}");
                _voltou.TrySetResult();
                break;
        }
    }
}
