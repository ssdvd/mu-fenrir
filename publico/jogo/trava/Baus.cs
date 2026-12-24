// Vários baús por conta, trocados dentro do jogo com /bau, e o saldo de joias e caixas com /saldo.
//
// O baú 1 é o do OpenMU (Account.Vault). Os extras são outros depósitos, listados em publico/backup/baus.sql e carregados no MESMO
// contexto de gravação do jogador: mover um item entre o inventário e qualquer baú é a mesma linha mudando de dono, na mesma transação.
//
// A troca espera o cliente. Ao receber "abrir a janela do baú", ele fecha a que está aberta, devolve ao lugar o item que está na mão,
// limpa a tela e avisa que fechou; só esse aviso faz o servidor trocar. Até lá não há baú aberto, e nada pode ser movido para o baú errado.
namespace Fenrir.Trava;

using System.ComponentModel;
using System.ComponentModel.DataAnnotations;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.DataModel;
using MUnique.OpenMU.DataModel.Configuration;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.PlayerActions;
using MUnique.OpenMU.GameLogic.PlayerActions.Items;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands.Arguments;
using MUnique.OpenMU.GameLogic.Views;
using MUnique.OpenMU.GameLogic.Views.CashShop;
using MUnique.OpenMU.GameLogic.Views.Inventory;
using MUnique.OpenMU.GameLogic.Views.NPC;
using MUnique.OpenMU.GameLogic.Views.Vault;
using MUnique.OpenMU.GameServer;
using MUnique.OpenMU.GameServer.MessageHandler;
using MUnique.OpenMU.GameServer.RemoteView;
using MUnique.OpenMU.GameServer.RemoteView.Inventory;
using MUnique.OpenMU.GameServer.RemoteView.Vault;
using MUnique.OpenMU.Network;
using MUnique.OpenMU.Network.Packets.ClientToServer;
using MUnique.OpenMU.Network.Packets.ServerToClient;
using MUnique.OpenMU.Network.PlugIns;
using MUnique.OpenMU.Persistence;
using MUnique.OpenMU.Persistence.EntityFramework.Json;
using MUnique.OpenMU.PlugIns;
using Npgsql;
using CharacterStatus = MUnique.OpenMU.DataModel.Entities.CharacterStatus;
using VaultClosed = MUnique.OpenMU.Network.Packets.ClientToServer.VaultClosed;

internal static class Baus
{
    /// <summary>O máximo por conta, contando o original. Toda conta começa com 2 e libera os outros com o Baú Extra da loja; o VIP tem 3 a mais (baus.sql).</summary>
    public const int Maximo = 10;

    /// <summary>Valor do pacote 0x82 que manda o cliente abrir a janela de saldo. De 1 a 10 é o número do baú aberto.</summary>
    public const byte AbrirSaldo = 16;

    private static readonly ConditionalWeakTable<Player, Estado> Estados = new();

    private static readonly Lazy<NpgsqlDataSource> Banco = new(() => NpgsqlDataSource.Create(new NpgsqlConnectionStringBuilder
    {
        Host = Environment.GetEnvironmentVariable("DB_HOST"),
        Database = "openmu",
        Username = Environment.GetEnvironmentVariable("DB_ADMIN_USER"),
        Password = Environment.GetEnvironmentVariable("DB_ADMIN_PW"),
        MaxPoolSize = 5,
        CommandTimeout = 10,
        ApplicationName = "baus",
    }));

    public static Estado De(Player player) => Estados.GetValue(player, _ => new Estado());

    public static bool JanelaAberta(Player player)
        => player.PlayerState.CurrentState == PlayerState.NpcDialogOpened && player.OpenedNpc?.Definition.NpcWindow == NpcWindow.VaultStorage;

    /// <summary>Monta o baú pedido. Cada depósito é carregado uma vez por sessão: depois disso, o que vale é o que está na memória.</summary>
    public static async ValueTask<IStorage> CarregarAsync(Player player, int numero)
    {
        var conta = player.Account ?? throw new InvalidOperationException("sem conta");
        ItemStorage deposito;
        if (numero == 1)
        {
            deposito = conta.Vault ??= player.PersistenceContext.CreateNew<ItemStorage>();
        }
        else if (!De(player).Carregados.TryGetValue(numero, out deposito!))
        {
            var id = (Guid)(await PerguntarAsync("select baus.abrir($1, $2)", conta.GetId(), numero).ConfigureAwait(false))!;
            deposito = await LerAsync(player, id).ConfigureAwait(false);
            player.PersistenceContext.Attach(deposito);
            De(player).Carregados[numero] = deposito;
        }

        // A marca da conta (IsVaultExtended) só diz que algum baú é expandido; quem manda no tamanho é o banco, baú por baú.
        var expandido = await ExpandidoAsync(player, numero).ConfigureAwait(false);
        conta.IsVaultExtended |= expandido;
        return new Storage(expandido ? InventoryConstants.WarehouseSize * 2 : InventoryConstants.WarehouseSize, deposito);
    }

    // Pelo caminho que o OpenMU 0.10.1 usa para a conta inteira (AccountRepository.GetByIdAsync), só que a partir do depósito. O GetByIdAsync comum
    // não serve: devolve o depósito SEM os itens. Por isso a conferência no fim: na dúvida o baú não abre, em vez de abrir vazio.
    private static async Task<ItemStorage> LerAsync(Player player, Guid id)
    {
        const BindingFlags interno = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
        var repositorios = player.PersistenceContext.GetType().GetProperty("RepositoryProvider", interno)!.GetValue(player.PersistenceContext)!;
        var configuracao = (ReferenceResolver)repositorios.GetType().GetProperty("ConfigurationReferences", interno)!.GetValue(repositorios)!;
        var tipo = typeof(AccountJsonObjectLoader).Assembly.GetType("MUnique.OpenMU.Persistence.EntityFramework.Model.ItemStorage", true)!;

        await using var conexao = new DbContext(new DbContextOptionsBuilder().UseNpgsql(Banco.Value).Options);
        await conexao.Database.OpenConnectionAsync().ConfigureAwait(false);
        var deposito = await ((Task<ItemStorage?>)typeof(Baus).GetMethod(nameof(LerComoAsync), BindingFlags.Static | BindingFlags.NonPublic)!
            .MakeGenericMethod(tipo).Invoke(null, [new AccountJsonObjectLoader(configuracao), id, conexao])!).ConfigureAwait(false);

        var esperados = (int)(await PerguntarAsync("select count(*)::int from data.\"Item\" where \"ItemStorageId\" = $1", id).ConfigureAwait(false))!;
        return deposito is not null && deposito.Items.Count == esperados && deposito.Items.All(i => i.Definition is not null)
            ? deposito
            : throw new InvalidOperationException($"depósito {id}: vieram {deposito?.Items.Count} de {esperados} itens");
    }

    private static async Task<ItemStorage?> LerComoAsync<T>(JsonObjectLoader leitor, Guid id, DbContext conexao)
        where T : ItemStorage, MUnique.OpenMU.Persistence.IIdentifiable
        => await leitor.LoadObjectAsync<T>(id, conexao).ConfigureAwait(false);

    /// <summary>Itens dos baús extras que esta sessão ainda não abriu. Com a conta em jogo, só ela mexe neles, então o banco está em dia.</summary>
    public static async ValueTask<List<(int Grupo, int Numero, int Nivel, int Quantos)>> FechadosAsync(Player player)
    {
        await using var comando = Banco.Value.CreateCommand("""
            select d."Group"::int, d."Number"::int, i."Level"::int, count(*)::int from baus.baus b join data."Item" i on i."ItemStorageId" = b.deposito
            join config."ItemDefinition" d on d."Id" = i."DefinitionId" where b.conta = $1 and b.numero <> all($2) group by 1, 2, 3
            """);
        comando.Parameters.Add(new NpgsqlParameter { Value = player.Account!.GetId() });
        comando.Parameters.Add(new NpgsqlParameter { Value = De(player).Carregados.Keys.ToArray() });
        var itens = new List<(int, int, int, int)>();
        await using var linhas = await comando.ExecuteReaderAsync().ConfigureAwait(false);
        while (await linhas.ReadAsync().ConfigureAwait(false))
        {
            itens.Add((linhas.GetInt32(0), linhas.GetInt32(1), linhas.GetInt32(2), linhas.GetInt32(3)));
        }

        return itens;
    }

    public static ValueTask PedirReaberturaAsync(Player player)
        => player.InvokeViewPlugInAsync<IOpenNpcWindowPlugIn>(p => p.OpenNpcWindowAsync(NpcWindow.VaultStorage));

    public static async ValueTask<int> LiberadosAsync(Player player)
        => (int)(await PerguntarAsync("select baus.liberados($1)", player.Account!.GetId()).ConfigureAwait(false))!;

    /// <summary>Os baús que são da conta para sempre, sem contar os do VIP.</summary>
    public static async ValueTask<int> CompradosAsync(Player player)
        => (int)(await PerguntarAsync("select baus.comprados($1)", player.Account!.GetId()).ConfigureAwait(false))!;

    /// <summary>Vê se o baú abre agora e guarda se é só para retirar, o que vale enquanto ele estiver aberto.</summary>
    public static async ValueTask<bool> AbreAsync(Player player, int numero)
    {
        var situacao = (string)(await PerguntarAsync("select baus.situacao($1, $2)", player.Account!.GetId(), numero).ConfigureAwait(false))!;
        De(player).Retiradas[numero] = situacao == "retirada";
        return situacao != "trancado";
    }

    /// <summary>Se o baú aberto é um do VIP que venceu.</summary>
    public static bool SoRetirada(Player player) => De(player) is var estado && estado.Retiradas.GetValueOrDefault(estado.Atual);

    public static ValueTask AvisarRetiradaAsync(Player player)
        => player.ShowBlueMessageAsync("Este baú era do VIP, que venceu: dá só para retirar.");

    public static async ValueTask<bool> ExpandidoAsync(Player player, int numero)
        => (bool)(await PerguntarAsync("select exists (select from baus.expandidos where conta = $1 and numero = $2)", player.Account!.GetId(), numero).ConfigureAwait(false))!;

    /// <summary>O próximo baú que uma expansão abriria, ou nulo se não falta nenhum.</summary>
    public static async ValueTask<int?> AExpandirAsync(Player player)
        => await PerguntarAsync("select baus.a_expandir($1)", player.Account!.GetId()).ConfigureAwait(false) as int?;

    public static async ValueTask<int> ExpandidosAsync(Player player)
        => (int)(await PerguntarAsync("select count(*)::int from baus.expandidos where conta = $1", player.Account!.GetId()).ConfigureAwait(false))!;

    /// <summary>Diz ao jogador e à janela dele qual baú está aberto, quantos estão liberados e se este tem a parte de baixo.</summary>
    public static async ValueTask AvisarAsync(Player player, int numero, bool noChat = true)
    {
        var liberados = numero;
        var expandido = false;
        try
        {
            liberados = (int)(await PerguntarAsync("select baus.a_mostrar($1)", player.Account!.GetId()).ConfigureAwait(false))!;
            expandido = await ExpandidoAsync(player, numero).ConfigureAwait(false);
        }
        catch (Exception e)
        {
            // Só a tela sai com menos abas; o baú aberto vale igual.
            player.Logger.LogError(e, "Não deu para contar os baús liberados.");
        }

        await MandarATelaAsync(player, (byte)numero, (byte)liberados, (byte)(expandido ? 1 : 0)).ConfigureAwait(false);
        if (!noChat)
        {
            return;
        }

        await player.ShowBlueMessageAsync($"Baú {numero} de {liberados}. Para trocar, digite /bau e o número.").ConfigureAwait(false);
        if (SoRetirada(player))
        {
            await AvisarRetiradaAsync(player).ConfigureAwait(false);
        }
    }

    public static ValueTask TrancadoAsync(Player player, int numero)
        => player.ShowBlueMessageAsync($"O baú {numero} está trancado. O Baú Extra ou o VIP, na loja do jogo (tecla X), liberam mais.");

    /// <summary>O pacote 0x82 do jogo com bytes a mais. O cliente original ignora; o nosso lê (aviso_do_bau em launcher/programa.py).</summary>
    public static async ValueTask MandarATelaAsync(Player player, params byte[] corpo)
    {
        if (player is not RemotePlayer remoto || Pontos.Conexao(remoto) is not { Connected: true } conexao)
        {
            return;
        }

        int Escrever()
        {
            var pacote = conexao.Output.GetSpan(3 + corpo.Length)[..(3 + corpo.Length)];
            (pacote[0], pacote[1], pacote[2]) = (0xC1, (byte)pacote.Length, 0x82);
            corpo.CopyTo(pacote[3..]);
            return pacote.Length;
        }

        await conexao.SendAsync(Escrever).ConfigureAwait(false);
    }

    private static async Task<object?> PerguntarAsync(string sql, params object[] valores)
    {
        await using var comando = Banco.Value.CreateCommand(sql);
        foreach (var valor in valores)
        {
            comando.Parameters.Add(new NpgsqlParameter { Value = valor });
        }

        return await comando.ExecuteScalarAsync().ConfigureAwait(false);
    }

    internal sealed class Estado
    {
        /// <summary>Gets or sets o baú aberto agora, ou o que vai abrir na próxima conversa com o guardião.</summary>
        public int Atual { get; set; } = 1;

        /// <summary>Gets or sets a troca que espera o cliente fechar a janela.</summary>
        public (int Numero, IStorage Bau)? Troca { get; set; }

        /// <summary>Gets or sets o que organizar quando a janela fechar: verdadeiro para o baú, falso para a mochila (Organizar.cs).</summary>
        public bool? Organizar { get; set; }

        /// <summary>
        /// Gets or sets a value indicating whether falta o segundo aviso de fechamento. O cliente manda dois a cada vez que fecha o baú, um da
        /// grade normal e outro da expandida, mesmo com ela escondida: o segundo não pode fechar o baú que o primeiro acabou de abrir.
        /// </summary>
        public bool FaltaOSegundo { get; set; }

        public Dictionary<int, ItemStorage> Carregados { get; } = [];

        /// <summary>Gets quais baús, ao abrir, eram só para retirada.</summary>
        public Dictionary<int, bool> Retiradas { get; } = [];
    }
}

public class BauArgs : ArgumentsBase
{
    [Argument("num")]
    public int Numero { get; set; }
}

[PlugIn]
[Display(Name = "Comando /bau", Description = "Troca o baú aberto. Fora do baú, escolhe qual abre na próxima vez.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414CB0")]
[ChatCommandHelp("/bau", typeof(BauArgs), CharacterStatus.Normal)]
public partial class BauPlugIn : IChatCommandPlugIn
{
    public string Key => "/bau";

    public CharacterStatus MinCharacterStatusRequirement => CharacterStatus.Normal;

    public async ValueTask HandleCommandAsync(Player player, string command)
    {
        var estado = Baus.De(player);
        if (Numero().Match(command) is not { Success: true } pedido || !int.TryParse(pedido.Groups[1].Value, out var numero) || numero is < 1 or > Baus.Maximo)
        {
            await player.ShowBlueMessageAsync($"Use /bau e um número de 1 a {Baus.Maximo}. Agora: baú {estado.Atual}.").ConfigureAwait(false);
            return;
        }

        try
        {
            if (!await Baus.AbreAsync(player, numero).ConfigureAwait(false))
            {
                await Baus.TrancadoAsync(player, numero).ConfigureAwait(false);
                return;
            }
        }
        catch (Exception e)
        {
            player.Logger.LogError(e, "Não deu para contar os baús liberados.");
            await player.ShowBlueMessageAsync($"Não deu para abrir o baú {numero} agora. Tente de novo.").ConfigureAwait(false);
            return;
        }

        if (!Baus.JanelaAberta(player))
        {
            estado.Atual = numero;
            await player.ShowBlueMessageAsync($"O guardião vai abrir o baú {numero}.").ConfigureAwait(false);
            return;
        }

        if (estado.Troca is null && numero == estado.Atual)
        {
            await player.ShowBlueMessageAsync($"O baú {numero} já está aberto.").ConfigureAwait(false);
            return;
        }

        IStorage bau;
        try
        {
            bau = await Baus.CarregarAsync(player, numero).ConfigureAwait(false);
        }
        catch (Exception e)
        {
            // O baú aberto continua como estava.
            player.Logger.LogError(e, "Não deu para abrir o baú {Numero}.", numero);
            await player.ShowBlueMessageAsync($"Não deu para abrir o baú {numero} agora. Tente de novo.").ConfigureAwait(false);
            return;
        }

        var esperando = estado.Troca is not null;
        estado.Troca = (numero, bau);
        estado.Organizar = null;
        player.Vault = null;
        if (!esperando)
        {
            await Baus.PedirReaberturaAsync(player).ConfigureAwait(false);
        }
    }

    [GeneratedRegex(@"^/bau\s+(?:num=)?(\d{1,3})\s*$", RegexOptions.IgnoreCase)]
    private static partial Regex Numero();
}

[PlugIn]
[Display(Name = "Fechamento do baú", Description = "Quando há uma troca de baú pedida, o aviso de fechamento do cliente a completa.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414CB1")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class FechamentoDoBau : IPacketHandlerPlugIn
{
    private readonly CloseNpcDialogAction _fechar = new();

    public bool IsEncryptionExpected => false;

    public byte Key => VaultClosed.Code;

    public async ValueTask HandlePacketAsync(Player player, Memory<byte> packet)
    {
        var estado = Baus.De(player);
        if (estado.FaltaOSegundo)
        {
            // Se por acaso o segundo não veio e este já é outro fechamento, o par dele chega logo atrás e fecha.
            estado.FaltaOSegundo = false;
            return;
        }

        var troca = estado.Troca;
        var organizar = estado.Organizar;
        estado.Troca = null;
        estado.Organizar = null;
        if (troca is not { } nova || !Baus.JanelaAberta(player))
        {
            await this._fechar.CloseNpcDialogAsync(player).ConfigureAwait(false);
            return;
        }

        // A janela nova já está aberta e vazia no cliente.
        estado.FaltaOSegundo = true;
        estado.Atual = nova.Numero;
        player.Vault = nova.Bau;
        if (organizar is { } oBau)
        {
            await Organizacao.OrganizarAsync(player, oBau).ConfigureAwait(false);
        }

        await player.InvokeViewPlugInAsync<IShowMerchantStoreItemListPlugIn>(p => p.ShowMerchantStoreItemListAsync(nova.Bau.ItemStorage.Items, StoreKind.Normal)).ConfigureAwait(false);
        await player.InvokeViewPlugInAsync<IUpdateVaultMoneyPlugIn>(p => p.UpdateVaultMoneyAsync(true)).ConfigureAwait(false);
        await player.InvokeViewPlugInAsync<IUpdateVaultStatePlugIn>(p => p.UpdateStateAsync()).ConfigureAwait(false);
        await Baus.AvisarAsync(player, nova.Numero, organizar is null).ConfigureAwait(false);
    }
}

[PlugIn]
[Display(Name = "Itens durante a troca de baú", Description = "Repete o pedido de reabertura quando o cliente estava movendo um item e não pôde fechar o baú.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414CB2")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class MovimentoNaTroca : IPacketHandlerPlugIn
{
    private readonly MoveItemAction _mover = new();

    public bool IsEncryptionExpected => false;

    public byte Key => ItemMoveRequest.Code;

    public async ValueTask HandlePacketAsync(Player player, Memory<byte> packet)
    {
        if (Organizacao.Esperando(player))
        {
            // O cliente ainda fala dos lugares de antes do /organizar.
            await player.InvokeViewPlugInAsync<IItemMoveFailedPlugIn>(p => p.ItemMoveFailedAsync(null)).ConfigureAwait(false);
        }
        else
        {
            // Igual ao ItemMoveExtendedHandlerPlugIn do OpenMU 0.10.1.
            ItemMoveRequestExtended pedido = packet;
            await this._mover.MoveItemAsync(player, pedido.FromSlot, pedido.FromStorage.Convert(), pedido.ToSlot, pedido.ToStorage.Convert()).ConfigureAwait(false);
        }

        // Com um movimento sem resposta o cliente se recusa a fechar a janela. Este pedido saiu antes de ele ver a troca, então ela foi
        // recusada; agora que ele já tem a resposta, pede de novo.
        if (Baus.De(player).Troca is not null && Baus.JanelaAberta(player))
        {
            await Baus.PedirReaberturaAsync(player).ConfigureAwait(false);
        }
    }
}

[PlugIn]
[Display(Name = "Baú só de retirada", Description = "Não deixa guardar nada no baú do VIP que venceu.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414CB8")]
public class BauSoDeRetirada : IItemMovingPlugIn
{
    public void ItemMoving(Player player, Item item, Storages targetStorage, int slot, CancelEventArgs eventArgs)
    {
        // Mudar de lugar dentro do próprio baú continua valendo.
        if (targetStorage == Storages.Vault && Baus.SoRetirada(player) && player.Vault?.Items.Contains(item) is not true)
        {
            eventArgs.Cancel = true;
            _ = Baus.AvisarRetiradaAsync(player).AsTask();
        }
    }
}

[PlugIn]
[Display(Name = "Zen no baú só de retirada", Description = "Não deixa guardar Zen no baú do VIP que venceu.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414CB9")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class ZenNoBau : IPacketHandlerPlugIn
{
    public bool IsEncryptionExpected => false;

    public byte Key => VaultMoveMoneyRequest.Code;

    public async ValueTask HandlePacketAsync(Player player, Memory<byte> packet)
    {
        // Igual ao VaultMoneyHandlerPlugIn do OpenMU 0.10.1, mais a retirada.
        VaultMoveMoneyRequest pedido = packet;
        var guardar = pedido.Direction == VaultMoveMoneyRequest.VaultMoneyMoveDirection.InventoryToVault;
        if (guardar && Baus.SoRetirada(player))
        {
            await Baus.AvisarRetiradaAsync(player).ConfigureAwait(false);
        }
        else if (guardar)
        {
            player.TryDepositVaultMoney(pedido.Amount);
        }
        else if (player.IsVaultLocked)
        {
            await player.ShowLocalizedBlueMessageAsync("TheVaultIsLocked").ConfigureAwait(false);
        }
        else
        {
            player.TryTakeVaultMoney(pedido.Amount);
        }

        await player.InvokeViewPlugInAsync<IUpdateVaultMoneyPlugIn>(p => p.UpdateVaultMoneyAsync(true)).ConfigureAwait(false);
    }
}

[PlugIn]
[Display(Name = "Abertura do baú", Description = "Abre o último baú que o jogador escolheu com /bau.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414CB3")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class AberturaDoBau(RemotePlayer player) : IShowVaultPlugIn
{
    private readonly ShowVaultPlugIn _original = new(player);

    public async ValueTask ShowVaultAsync()
    {
        var estado = Baus.De(player);
        estado.Troca = null;
        estado.Organizar = null;
        estado.FaltaOSegundo = false;
        try
        {
            if (!await Baus.AbreAsync(player, estado.Atual).ConfigureAwait(false))
            {
                estado.Atual = 1; // o VIP venceu e este já está vazio
            }

            player.Vault = await Baus.CarregarAsync(player, estado.Atual).ConfigureAwait(false);
        }
        catch (Exception e)
        {
            // O OpenMU já deixou o baú 1 pronto, no tamanho da marca da conta: abre ele.
            player.Logger.LogError(e, "Não deu para abrir o baú {Numero}.", estado.Atual);
            estado.Atual = 1;
        }

        await this._original.ShowVaultAsync().ConfigureAwait(false);
        await Baus.AvisarAsync(player, estado.Atual).ConfigureAwait(false);
    }
}

[PlugIn]
[Display(Name = "Zen do baú", Description = "Mostra o Zen do baú aberto. O original mostra sempre o do baú 1.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414CB4")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class ZenDoBau(RemotePlayer player) : IUpdateVaultMoneyPlugIn
{
    public async ValueTask UpdateVaultMoneyAsync(bool success)
    {
        var bau = player.Vault ?? Baus.De(player).Troca?.Bau;
        var zen = bau?.ItemStorage.Money ?? player.Account?.Vault?.Money ?? 0;
        await Pontos.Conexao(player).SendVaultMoneyUpdateAsync(success, success ? (uint)zen : 0, success ? (uint)player.Money : 0).ConfigureAwait(false);
    }
}

/// <summary>
/// A Expansão do Baú da loja: cada uma abre a parte de baixo de um baú, o primeiro liberado que ainda não tem, para sempre. Como no Baú
/// Extra, quem expande é o gatilho de baus.sql, na mesma gravação em que o item some.
/// </summary>
/// <remarks>
/// Não é um plugin próprio: o OpenMU registra todos antes de ler quais estão desligados, e um segundo com a chave da entrega de fábrica fica
/// de fora mesmo depois de ela ser desligada. Sem entrega própria do item, vale a do grupo 14 (Loja.cs), que chama esta.
/// </remarks>
public static class UsoDaExpansao
{
    /// <summary>Item 14, 163. Em baus.sql o gatilho usa o mesmo.</summary>
    public static readonly ItemIdentifier Expansao = new(163, 14);

    private static readonly string[] Romanos = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"];

    // Uma entrega atende todos os jogadores: o baú de cada um fica aqui entre as duas etapas.
    private static readonly ConditionalWeakTable<Player, StrongBox<int>> Escolhidos = new();

    public static async ValueTask<CashShopUseResult> UsarAsync(Player player)
    {
        if (player.Account is not { } conta || await Baus.AExpandirAsync(player).ConfigureAwait(false) is not { } numero)
        {
            return CashShopUseResult.CannotUse;
        }

        Escolhidos.AddOrUpdate(player, new StrongBox<int>(numero));
        conta.IsVaultExtended = true;
        return CashShopUseResult.Success;
    }

    public static ValueTask AvisarAsync(Player player)
        => Escolhidos.TryGetValue(player, out var numero)
            ? player.ShowBlueMessageAsync($"Baú {Romanos[numero.Value - 1]} expandido! Com ele aberto, a tecla H mostra a parte de baixo.")
            : ValueTask.CompletedTask;
}

/// <summary>
/// O Baú Extra da loja do jogo: cada um libera o próximo baú da conta, para sempre. Quem libera de verdade é o gatilho de baus.sql, na mesma
/// gravação em que o OpenMU apaga o item usado. Aqui só se recusa o que não pode.
/// </summary>
[PlugIn]
[Display(Name = "Loja: Baú Extra, uso", Description = "Libera o próximo baú da conta, até 10.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414CB6")]
public class UsoDoBauExtra : ICashShopProductDeliveryPlugIn
{
    /// <summary>Item 14, 144. Em baus.sql o gatilho usa o mesmo.</summary>
    public static readonly ItemIdentifier BauExtra = new(144, 14);

    // Quantos a conta tinha ao usar, para o aviso não mentir se a gravação ainda não saiu.
    private static readonly ConditionalWeakTable<Player, StrongBox<int>> Antes = new();

    public ItemIdentifier Key => BauExtra;

    public bool CanDeliver(CashShopProduct product) => product.Duration == TimeSpan.Zero;

    public async ValueTask<CashShopUseResult> DeliverAsync(Player player, CashShopProduct product)
    {
        if (player.Account is null || await Baus.CompradosAsync(player).ConfigureAwait(false) is not (< Baus.Maximo and var liberados))
        {
            return CashShopUseResult.CannotUse;
        }

        Antes.AddOrUpdate(player, new StrongBox<int>(liberados));
        return CashShopUseResult.Success;
    }

    public async ValueTask DeliveredAsync(Player player, CashShopProduct product)
    {
        var comprados = await Baus.CompradosAsync(player).ConfigureAwait(false);
        var liberados = await Baus.LiberadosAsync(player).ConfigureAwait(false);
        await player.ShowBlueMessageAsync(!Antes.TryGetValue(player, out var antes) || antes.Value >= comprados
            ? "Baú Extra usado. O baú novo aparece assim que o jogo salvar, em instantes."
            : Vip.Ativo(player) ? $"Baú Extra usado: {comprados} baús são seus para sempre, e com o VIP você usa {liberados}."
            : $"Baú {liberados} liberado! Fale com o guardião e digite /bau {liberados}.").ConfigureAwait(false);
    }
}

[PlugIn]
[Display(Name = "Loja: baús, compra", Description = "Recusa, sem cobrar, o Baú Extra e a Expansão que o jogador não poderia usar, e os dois como presente.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414CB7")]
public class CompraDosBaus : ICashShopPackageBuyingPlugIn
{
    public async ValueTask PackageBuyingAsync(Player player, CashShopPackage package, IReadOnlyCollection<CashShopProduct> products, string? giftRecipientName, CancelEventArgs eventArgs)
    {
        var (extras, expansoes) = (products.Count(p => Eh(p, UsoDoBauExtra.BauExtra)), products.Count(p => Eh(p, UsoDaExpansao.Expansao)));
        if (extras + expansoes == 0 || eventArgs.Cancel)
        {
            return;
        }

        string? recusa = null;
        if (giftRecipientName is not null)
        {
            // Quem recebe pode não ter mais o que liberar, ou estar comprando no mesmo instante: não há como garantir que o presente sirva.
            recusa = extras > 0 ? "O Baú Extra não pode ser dado de presente." : "A Expansão do Baú não pode ser dada de presente.";
        }
        else
        {
            // Contam também os comprados e ainda não usados: senão alguém pagaria por um que nunca poderia usar.
            var guardados = await player.PersistenceContext.GetCashShopStorageItemsAsync(player.Account!.GetId()).ConfigureAwait(false);
            var liberados = await Baus.CompradosAsync(player).ConfigureAwait(false);
            if (extras > 0)
            {
                var semUsar = Guardados(player, guardados, UsoDoBauExtra.BauExtra);
                if (liberados + semUsar + extras > Baus.Maximo)
                {
                    recusa = semUsar > 0 ? $"Você tem {liberados} baús e {semUsar} Baú Extra para usar. O máximo é {Baus.Maximo}." : $"Você já tem os {Baus.Maximo} baús.";
                }
            }

            if (recusa is null && expansoes > 0 && liberados < Baus.Maximo)
            {
                recusa = $"A Expansão do Baú é para quem já tem os {Baus.Maximo} baús. Você tem {liberados}: libere os outros com o Baú Extra.";
            }
            else if (recusa is null && expansoes > 0)
            {
                var semUsar = Guardados(player, guardados, UsoDaExpansao.Expansao);
                if (await Baus.ExpandidosAsync(player).ConfigureAwait(false) + semUsar + expansoes > liberados)
                {
                    recusa = semUsar > 0 ? "Você já tem uma expansão guardada para cada baú que falta expandir." : "Todos os seus baús liberados já estão expandidos.";
                }
            }
        }

        if (recusa is not null)
        {
            eventArgs.Cancel = true;
            await player.ShowBlueMessageAsync(recusa).ConfigureAwait(false);
        }
    }

    private static int Guardados(Player player, IReadOnlyList<MUnique.OpenMU.DataModel.Entities.CashShopStorageItem> guardados, ItemIdentifier item)
    {
        var opcoes = player.GameContext.Configuration.CashShopConfiguration!.Packages.SelectMany(p => p.Products).Where(p => Eh(p, item))
            .Select(p => (p.PriceSequence, p.ProductSequence)).ToHashSet();
        return guardados.Count(g => opcoes.Contains((g.PriceSequence, g.ProductSequence)));
    }

    private static bool Eh(CashShopProduct produto, ItemIdentifier item)
        => produto.ItemDefinition is { } definicao && new ItemIdentifier(definicao.Number, definicao.Group) == item;
}

public class SaldoArgs : ArgumentsBase;

[PlugIn]
[Display(Name = "Comando /saldo", Description = "Soma as joias e caixas do seu inventário e de todos os baús da conta.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414CB5")]
[ChatCommandHelp("/saldo", typeof(SaldoArgs), CharacterStatus.Normal)]
public class SaldoPlugIn : IChatCommandPlugIn
{
    private const int LarguraDaLinha = 90;

    // Até a janela de saldo ser vista funcionando no jogo aberto, o texto sai também no chat.
    private const bool NoChat = true;

    /// <summary>Linha da lista de comandos que leva o saldo ao cliente. O tema a esconde na lista e a mostra como janela.</summary>
    private const string LinhaDoSaldo = "/#saldo";

    private static readonly (int Grupo, int Numero, string Nome)[] Joias =
    [
        (14, 13, "Bênção"), (14, 14, "Alma"), (14, 16, "Vida"), (14, 22, "Criação"), (12, 15, "Caos"), (14, 31, "Guardião"),
        (14, 42, "Harmonia"), (14, 41, "Pedra Preciosa"), (14, 43, "Refino Inferior"), (14, 44, "Refino Superior"),
    ];

    // Um item só, "Box of Luck", muda de nome conforme o nível.
    private static readonly string[] CaixasPorNivel =
    [
        "Caixa da Sorte", "Estrela do Nascimento", "Fogos de Artifício", "Coração do Amor", "Azeitona do Amor", "Medalha de Prata",
        "Medalha de Ouro", "Caixa do Paraíso", "Kundun +1", "Kundun +2", "Kundun +3", "Kundun +4", "Kundun +5",
        "Coração do Lorde das Trevas", "Bolsa Azul da Sorte", "Bolsa Vermelha da Sorte",
    ];

    private static readonly (int Grupo, int Numero, string Nome)[] Caixas =
    [
        (12, 32, "Fita Vermelha"), (12, 33, "Fita Verde"), (12, 34, "Fita Azul"), (14, 32, "Chocolate Rosa"), (14, 33, "Chocolate Vermelha"),
        (14, 34, "Chocolate Azul"), (14, 45, "Abóbora da Sorte"), (14, 51, "Estrela de Natal"), (14, 52, "Presente do GM"),
        (14, 63, "Fogos de Festa"), (14, 84, "Flor de Cerejeira"), (14, 99, "Fogos de Natal"), (14, 141, "Estojo Brilhante"),
        (14, 142, "Estojo Elegante"), (14, 143, "Estojo de Aço"), (14, 144, "Estojo Antigo"),
    ];

    public string Key => "/saldo";

    public CharacterStatus MinCharacterStatusRequirement => CharacterStatus.Normal;

    public async ValueTask HandleCommandAsync(Player player, string command)
    {
        if (player.Account is null || player.SelectedCharacter is null)
        {
            return;
        }

        List<(int Grupo, int Numero, int Nivel, int Quantos)> itens;
        try
        {
            itens = await Baus.FechadosAsync(player).ConfigureAwait(false);
        }
        catch (Exception e)
        {
            player.Logger.LogError(e, "Não deu para somar os baús.");
            await player.ShowBlueMessageAsync("Não deu para somar os baús agora. Tente de novo.").ConfigureAwait(false);
            return;
        }

        // O depósito temporário tem o que está na troca ou na máquina: ainda é do jogador.
        var naMemoria = new[] { player.SelectedCharacter.Inventory, player.Account.Vault, player.TemporaryStorage?.ItemStorage }
            .Concat(Baus.De(player).Carregados.Values);
        itens.AddRange(naMemoria.Where(d => d is not null).SelectMany(d => d!.Items.ToList()).Where(i => i.Definition is not null)
            .Select(i => ((int)i.Definition!.Group, (int)i.Definition.Number, (int)i.Level, 1)));

        var pacotes = player.GameContext.Configuration.JewelMixes.Where(m => m.MixedJewel is not null && m.SingleJewel is not null)
            .ToDictionary(m => ((int)m.MixedJewel!.Group, (int)m.MixedJewel.Number), m => ((int)m.SingleJewel!.Group, (int)m.SingleJewel.Number));
        var joias = itens.Select(i => pacotes.TryGetValue((i.Grupo, i.Numero), out var solta)
                ? (Tipo: solta, Quantas: i.Quantos * 10 * (i.Nivel + 1)) // pacotes de 10, 20 e 30
                : (Tipo: (i.Grupo, i.Numero), Quantas: i.Quantos))
            .GroupBy(i => i.Tipo).ToDictionary(g => g.Key, g => g.Sum(i => i.Quantas));

        var deJoias = Joias.Select(j => (j.Nome, Quantas: joias.GetValueOrDefault((j.Grupo, j.Numero)))).ToList();
        var deCaixas = CaixasPorNivel.Select((nome, nivel) => (Nome: nome, Quantas: itens.Where(i => (i.Grupo, i.Numero, i.Nivel) == (14, 11, nivel)).Sum(i => i.Quantos)))
            .Concat(Caixas.Select(c => (c.Nome, Quantas: itens.Where(i => (i.Grupo, i.Numero) == (c.Grupo, c.Numero)).Sum(i => i.Quantos)))).Where(c => c.Quantas > 0).ToList();

        // A janela lê a lista de comandos: a última linha dela leva um campo por joia ou caixa, com a quantidade no lugar do valor. Um campo
        // com "-" é título. Sem ShortName, o cliente nunca o manda de volta; e a linha não é um comando de verdade.
        static ChatCommandParameterInfo Campo(string nome, string valor) => new(nome, null, nameof(String), false, [valor]);
        var campos = new[] { Campo("Joias", "-") }.Concat(deJoias.Select(j => Campo(j.Nome, $"{j.Quantas}")))
            .Append(Campo("Caixas", "-")).Concat(deCaixas.Select(c => Campo(c.Nome, $"{c.Quantas}"))).ToList();
        var comandos = player.GetAvailableChatCommandInfos().Append(new ChatCommandInfo(LinhaDoSaldo, LinhaDoSaldo, string.Empty, CharacterStatus.Normal, string.Empty, campos)).ToList();
        await player.InvokeViewPlugInAsync<IChatCommandListViewPlugIn>(p => p.ShowChatCommandListAsync(comandos)).ConfigureAwait(false);
        await Baus.MandarATelaAsync(player, Baus.AbrirSaldo).ConfigureAwait(false);
        if (NoChat)
        {
            await MostrarAsync(player, "Joias", deJoias).ConfigureAwait(false);
            await MostrarAsync(player, "Caixas", deCaixas).ConfigureAwait(false);
        }
    }

    private static async ValueTask MostrarAsync(Player player, string titulo, IEnumerable<(string Nome, int Quantas)> saldo)
    {
        var linha = titulo + ":";
        foreach (var parte in saldo.Where(s => s.Quantas > 0).Select(s => $" {s.Nome} {s.Quantas}").DefaultIfEmpty(" nenhuma"))
        {
            if (linha.Length + parte.Length > LarguraDaLinha)
            {
                await player.ShowBlueMessageAsync(linha).ConfigureAwait(false);
                linha = titulo + ":";
            }

            linha += (linha.EndsWith(':') ? string.Empty : ",") + parte;
        }

        await player.ShowBlueMessageAsync(linha).ConfigureAwait(false);
    }
}
