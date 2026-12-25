// Bots de carga: cada um entra com uma conta (b0001...), anda, bate em monstros e às vezes conversa.
// Uso: carga <ip> <porta> <degraus, ex. 25,50,100> <segundos por degrau> [entradas por segundo]
// A latência é o tempo entre mandar uma mensagem no chat e recebê-la de volta do servidor.
using System.Buffers;
using System.Collections.Concurrent;
using System.Diagnostics;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging.Abstractions;
using MUnique.OpenMU.Network;
using MUnique.OpenMU.Network.Packets;
using MUnique.OpenMU.Network.Packets.ClientToServer;
using MUnique.OpenMU.Network.PlugIns;
using MUnique.OpenMU.Network.Xor;
using Pipelines.Sockets.Unofficial;

var ip = IPAddress.Parse(args[0]);
var porta = int.Parse(args[1]);
if (args[2] == "entrar")
{
    // Só tenta o login de uma conta e mostra a resposta: 1 = entrou, 0 = senha errada, 6 = versão errada.
    var unico = new Bot(0, args[3], args[4]);
    Console.WriteLine(await unico.SoLoginAsync(ip, porta));
    await unico.SairAsync();
    return;
}

if (args[2] == "comandos")
{
    // Mostra a lista de comandos que o servidor manda para um personagem (a da tecla J), um JSON por linha.
    // Cria o personagem se ele não existir. Os argumentos a mais são comandos para usar antes de sair.
    var unico = new Bot(0, args[3], args[4], args[5]);
    using var prazo = new CancellationTokenSource(TimeSpan.FromSeconds(60));
    await unico.EntrarAsync(ip, porta, prazo.Token);
    foreach (var c in await unico.ComandosAsync())
    {
        Console.WriteLine(c);
    }

    await unico.UsarAsync(args[6..]);
    await unico.SairAsync();
    return;
}

if (args[2] == "bau")
{
    // Obedece a ordens da entrada, uma por linha, imitando a janela do baú do cliente (ver Bot.OrdemAsync). Responde "pronto" a cada uma.
    var unico = new Bot(0, args[3], args[4], args[5]);
    using var prazo = new CancellationTokenSource(TimeSpan.FromMinutes(10));
    await unico.EntrarAsync(ip, porta, prazo.Token);
    Console.WriteLine(unico.NoJogo ? "pronto" : "falhou " + unico.Falha);
    while (unico.NoJogo && await Console.In.ReadLineAsync() is { } ordem)
    {
        await unico.OrdemAsync(ordem.Split(' '));
        Console.WriteLine("pronto");
    }

    await unico.SairAsync();
    return;
}

if (args[2] == "loja")
{
    // Usa a loja do jogo. Ações: saldo, comprar:pacote:opção:moeda, presente:pacote:moeda:personagem, usar:opção, bau, /comando.
    var unico = new Bot(0, args[3], args[4], args[5]);
    using var prazo = new CancellationTokenSource(TimeSpan.FromSeconds(80));
    await unico.EntrarAsync(ip, porta, prazo.Token);
    await unico.LojaAsync(args[6..]);
    await unico.SairAsync();
    return;
}

if (args[2] == "itens")
{
    var unico = new Bot(0, args[3], args[4], args[5]);
    await unico.ItensAsync(ip, porta, args[6..]);
    await unico.SairAsync();
    return;
}

if (args[2] == "efeitos")
{
    // Fica parado apanhando e mostra, um JSON por linha, os pacotes de magia e de efeito que o servidor manda sobre o personagem.
    // Lança em si a magia dada aos 3 e aos 9 segundos, para ver o tempo ser renovado. Argumentos: conta senha personagem magia segundos
    var unico = new Bot(0, args[3], args[4], args[5]);
    using var prazo = new CancellationTokenSource(TimeSpan.FromSeconds(60));
    await unico.EntrarAsync(ip, porta, prazo.Token);
    await unico.ApanharAsync(ushort.Parse(args[6]), int.Parse(args[7]));
    await unico.SairAsync();
    return;
}

if (args[2] == "roteiro")
{
    var unico = new Bot(0, args[3], args[4], args[5]);
    await unico.RoteiroAsync(ip, porta, args[6..]);
    await unico.SairAsync();
    return;
}

if (args[2] == "party")
{
    await Bot.PartyAsync(ip, porta, args[3], int.Parse(args[4]), args[5..]);
    return;
}

var degraus = args[2].Split(',').Select(int.Parse).ToArray();
var duracao = int.Parse(args[3]);
var ritmo = args.Length > 4 ? double.Parse(args[4]) : 5;

using var fim = new CancellationTokenSource();
var bots = new List<Bot>();
foreach (var alvo in degraus)
{
    var entradas = new List<Task>();
    while (bots.Count < alvo)
    {
        var bot = new Bot(bots.Count + 1);
        bots.Add(bot);
        entradas.Add(bot.EntrarAsync(ip, porta, fim.Token));
        await Task.Delay(TimeSpan.FromSeconds(1 / ritmo));
    }

    await Task.WhenAll(entradas);
    await Task.Delay(TimeSpan.FromSeconds(10)); // deixa assentar antes de medir
    Metricas.Zerar();
    var relogio = Stopwatch.StartNew();
    var inicio = DateTime.UtcNow;
    await Task.Delay(TimeSpan.FromSeconds(duracao));
    var s = relogio.Elapsed.TotalSeconds;
    var rtt = Metricas.Latencias.Order().ToArray();
    double P(double p) => rtt.Length == 0 ? -1 : Math.Round(rtt[(int)((rtt.Length - 1) * p)], 1);
    Console.WriteLine(JsonSerializer.Serialize(new
    {
        alvo,
        conectados = bots.Count(b => b.NoJogo),
        inicio = inicio.ToString("HH:mm:ss"),
        fim = DateTime.UtcNow.ToString("HH:mm:ss"),
        rtt_ms = new { p50 = P(.5), p95 = P(.95), p99 = P(.99), max = P(1), amostras = rtt.Length },
        chat_sem_resposta = Metricas.ChatPerdido,
        mortes = Metricas.Mortes,
        golpes_enviados_s = Math.Round(Metricas.GolpesEnviados / s),
        golpes_vistos_s = Math.Round(Metricas.GolpesVistos / s),
        passos_vistos_s = Math.Round(Metricas.PassosVistos / s),
        recebido_kbit_s_por_bot = Math.Round(Metricas.Bytes * 8 / 1000.0 / s / Math.Max(1, bots.Count(b => b.NoJogo)), 1),
        falhas = bots.Where(b => b.Falha is not null).GroupBy(b => b.Falha!).ToDictionary(g => g.Key, g => g.Count()),
    }));
}

fim.Cancel();
await Task.WhenAll(bots.Select(b => b.SairAsync()));

static class Metricas
{
    public static ConcurrentBag<double> Latencias = [];
    public static long GolpesEnviados, GolpesVistos, PassosVistos, Bytes, ChatPerdido, Mortes;

    public static void Zerar()
    {
        Latencias = [];
        GolpesEnviados = GolpesVistos = PassosVistos = Bytes = ChatPerdido = Mortes = 0;
    }
}

sealed partial class Bot(int numero, string? conta = null, string senha = "test0", string? personagem = null)
{
    // Deslocamento de cada direção, na ordem usada pelo pacote de movimento.
    private static readonly (int X, int Y)[] Direcoes = [(-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0)];
    private static readonly byte[] Versao = "20404"u8.ToArray();
    private static readonly byte[] Serial = Encoding.ASCII.GetBytes(Environment.GetEnvironmentVariable("SERIAL") ?? "k1Pk2jcET48mxL3b");

    private readonly string _nome = conta ?? $"b{numero:0000}";
    private readonly ConcurrentDictionary<ushort, byte> _monstros = new();
    private readonly TaskCompletionSource _saudacao = new(TaskCreationOptions.RunContinuationsAsynchronously);
    private readonly TaskCompletionSource<byte> _login = new(TaskCreationOptions.RunContinuationsAsynchronously);
    private readonly TaskCompletionSource _lista = new(TaskCreationOptions.RunContinuationsAsynchronously);
    private readonly TaskCompletionSource _mundo = new(TaskCreationOptions.RunContinuationsAsynchronously);
    private readonly TaskCompletionSource _comandos = new(TaskCreationOptions.RunContinuationsAsynchronously);
    private readonly List<string> _recebidos = [];
    private readonly List<(uint Indice, uint Sequencia, uint Opcao)> _guardados = [];
    private (byte Tipo, TaskCompletionSource Chegou) _resposta = (0, new());
    private Connection? _conexao;
    private ushort _id;
    private int _personagens;
    private byte _x, _y;
    private string? _chatEsperado;
    private long _chatEnviado;
    private volatile bool _morto;

    public bool NoJogo { get; private set; }

    public string? Falha { get; private set; }

    public async Task EntrarAsync(IPAddress ip, int porta, CancellationToken fim)
    {
        try
        {
            var socket = new Socket(ip.AddressFamily, SocketType.Stream, ProtocolType.Tcp) { NoDelay = true };
            await socket.ConnectAsync(ip, porta, fim);
            var transporte = SocketConnection.Create(socket);
            var cifra = new OpenSourceClientNetworkEncryptionFactoryPlugIn();
            _conexao = new Connection(
                transporte,
                cifra.CreateDecryptor(transporte.Input, DataDirection.ServerToClient),
                cifra.CreateEncryptor(transporte.Output, DataDirection.ClientToServer),
                NullLogger<Connection>.Instance);
            _conexao.PacketReceived += ReceberAsync;
            _conexao.Disconnected += () =>
            {
                if (!fim.IsCancellationRequested)
                {
                    Falha ??= "desconectado pelo servidor";
                }

                NoJogo = false;
                return ValueTask.CompletedTask;
            };
            _ = _conexao.BeginReceiveAsync();

            var prazo = TimeSpan.FromSeconds(30);
            await _saudacao.Task.WaitAsync(prazo, fim);
            await _conexao.SendLoginLongPasswordAsync(Cifrar(_nome), Cifrar(senha, 20), (uint)Environment.TickCount, Versao, Serial);
            var resultado = await _login.Task.WaitAsync(prazo, fim);
            if (resultado != 1)
            {
                throw new InvalidOperationException($"login recusado ({resultado})");
            }

            await _conexao.SendRequestCharacterListAsync(0);
            await _lista.Task.WaitAsync(prazo, fim);
            if (personagem is not null && _personagens == 0)
            {
                await _conexao.SendCreateCharacterAsync(personagem, CharacterClassNumber.DarkKnight);
                await Task.Delay(2000, fim);
            }

            await _conexao.SendSelectCharacterAsync(personagem ?? _nome);
            await _mundo.Task.WaitAsync(prazo, fim);
            NoJogo = true;
            if (personagem is null)
            {
                _ = JogarAsync(fim);
            }
        }
        catch (Exception ex) when (!fim.IsCancellationRequested)
        {
            Falha ??= ex is TimeoutException ? "tempo esgotado na entrada" : ex.Message;
        }
    }

    public async Task<int> SoLoginAsync(IPAddress ip, int porta)
    {
        using var fim = new CancellationTokenSource();
        var entrada = EntrarAsync(ip, porta, fim.Token);
        var primeiro = await Task.WhenAny(_login.Task, entrada, Task.Delay(TimeSpan.FromSeconds(20)));
        var resposta = _login.Task.IsCompletedSuccessfully ? _login.Task.Result : -1;
        fim.Cancel();
        return resposta;
    }

    public async Task<List<string>> ComandosAsync()
    {
        if (!NoJogo)
        {
            throw new InvalidOperationException(Falha);
        }

        await _conexao!.SendChatCommandListRequestAsync();
        await _comandos.Task.WaitAsync(TimeSpan.FromSeconds(20));
        return _recebidos;
    }

    public async Task UsarAsync(string[] comandos)
    {
        foreach (var comando in comandos)
        {
            await _conexao!.SendPublicChatMessageAsync(personagem!, comando);
            await Task.Delay(1000);
        }
    }

    public async Task LojaAsync(string[] acoes)
    {
        if (!NoJogo)
        {
            throw new InvalidOperationException(Falha);
        }

        await Task.Delay(3000); // os efeitos da loja voltam 2 segundos depois da entrada
        await RespostaDaLojaAsync(0x02, () => _conexao!.SendCashShopOpenStateAsync(false));
        foreach (var acao in acoes)
        {
            var c = acao.Split(':');
            Console.WriteLine("> " + acao);
            switch (c[0])
            {
                case "saldo":
                    await RespostaDaLojaAsync(0x01, () => _conexao!.SendCashShopPointInfoRequestAsync());
                    break;
                case "comprar":
                    await RespostaDaLojaAsync(0x03, () => _conexao!.SendCashShopItemBuyRequestAsync(uint.Parse(c[1]), 0, uint.Parse(c[2]), 0, uint.Parse(c[3]), 0));
                    break;
                case "presente":
                    await RespostaDaLojaAsync(0x04, () => PresenteAsync(c[1], c[2], c[3]));
                    break;
                case "bau" or "usar":
                    _guardados.Clear();
                    foreach (var caixa in "SG")
                    {
                        await RespostaDaLojaAsync(0x06, () => _conexao!.SendCashShopStorageListRequestAsync(1, (byte)caixa));
                        await Task.Delay(200); // os itens vêm em pacotes logo depois do cabeçalho
                    }

                    if (c[0] == "usar" && _guardados.FirstOrDefault(g => g.Opcao == uint.Parse(c[1])) is { Opcao: > 0 } g)
                    {
                        await RespostaDaLojaAsync(0x0B, () => _conexao!.SendCashShopStorageItemConsumeRequestAsync(g.Indice, g.Sequencia, 0, (byte)'P'));
                    }

                    break;
                default:
                    await _conexao!.SendPublicChatMessageAsync(personagem!, acao);
                    await Task.Delay(1000);
                    break;
            }

            await Task.Delay(300);
        }
    }

    public async Task ApanharAsync(ushort magia, int segundos)
    {
        if (!NoJogo)
        {
            throw new InvalidOperationException(Falha);
        }

        foreach (var espera in new[] { 3, 6 })
        {
            await Task.Delay(TimeSpan.FromSeconds(espera));
            await _conexao!.SendTargetedSkillAsync(magia, _id);
        }

        await Task.Delay(TimeSpan.FromSeconds(segundos - 9));
        if (!NoJogo || _morto)
        {
            throw new InvalidOperationException(Falha ?? "o personagem morreu durante o teste");
        }
    }

    /// <summary>No formato do cliente, que tem 4 bytes a mais que o do OpenMU 0.10.1 (publico/jogo/trava/Loja.cs).</summary>
    private async ValueTask PresenteAsync(string pacote, string moeda, string personagemQueRecebe)
    {
        var presente = new byte[238];
        (presente[0], presente[1], presente[2], presente[3]) = (0xC1, 238, 0xD2, 0x04);
        BitConverter.TryWriteBytes(presente.AsSpan(4), uint.Parse(pacote));
        BitConverter.TryWriteBytes(presente.AsSpan(22), uint.Parse(moeda));
        Encoding.UTF8.GetBytes(personagemQueRecebe).CopyTo(presente, 27);
        await _conexao!.Output.WriteAsync(presente);
    }

    private async Task RespostaDaLojaAsync(byte tipo, Func<ValueTask> pedir)
    {
        _resposta = (tipo, new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously));
        await pedir();
        await _resposta.Chegou.Task.WaitAsync(TimeSpan.FromSeconds(15));
    }

    public async Task SairAsync()
    {
        if (_conexao is { } c)
        {
            try
            {
                await c.DisconnectAsync();
            }
            catch
            {
                // já caiu
            }
        }
    }

    // ---- Janela do baú, com as regras do MuMain 1.51.0: "abrir a janela" fecha antes a que está aberta e avisa o servidor uma vez,
    // mas com um movimento sem resposta ele se recusa a fechar; a lista de itens só acrescenta, nunca limpa.
    private readonly SortedDictionary<int, string> _bau = [];
    private readonly ConcurrentQueue<(byte De, byte Casa, byte Para, byte Destino)> _movimentos = new();
    private ushort _guardiao;
    private bool _janela;
    private uint _zenBau, _zen;
    private int _erros, _aberto, _liberados; // os dois últimos e o de baixo chegam no pacote 0x82, para as abas e a parte de baixo
    private bool _expandido;
    private volatile bool _segurar;
    private Dictionary<string, string>? _saldo, _saldoNaLista;

    public async Task OrdemAsync(string[] o)
    {
        switch (o[0])
        {
            case "guardiao":
                for (var i = 0; _guardiao == 0 && i < 50; i++) // ainda não apareceu na tela
                {
                    await Task.Delay(100);
                }

                await _conexao!.SendTalkToNpcRequestAsync(_guardiao);
                break;
            case "diz":
                await _conexao!.SendPublicChatMessageAsync(personagem!, string.Join(' ', o[1..]));
                break;
            case "mover": // de casa para casa: 0 = inventário, 2 = baú
                var m = o[1..].Select(byte.Parse).ToArray();
                _movimentos.Enqueue((m[0], m[1], m[2], m[3]));
                await _conexao!.SendItemMoveRequestExtendedAsync((ItemStorageKind)m[0], m[1], (ItemStorageKind)m[2], m[3]);
                break;
            case "zen":
                await _conexao!.SendVaultMoveMoneyRequestAsync(
                    o[1] == "guardar" ? VaultMoveMoneyRequest.VaultMoneyMoveDirection.InventoryToVault : VaultMoveMoneyRequest.VaultMoneyMoveDirection.VaultToInventory,
                    uint.Parse(o[2]));
                break;
            case "largar":
                await _conexao!.SendDropItemRequestAsync(_x, _y, byte.Parse(o[1]));
                break;
            case "npc": // qualquer um que esteja na tela, pelo número
                await _conexao!.SendTalkToNpcRequestAsync(_porTipo[int.Parse(o[1])]);
                break;
            case "fecharmaquina":
                await _conexao!.SendCraftingDialogCloseRequestAsync();
                break;
            case "pedirtroca": // a quem está na tela, pelo nome
                await _conexao!.SendTradeRequestAsync(_vistos[o[1]]);
                break;
            case "aceitartroca":
                await _conexao!.SendTradeRequestResponseAsync(true);
                break;
            case "cancelartroca":
                await _conexao!.SendTradeCancelAsync();
                break;
            case "abrirloja": // a pessoal
                await _conexao!.SendPlayerShopOpenAsync("loja");
                break;
            case "fecharloja":
                await _conexao!.SendPlayerShopCloseAsync();
                break;
            case "segurar": // como uma rede lenta: a resposta à lista nova só sai com "responder"
                _segurar = true;
                break;
            case "responder":
                _segurar = false;
                await _conexao!.SendPingResponseAsync();
                break;
            case "pin":
                await _conexao!.SendUnlockVaultAsync(ushort.Parse(o[1]));
                break;
            case "fechar":
                await FecharAsync();
                break;
            case "loja":
                await _conexao!.SendCashShopOpenStateAsync(false);
                break;
            case "comprar": // pacote, opção e moeda; sem esperar resposta, como todo o resto
                await _conexao!.SendCashShopItemBuyRequestAsync(uint.Parse(o[1]), 0, uint.Parse(o[2]), 0, uint.Parse(o[3]), 0);
                break;
            case "presente":
                await PresenteAsync(o[1], o[3], o[4]);
                break;
            case "usar": // posição no baú da loja e opção
                await _conexao!.SendCashShopStorageItemConsumeRequestAsync(uint.Parse(o[1]), uint.Parse(o[2]), 0, (byte)'P');
                break;
            case "esperar":
                await Task.Delay(int.Parse(o[1]));
                break;
            case "ver":
                lock (_bau)
                {
                    Console.WriteLine(JsonSerializer.Serialize(new { janela = _janela, itens = _bau, zenBau = _zenBau, zen = _zen, aberto = _aberto, liberados = _liberados, expandido = _expandido, saldo = _saldo, erros = _erros, parados = _movimentos.Count, guardiao = _guardiao, x = _x, y = _y }));
                }

                break;
            case "cair": // a conexão some no meio, sem despedida
                Environment.Exit(0);
                break;
        }
    }

    private async Task FecharAsync()
    {
        lock (_bau)
        {
            if (!_janela || !_movimentos.IsEmpty)
            {
                return;
            }

            _bau.Clear();
            _janela = false;
        }

        // São dois avisos a cada vez: um da grade normal e outro da expandida, mesmo escondida.
        await _conexao!.SendVaultClosedAsync();
        await _conexao!.SendVaultClosedAsync();
    }

    private async Task BauAsync(byte[] p, byte codigo)
    {
        switch (codigo)
        {
            case 0x30 when p[3] == 2:
                await FecharAsync();
                _janela = true;
                break;
            case 0x31:
                lock (_bau)
                {
                    for (int i = 0, pos = 6; i < p[5]; i++)
                    {
                        var opcoes = p[pos + 1 + 4];
                        var tamanho = 5 + ((opcoes & 0x01) != 0 ? 1 : 0) + ((opcoes & 0x08) != 0 ? 1 : 0) + ((opcoes & 0x10) != 0 ? 1 : 0) + ((opcoes & 0x20) != 0 ? 1 : 0);
                        if ((opcoes & 0x80) != 0)
                        {
                            tamanho += 1 + (p[pos + 1 + tamanho] & 0xF);
                        }

                        // Casa já ocupada na tela: o cliente de verdade ficaria com o item errado.
                        if (!_janela || !_bau.TryAdd(p[pos], Convert.ToHexString(p, pos + 1, tamanho)))
                        {
                            _erros++;
                        }

                        pos += 1 + tamanho;
                    }
                }

                break;
            case 0x24 when _movimentos.TryDequeue(out var m) && p[3] != 0xFF:
                lock (_bau)
                {
                    if (m.De == 2 && !_bau.Remove(m.Casa))
                    {
                        _erros++;
                    }

                    if (m.Para == 2)
                    {
                        _bau[m.Destino] = Convert.ToHexString(p, 5, p.Length - 5);
                    }
                }

                break;
            case 0x82 when p[1] == 6:
                (_aberto, _liberados, _expandido) = (p[3], p[4], p[5] != 0);
                break;
            case 0x82 when p[1] == 4 && p[3] == 16: // o cliente abre a janela na última linha da lista de comandos
                _saldo = _saldoNaLista ?? throw new InvalidOperationException("mandou abrir o saldo sem a lista");
                break;
            case 0x81 when p[3] != 0:
                _zenBau = BitConverter.ToUInt32(p, 4);
                _zen = BitConverter.ToUInt32(p, 8);
                break;
        }
    }

    private static Memory<byte> Cifrar(string valor, int tamanho = 10)
    {
        var dados = new byte[tamanho];
        Encoding.ASCII.GetBytes(valor).CopyTo(dados, 0);
        new Xor3Encryptor(0).Encrypt(dados);
        return dados;
    }

    private async Task JogarAsync(CancellationToken fim)
    {
        var sorteio = new Random(numero);
        var conversa = numero % 10 == 0;
        var direcao = sorteio.Next(8);
        try
        {
            await Task.Delay(sorteio.Next(3000), fim);
            for (long i = 0; NoJogo && !fim.IsCancellationRequested; i++)
            {
                if (!_morto)
                {
                    if (i % 5 == 0)
                    {
                        await AndarAsync(direcao);
                        direcao = sorteio.Next(4) == 0 ? sorteio.Next(8) : (direcao + 4) % 8;
                    }

                    var vivos = _monstros.Keys.ToArray();
                    if (vivos.Length > 0)
                    {
                        await _conexao!.SendHitRequestAsync(vivos[sorteio.Next(vivos.Length)], 120, (byte)direcao);
                        Interlocked.Increment(ref Metricas.GolpesEnviados);
                    }
                }

                if (conversa && i % 5 == 2)
                {
                    if (_chatEsperado is not null && Stopwatch.GetElapsedTime(_chatEnviado).TotalSeconds > 5)
                    {
                        Interlocked.Increment(ref Metricas.ChatPerdido);
                        _chatEsperado = null;
                    }

                    if (_chatEsperado is null)
                    {
                        _chatEsperado = $"oi {i}";
                        _chatEnviado = Stopwatch.GetTimestamp();
                        await _conexao!.SendPublicChatMessageAsync(_nome, _chatEsperado);
                    }
                }

                await Task.Delay(600 + sorteio.Next(200), fim);
            }
        }
        catch (Exception ex) when (!fim.IsCancellationRequested)
        {
            Falha ??= ex.Message;
        }
        catch (OperationCanceledException)
        {
            // fim do teste
        }
    }

    private async Task AndarAsync(int direcao)
    {
        const int passos = 4;
        var d = (byte)((direcao << 4) | direcao);
        var (dx, dy) = Direcoes[direcao];
        var (x, y) = (_x, _y);
        (_x, _y) = ((byte)(x + dx * passos), (byte)(y + dy * passos));
        await _conexao!.SendWalkRequestAsync(x, y, passos, (byte)direcao, new byte[] { d, d });
    }

    private async ValueTask ReceberAsync(ReadOnlySequence<byte> pacote)
    {
        var p = pacote.ToArray();
        Interlocked.Add(ref Metricas.Bytes, p.Length);
        var longo = p[0] is 0xC2 or 0xC4;
        var codigo = p[longo ? 3 : 2];
        var sub = p.Length > (longo ? 4 : 3) ? p[longo ? 4 : 3] : (byte)0;
        if (_roteiro)
        {
            VerIcones(p, codigo, sub, longo);
            Contar(p, codigo, sub, longo);
        }

        if (_party)
        {
            await VerPartyAsync(p, codigo, sub, longo);
        }

        if (_mostrarItens)
        {
            VerItens(p, codigo, longo);
        }

        switch (codigo)
        {
            case 0xF1 when sub == 0x00:
                _id = (ushort)((p[5] << 8) | p[6]);
                _saudacao.TrySetResult();
                break;
            case 0xF1 when sub == 0x01:
                _login.TrySetResult(p[4]);
                break;
            case 0x71 when !_segurar: // o cliente responde assim que lê, depois de tudo que veio antes
                await _conexao!.SendPingResponseAsync();
                break;
            case 0xF3 when sub == 0x00:
                _personagens = p[6];
                _lista.TrySetResult();
                break;
            case 0xF3 when sub == 0x03:
                (_x, _y) = (p[4], p[5]);
                _mundo.TrySetResult();
                break;
            case 0xF3 when sub == 0x04: // renasceu
                (_x, _y) = (p[4], p[5]);
                _monstros.Clear();
                _morto = false;
                Interlocked.Increment(ref Metricas.Mortes);
                break;
            case 0x1C when !longo && p.Length > 8: // mudou de mapa
                (_x, _y) = (p[7], p[8]);
                _monstros.Clear();
                await _conexao!.SendClientReadyAfterMapChangeAsync();
                break;
            case 0x12 when longo && p.Length >= 26: // jogador entrou na tela
                _vistos[Encoding.ASCII.GetString(p, 16, 10).TrimEnd('\0')] = (ushort)(BitConverter.ToUInt16(p, 4) & 0x7FFF);
                break;
            case 0x36 or 0x37 when personagem is not null: // pedido de troca, e a resposta (1 abre a janela)
                Console.WriteLine(codigo == 0x36 ? "troca: pedido" : $"troca: resposta {p[3]}");
                break;
            case 0x13 when longo: // monstros entraram na tela
                for (int i = 0, pos = 5; i < p[4] && pos + 10 <= p.Length; i++)
                {
                    var tipo = (p[pos + 2] << 8) | p[pos + 3];
                    _porTipo[tipo & 0x7FFF] = (ushort)(((p[pos] & 0x7F) << 8) | p[pos + 1]);
                    if (tipo == 240)
                    {
                        _guardiao = (ushort)(((p[pos] & 0x7F) << 8) | p[pos + 1]);
                    }

                    if (tipo is < 200 or (> 300 and < 360))
                    {
                        _monstros[(ushort)(((p[pos] & 0x7F) << 8) | p[pos + 1])] = 0;
                    }

                    pos += 10 + p[pos + 9];
                }

                break;
            case 0x14: // saíram da tela
                for (int i = 0, pos = 4; i < p[3] && pos + 2 <= p.Length; i++, pos += 2)
                {
                    _monstros.TryRemove((ushort)(((p[pos] & 0x7F) << 8) | p[pos + 1]), out _);
                }

                break;
            case 0x17: // morreu
                var morto = (ushort)(((p[3] & 0x7F) << 8) | p[4]);
                _monstros.TryRemove(morto, out _);
                if (morto == _id)
                {
                    _morto = true;
                }

                break;
            case 0x16 when p.Length >= 14: // este bot matou um monstro (formato estendido)
                _monstros.TryRemove((ushort)(p[12] | ((p[13] & 0x7F) << 8)), out _);
                break;
            case 0x15 when p.Length >= 7 && (((p[3] & 0x7F) << 8) | p[4]) == _id: // o servidor corrigiu a posição
                (_x, _y) = (p[5], p[6]);
                break;
            case 0xF5 when longo && sub == 0x01: // um comando da lista
                string Texto(int inicio, int tamanho) => Encoding.UTF8.GetString(p, inicio, tamanho).Split('\0')[0];
                _recebidos.Add(JsonSerializer.Serialize(new
                {
                    comando = Texto(9, 32),
                    descricao = Texto(89, 256),
                    status = p[7],
                    campos = Enumerable.Range(0, p[8]).Select(i => Texto(345 + (i * 152) + 2, 32)).ToArray(),
                }, new JsonSerializerOptions { Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping }));
                if (p[5] + 1 == p[6])
                {
                    // Campo do saldo: o nome e, no lugar dos valores aceitos, a quantidade.
                    _saldoNaLista = Texto(9, 32) == "/#saldo" ? Enumerable.Range(0, p[8]).ToDictionary(i => Texto(345 + (i * 152) + 2, 32), i => Texto(345 + (i * 152) + 54, 48)) : null;
                    _comandos.TrySetResult();
                }

                break;
            case 0x0D when personagem is not null: // aviso do servidor
                Console.WriteLine("aviso: " + Encoding.UTF8.GetString(p, longo ? 5 : 4, p.Length - (longo ? 5 : 4)).Trim('\0'));
                break;
            case 0x24 or 0x30 or 0x31 or 0x81 or 0x82 when personagem is not null:
                await BauAsync(p, codigo);
                break;
            case 0xD2 when personagem is not null:
                switch (sub)
                {
                    case 0x01:
                        Console.WriteLine($"saldo: {BitConverter.ToDouble(p, 13)} {BitConverter.ToDouble(p, 21)} {BitConverter.ToDouble(p, 37)}");
                        break;
                    case 0x02 or 0x03 or 0x04 or 0x0B:
                        Console.WriteLine($"{sub switch { 2 => "abriu", 3 => "compra", 4 => "presente", _ => "uso" }}: {p[4]}");
                        break;
                    case 0x0C or 0x15:
                        Console.WriteLine($"{(sub == 0x0C ? "catalogo" : "banner")}: {BitConverter.ToUInt16(p, 4)}.{BitConverter.ToUInt16(p, 6)}.{BitConverter.ToUInt16(p, 8)}");
                        break;
                    case 0x0D or 0x0E:
                        _guardados.Add((BitConverter.ToUInt32(p, 4), BitConverter.ToUInt32(p, 8), BitConverter.ToUInt32(p, 20)));
                        Console.WriteLine($"{(sub == 0x0D ? "guardado" : "ganhou")}: {BitConverter.ToUInt32(p, 20)}");
                        break;
                }

                if (sub == _resposta.Tipo)
                {
                    _resposta.Chegou.TrySetResult();
                }

                break;
            case 0x19 when personagem is not null && p.Length >= 9 && (((p[7] & 0x7F) << 8) | p[8]) == _id: // magia contra este personagem
                var atacante = ((p[5] & 0x7F) << 8) | p[6];
                Console.WriteLine(JsonSerializer.Serialize(new { ms = Environment.TickCount64, tipo = "magia", numero = (p[3] << 8) | p[4], minha = atacante == _id, pegou = (p[7] & 0x80) != 0 }));
                break;
            case 0x07 when personagem is not null && p.Length >= 7 && (((p[4] & 0x7F) << 8) | p[5]) == _id: // efeito neste personagem
                Console.WriteLine(JsonSerializer.Serialize(new { ms = Environment.TickCount64, tipo = "efeito", numero = (int)p[6], ligado = p[3] == 1, segundos = p.Length >= 12 ? BitConverter.ToInt32(p, 7) : -1 }));
                break;
            case 0x11:
                Interlocked.Increment(ref Metricas.GolpesVistos);
                break;
            case 0xD4:
                Interlocked.Increment(ref Metricas.PassosVistos);
                break;
            case 0x00 when !longo && p.Length > 13 && _chatEsperado is { } esperado:
                if (Encoding.UTF8.GetString(p, 3, 10).TrimEnd('\0') == _nome
                    && Encoding.UTF8.GetString(p, 13, p.Length - 13).TrimEnd('\0') == esperado)
                {
                    Metricas.Latencias.Add(Stopwatch.GetElapsedTime(_chatEnviado).TotalMilliseconds);
                    _chatEsperado = null;
                }

                break;
        }
    }
}
