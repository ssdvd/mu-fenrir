// Chances das joias usadas direto no item, para o jogador normal e para o VIP. As classes do OpenMU fazem o trabalho; aqui só se escolhe
// qual das duas, a normal ou a do VIP. A chance da Vida e da Harmonia é interna do OpenMU (0.10.1), então entra por reflexão: se ele mudar,
// o plugin não carrega e o teste acusa (testes/testar_vip.py). A Bênção segue em 100%.
// Ficam no lugar das originais por ComandosDoFenrir (Vip.cs). Mudou um número? Mude também o guia.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Reflection;
using System.Runtime.InteropServices;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.PlayerActions.ItemConsumeActions;
using MUnique.OpenMU.PlugIns;

internal static class Joias
{
    /// <summary>Em %. A sorte soma 10 na Alma, como na máquina do caos.</summary>
    public const int Sorte = 10, Alma = 40, AlmaDoVip = 50, Vida = 30, VidaDoVip = 50, Harmonia = 30, HarmoniaDoVip = 50;

    public static T ComChance<T>(T joia, int porcento)
        where T : ItemUpgradeConsumeHandlerPlugIn
    {
        const BindingFlags interno = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
        var regras = typeof(ItemUpgradeConsumeHandlerPlugIn).GetProperty("Configuration", interno)!.GetValue(joia)!;
        regras.GetType().GetProperty("SuccessChance", interno)!.SetValue(regras, porcento / 100.0);
        return joia;
    }

    public static UpgradeItemLevelConfiguration RegrasDaAlma(int porcento) => new()
    {
        MaximumLevel = 8, MinimumLevel = 0, SuccessRatePercentage = (byte)porcento, SuccessRateBonusWithLuckPercentage = Sorte, ResetToLevel0WhenFailMinLevel = 7,
    };
}

[PlugIn]
[Display(Name = "Joia da Alma do Fenrir", Description = "40% de chance, ou 50% com VIP. A sorte soma 10. A do VIP não muda aqui.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-564950000011")]
public class JoiaDaAlma : SoulJewelConsumeHandlerPlugIn
{
    private readonly SoulJewelConsumeHandlerPlugIn _doVip = new() { Configuration = Joias.RegrasDaAlma(Joias.AlmaDoVip) };

    public override object CreateDefaultConfig() => Joias.RegrasDaAlma(Joias.Alma);

    public override ValueTask<bool> ConsumeItemAsync(Player player, Item item, Item? targetItem, FruitUsage fruitUsage)
        => Vip.Ativo(player) ? this._doVip.ConsumeItemAsync(player, item, targetItem, fruitUsage) : base.ConsumeItemAsync(player, item, targetItem, fruitUsage);
}

[PlugIn]
[Display(Name = "Joia da Vida do Fenrir", Description = "30% de chance, ou 50% com VIP.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-564950000012")]
public class JoiaDaVida : LifeJewelConsumeHandlerPlugIn
{
    private readonly LifeJewelConsumeHandlerPlugIn _doVip = Joias.ComChance(new LifeJewelConsumeHandlerPlugIn(), Joias.VidaDoVip);

    public JoiaDaVida() => Joias.ComChance(this, Joias.Vida);

    public override ValueTask<bool> ConsumeItemAsync(Player player, Item item, Item? targetItem, FruitUsage fruitUsage)
        => Vip.Ativo(player) ? this._doVip.ConsumeItemAsync(player, item, targetItem, fruitUsage) : base.ConsumeItemAsync(player, item, targetItem, fruitUsage);
}

[PlugIn]
[Display(Name = "Joia da Harmonia do Fenrir", Description = "30% de chance, ou 50% com VIP.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-564950000013")]
public class JoiaDaHarmonia : HarmonyJewelConsumeHandlerPlugIn
{
    private readonly HarmonyJewelConsumeHandlerPlugIn _doVip = Joias.ComChance(new HarmonyJewelConsumeHandlerPlugIn(), Joias.HarmoniaDoVip);

    public JoiaDaHarmonia() => Joias.ComChance(this, Joias.Harmonia);

    public override ValueTask<bool> ConsumeItemAsync(Player player, Item item, Item? targetItem, FruitUsage fruitUsage)
        => Vip.Ativo(player) ? this._doVip.ConsumeItemAsync(player, item, targetItem, fruitUsage) : base.ConsumeItemAsync(player, item, targetItem, fruitUsage);
}
