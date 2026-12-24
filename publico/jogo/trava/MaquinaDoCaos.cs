// A chance do VIP na máquina do caos muda de combinação para combinação. A do jogador normal fica no banco (chances-1, no vip.sql).
//
// O OpenMU soma à chance o atributo "Crafting bonus percentage" do jogador. Aqui o do VIP só existe enquanto a combinação dele acontece,
// com o valor daquela combinação.
//
// A janela calcula a chance no cliente, pelo mix.bmd, que traz a do jogador normal. A diferença até a chance do servidor vai no pacote em que
// o jogo já recebia o bônus de Crywolf, e a janela mostra "50% + 25%". O original só o mostrava nos convites; soma_na_janela(), em
// launcher/programa.py, tira essa condição.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Runtime.InteropServices;
using MUnique.OpenMU.AttributeSystem;
using MUnique.OpenMU.DataModel.Configuration.ItemCrafting;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.Attributes;
using MUnique.OpenMU.GameLogic.Crywolf;
using MUnique.OpenMU.GameLogic.PlayerActions.Items;
using MUnique.OpenMU.GameLogic.Views.NPC;
using MUnique.OpenMU.GameServer;
using MUnique.OpenMU.GameServer.MessageHandler;
using MUnique.OpenMU.GameServer.RemoteView;
using MUnique.OpenMU.GameServer.RemoteView.NPC;
using MUnique.OpenMU.Network;
using MUnique.OpenMU.Network.Packets.ClientToServer;
using MUnique.OpenMU.Network.PlugIns;
using MUnique.OpenMU.PlugIns;

internal static class MaquinaDoCaos
{
    // Os convites da Devil Square, do Blood Castle e do Illusion Temple: os únicos em que o bônus de Crywolf vale.
    private static readonly HashSet<byte> Convites = [2, 8, 37];

    /// <summary>Pontos que o VIP ganha em cada combinação, pelo número dela. Do +10 ao +15: 75, 65, 55, 50, 45 e 40, contra 50, 45, 40, 30, 25 e 20.</summary>
    public static int DoVip(byte combinacao) => combinacao switch
    {
        3 => 25, // +10
        4 => 20, // +11
        22 => 15, // +12
        23 or 49 or 50 => 20, // +13, +14 e +15
        _ => 15,
    };

    /// <summary>A chance que vale para o jogador, sabendo a do jogador normal. Igual à conta do OpenMU: 0 e 100 não mudam.</summary>
    public static int Chance(Player player, byte combinacao, byte normal)
        => normal is 0 or >= 100 || !Vip.Ativo(player) ? normal : Math.Min(normal + DoVip(combinacao), 100);

    public static int DeCrywolf(Player player, byte combinacao)
        => Convites.Contains(combinacao) ? CrywolfPlugIn.GetContext(player.GameContext)?.ChaosRateBenefit ?? 0 : 0;
}

/// <summary>O pedido de combinação, igual ao do OpenMU 0.10.1, com o bônus do VIP ligado só durante ele.</summary>
[PlugIn]
[Display(Name = "Combinação do VIP", Description = "Soma o bônus do VIP à chance da máquina do caos, conforme a combinação.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-564950000014")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class CombinacaoDoVip : IPacketHandlerPlugIn
{
    private readonly ItemCraftAction _combinar = new();

    public bool IsEncryptionExpected => false;

    public byte Key => ChaosMachineMixRequest.Code;

    public async ValueTask HandlePacketAsync(Player player, Memory<byte> packet)
    {
        if (packet.Length < 4)
        {
            return;
        }

        ChaosMachineMixRequest pedido = packet;
        var (combinacao, encaixe) = ((byte)pedido.MixType, packet.Length > 4 ? pedido.SocketSlot : (byte)0);
        if (!Vip.Ativo(player) || player.Attributes is not { } atributos)
        {
            await this._combinar.MixItemsAsync(player, combinacao, encaixe).ConfigureAwait(false);
            return;
        }

        var bonus = new SimpleElement(MaquinaDoCaos.DoVip(combinacao), AggregateType.AddRaw);
        atributos.AddElement(bonus, Stats.CraftingBonusPercentage);
        try
        {
            await this._combinar.MixItemsAsync(player, combinacao, encaixe).ConfigureAwait(false);
        }
        finally
        {
            atributos.RemoveElement(bonus, Stats.CraftingBonusPercentage);
        }

        // A prévia que sai no fim da combinação ainda tinha o bônus dela: manda de novo, para o que sobrou na máquina.
        await this._combinar.ShowCraftingPreviewAsync(player).ConfigureAwait(false);
    }
}

[PlugIn]
[Display(Name = "Chance da máquina do caos", Description = "Manda à janela quanto somar à chance do jogador normal, para ela mostrar a que vale.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-564950000007")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class ChanceDaMaquina(RemotePlayer player) : IShowItemCraftingPreviewPlugIn
{
    private readonly ShowItemCraftingPreviewExtendedPlugIn _original = new(player);

    public async ValueTask ShowCraftingPreviewAsync(ItemCrafting? crafting, byte successRate, int price)
    {
        var combinacao = crafting?.Number ?? 0;
        var chance = MaquinaDoCaos.Chance(player, combinacao, successRate);
        await this._original.ShowCraftingPreviewAsync(crafting, (byte)chance, price).ConfigureAwait(false);

        // Vai a cada mudança na máquina: a janela guarda um número só, e ele tem de ser o da combinação que está nela.
        var aMais = crafting is null ? 0 : chance - successRate + MaquinaDoCaos.DeCrywolf(player, combinacao);
        await player.InvokeViewPlugInAsync<ICrywolfEventViewPlugIn>(p => p.ShowChaosRateBenefitAsync((byte)aMais)).ConfigureAwait(false);
    }
}
