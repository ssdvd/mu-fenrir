// Anéis e pendentes excelentes caem com nível, mais raro quanto maior (pedido do David em 2026-12-26). O OpenMU os gera sempre +0.
// Vale para monstros, bosses (Bosses.cs) e caixas de excelente (Caixas.cs). As chances mudam no painel. Só o nível é sorteado aqui:
// a chance de cair excelente, as opções e o drop comum continuam iguais.
namespace Fenrir.Trava;

using System.ComponentModel;
using System.ComponentModel.DataAnnotations;
using System.Runtime.InteropServices;
using MUnique.OpenMU.DataModel;
using MUnique.OpenMU.DataModel.Configuration.Items;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.NPC;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.PlugIns;

public class ConfiguracaoDoNivel
{
    [Display(Name = "+1 (%)", Description = "Chance de o anel ou pendente excelente cair +1. O que sobrar dos quatro campos cai +0.")]
    public double Mais1 { get; set; } = 25;

    [Display(Name = "+2 (%)")]
    public double Mais2 { get; set; } = 18;

    [Display(Name = "+3 (%)")]
    public double Mais3 { get; set; } = 12;

    [Display(Name = "+4 (%)")]
    public double Mais4 { get; set; } = 5;
}

/// <summary>O sorteio, sem jogador nem mapa, para o testes/fases usar o mesmo código.</summary>
public static class NivelDoAnel
{
    public static void Sortear(Item item, ConfiguracaoDoNivel regras)
    {
        // O item que o OpenMU já deu com nível fica como está. Sem opção excelente: Anel do Mago, anéis de transformação e o drop comum.
        if (item is not { Level: 0, Definition: { Group: 13, MaximumItemLevel: > 0 } definicao }
            || !item.ItemOptions.Any(o => object.Equals(o.ItemOption?.OptionType, ItemOptionTypes.Excellent)))
        {
            return;
        }

        var sorte = Rand.NextInt(0, 10_000) / 100.0;
        double[] chances = [regras.Mais4, regras.Mais3, regras.Mais2, regras.Mais1];
        for (var i = 0; i < chances.Length; i++)
        {
            if (sorte < chances[i])
            {
                item.Level = (byte)Math.Min(chances.Length - i, definicao.MaximumItemLevel);
                item.Durability = item.GetMaximumDurabilityOfOnePiece();
                return;
            }

            sorte -= chances[i];
        }
    }

    /// <summary>Para os prêmios que não passam pelo drop do monstro. Com o plugin desligado no painel, o item segue +0.</summary>
    internal static Item Sortear(IGameContext jogo, Item item)
    {
        if (jogo.PlugInManager.GetActivePlugInsOf<IMonsterItemDropPlugIn>().OfType<AneisEPendentes>().FirstOrDefault() is { } plugin)
        {
            Sortear(item, plugin.Configuration ?? new());
        }

        return item;
    }
}

[PlugIn]
[Display(Name = "Nível dos anéis e pendentes excelentes", Description = "Anel ou pendente excelente de monstro, boss ou caixa cai de +0 a +4.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D55414E4549")]
public class AneisEPendentes : IMonsterItemDropPlugIn, ISupportCustomConfiguration<ConfiguracaoDoNivel>, ISupportDefaultCustomConfiguration
{
    public ConfiguracaoDoNivel? Configuration { get; set; } = new();

    public object CreateDefaultConfig() => new ConfiguracaoDoNivel();

    public void ItemDropping(AttackableNpcBase monster, Player killer, Item item, CancelEventArgs eventArgs)
        => NivelDoAnel.Sortear(item, this.Configuration ?? new());
}
