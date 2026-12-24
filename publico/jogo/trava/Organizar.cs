// /organizar junta os itens da mochila por tipo; /organizar bau faz o mesmo no baú aberto. A conta está em Arrumacao.cs, e a troca de lugar, que
// não tira nenhum item do depósito, em Deposito.cs.
//
// O perigo é o pedido atrasado: o cliente fala dos itens pelo lugar, e um clique dado antes de a lista nova chegar cairia em outro item. Na
// mochila, logo depois da lista vai um ping, e até a resposta mover, largar e usar são recusados. No baú, vale o caminho do /bau: o cliente
// fecha a janela, devolve o item da mão e limpa a tela, e só então os itens mudam de lugar.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.PlayerActions.ItemConsumeActions;
using MUnique.OpenMU.GameLogic.PlayerActions.Items;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands.Arguments;
using MUnique.OpenMU.GameLogic.Views.Inventory;
using MUnique.OpenMU.GameServer;
using MUnique.OpenMU.GameServer.MessageHandler;
using MUnique.OpenMU.GameServer.RemoteView;
using MUnique.OpenMU.Network;
using MUnique.OpenMU.Network.Packets.ClientToServer;
using MUnique.OpenMU.Network.PlugIns;
using MUnique.OpenMU.Pathfinding;
using MUnique.OpenMU.PlugIns;
using CharacterStatus = MUnique.OpenMU.DataModel.Entities.CharacterStatus;

internal static class Organizacao
{
    private const byte Ping = 0x71;

    private static readonly TimeSpan Intervalo = TimeSpan.FromSeconds(3);

    // Só para não prender os itens se um cliente estranho não responder; o nosso responde assim que lê a lista.
    private static readonly TimeSpan EsperaMaxima = TimeSpan.FromSeconds(30);

    private static readonly ConditionalWeakTable<Player, Vez> Vezes = new();

    /// <summary>Quem lê o lugar de um item fora dos pedidos do cliente (a poção automática) segura isto, para não ler no meio da troca.</summary>
    public static object Trava(Player player) => Vezes.GetOrCreateValue(player);

    /// <summary>Se o cliente ainda pode estar falando dos lugares antigos.</summary>
    public static bool Esperando(Player player) => Vezes.TryGetValue(player, out var vez) && Environment.TickCount64 < vez.EsperaAte;

    public static void Respondeu(Player player) => Vezes.GetOrCreateValue(player).EsperaAte = 0;

    public static async ValueTask PedirAsync(Player player, bool bau)
    {
        if (Recusa(player, bau) is { } recusa)
        {
            await player.ShowBlueMessageAsync(recusa).ConfigureAwait(false);
            return;
        }

        var vez = Vezes.GetOrCreateValue(player);
        if (Environment.TickCount64 < vez.Proxima || Esperando(player))
        {
            await player.ShowBlueMessageAsync("Espere um pouco para organizar de novo.").ConfigureAwait(false);
            return;
        }

        vez.Proxima = Environment.TickCount64 + (long)Intervalo.TotalMilliseconds;
        var (deposito, plano) = Plano(player, bau);
        if (plano is null or { Count: 0 })
        {
            await player.ShowBlueMessageAsync(plano is null ? NaoCabe(bau) : bau ? "O baú já está organizado." : "O inventário já está organizado.").ConfigureAwait(false);
            return;
        }

        if (!Baus.JanelaAberta(player))
        {
            await OrganizarAsync(player, false).ConfigureAwait(false);
            return;
        }

        // Também para a mochila: com o baú aberto, o item na mão pode ser dele, e a lista da mochila o apagaria da tela.
        var estado = Baus.De(player);
        estado.Organizar = bau;
        estado.Troca = (estado.Atual, player.Vault!);
        player.Vault = null;
        await Baus.PedirReaberturaAsync(player).ConfigureAwait(false);
    }

    /// <summary>Refaz o plano, aplica e avisa. Quem chama garante que o cliente vai receber a lista do baú.</summary>
    public static async ValueTask OrganizarAsync(Player player, bool bau)
    {
        var organizou = false;
        try
        {
            lock (Trava(player))
            {
                var (deposito, plano) = Plano(player, bau);
                organizou = deposito is not null && plano is not null && Deposito.Aplicar(deposito, plano);
            }
        }
        catch (Exception e)
        {
            player.Logger.LogError(e, "Não deu para organizar os itens.");
        }

        if (organizou && !bau)
        {
            Vezes.GetOrCreateValue(player).EsperaAte = Environment.TickCount64 + (long)EsperaMaxima.TotalMilliseconds;
            await player.InvokeViewPlugInAsync<IUpdateInventoryListPlugIn>(p => p.UpdateInventoryListAsync()).ConfigureAwait(false);
            await PingarAsync(player).ConfigureAwait(false);
        }

        await player.ShowBlueMessageAsync(!organizou ? "Não deu para organizar agora. Nada mudou de lugar." : bau ? "Baú organizado." : "Inventário organizado.").ConfigureAwait(false);
    }

    private static string NaoCabe(bool bau)
        => $"Os itens não cabem em outra ordem. {(bau ? "O baú" : "O inventário")} ficou como estava: libere algum espaço e tente de novo.";

    private static (IStorage? Deposito, List<(Item Item, byte De, byte Para)>? Plano) Plano(Player player, bool bau)
        => (bau ? player.Vault : player.Inventory) is { } deposito
            ? (deposito, Deposito.Planejar(deposito, bau ? Deposito.GradesDoBau(deposito) : Deposito.GradesDaMochila(deposito)))
            : (null, null);

    private static string? Recusa(Player player, bool bau)
    {
        var estado = player.PlayerState.CurrentState;
        var noBau = Baus.JanelaAberta(player);
        return player.SelectedCharacter is null || player.Inventory is null ? "Não dá para organizar agora."
            : estado == PlayerState.TradeRequested || estado == PlayerState.TradeOpened || estado == PlayerState.TradeButtonPressed ? "Não dá para organizar durante uma troca."
            : player.ShopStorage?.StoreOpen is true ? "Feche a sua loja pessoal para organizar."
            : bau && !noBau ? "Abra o baú para organizar os itens dele."
            : noBau && (Baus.De(player).Troca is not null || player.Vault is null) ? "Espere o baú terminar de abrir."
            : bau && player.IsVaultLocked ? "Digite a senha do baú antes de organizar."
            : (!noBau && estado != PlayerState.EnteredWorld) || player.BackupInventory is not null ? "Feche a janela aberta para organizar."
            : !player.IsAlive ? "Não dá para organizar agora."
            : null;
    }

    private static async ValueTask PingarAsync(Player player)
    {
        if (player is not RemotePlayer remoto || Pontos.Conexao(remoto) is not { Connected: true } conexao)
        {
            return;
        }

        int Escrever()
        {
            var pacote = conexao.Output.GetSpan(3)[..3];
            (pacote[0], pacote[1], pacote[2]) = (0xC1, 3, Ping);
            return pacote.Length;
        }

        await conexao.SendAsync(Escrever).ConfigureAwait(false);
    }

    private sealed class Vez
    {
        public long Proxima { get; set; }

        public long EsperaAte { get; set; }
    }
}

public class OrganizarArgs : ArgumentsBase
{
    [Argument("bau", false)]
    public string? Onde { get; set; }
}

[PlugIn]
[Display(Name = "Comando /organizar", Description = "Junta os itens do inventário por tipo. Com o baú aberto, /organizar bau faz o mesmo nele.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4F5247000001")]
[ChatCommandHelp("/organizar", typeof(OrganizarArgs), CharacterStatus.Normal)]
public class OrganizarPlugIn : IChatCommandPlugIn
{
    public string Key => "/organizar";

    public CharacterStatus MinCharacterStatusRequirement => CharacterStatus.Normal;

    public async ValueTask HandleCommandAsync(Player player, string command)
    {
        // "bau=bau" é como a lista de comandos (J) manda o campo preenchido.
        var onde = command.Split(' ', StringSplitOptions.RemoveEmptyEntries).ElementAtOrDefault(1)?.ToLowerInvariant().Replace("bau=", string.Empty).Replace("baú=", string.Empty);
        if (onde is null or "" or "bau" or "baú")
        {
            await Organizacao.PedirAsync(player, onde is "bau" or "baú").ConfigureAwait(false);
        }
        else
        {
            await player.ShowBlueMessageAsync("Use /organizar para o inventário ou /organizar bau com o baú aberto.").ConfigureAwait(false);
        }
    }
}

[PlugIn]
[Display(Name = "Organizar: resposta do cliente", Description = "O cliente já tem a lista nova: os pedidos sobre itens voltam a valer.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4F5247000002")]
public class ListaRecebida : IPacketHandlerPlugIn
{
    public bool IsEncryptionExpected => false;

    public byte Key => PingResponse.Code;

    public ValueTask HandlePacketAsync(Player player, Memory<byte> packet)
    {
        Organizacao.Respondeu(player);
        return ValueTask.CompletedTask;
    }
}

[PlugIn]
[Display(Name = "Organizar: largar item", Description = "Não larga pelo lugar antigo o item que acabou de mudar de lugar.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4F5247000003")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class LargarItem : IPacketHandlerPlugIn
{
    private readonly DropItemAction _largar = new();

    public bool IsEncryptionExpected => false;

    public byte Key => DropItemRequest.Code;

    public async ValueTask HandlePacketAsync(Player player, Memory<byte> packet)
    {
        // Igual ao DropItemHandlerPlugIn do OpenMU 0.10.1, mais a espera.
        DropItemRequest pedido = packet;
        var lugar = pedido.ItemSlot;
        if (Organizacao.Esperando(player))
        {
            await player.InvokeViewPlugInAsync<IItemDropResultPlugIn>(p => p.ItemDropResultAsync(lugar, false)).ConfigureAwait(false);
            return;
        }

        await this._largar.DropItemAsync(player, lugar, new Point(pedido.TargetX, pedido.TargetY)).ConfigureAwait(false);
    }
}

[PlugIn]
[Display(Name = "Organizar: usar item", Description = "Não usa pelo lugar antigo o item que acabou de mudar de lugar.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4F5247000004")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class UsarItem : IPacketHandlerPlugIn
{
    private readonly ItemConsumeAction _usar = new();

    public bool IsEncryptionExpected => false;

    public byte Key => ConsumeItemRequest.Code;

    public async ValueTask HandlePacketAsync(Player player, Memory<byte> packet)
    {
        if (Organizacao.Esperando(player))
        {
            await player.InvokeViewPlugInAsync<IRequestedItemConsumptionFailedPlugIn>(p => p.RequestedItemConsumptionFailedAsync()).ConfigureAwait(false);
            return;
        }

        // Igual ao ConsumeItemHandlerPlugIn do OpenMU 0.10.1.
        ConsumeItemRequest pedido = packet;
        await this._usar.HandleConsumeRequestAsync(player, pedido.ItemSlot, pedido.TargetSlot, pedido.FruitConsumption switch
        {
            ConsumeItemRequest.FruitUsage.AddPoints => FruitUsage.AddPoints,
            ConsumeItemRequest.FruitUsage.RemovePoints => FruitUsage.RemovePoints,
            _ => FruitUsage.Undefined,
        }).ConfigureAwait(false);
    }
}
