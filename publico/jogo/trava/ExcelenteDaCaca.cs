// O excelente que cai de monstro tem as mesmas chances de full das caixas, decidido pelo David em 2026-12-26: jogar tem de valer mais do que pagar.
// O OpenMU dava a segunda opção em 0,1%, então o full quase não existia na caça. A chance de cair um excelente fica em "excelente-dos-monstros", no fases.json.
namespace Fenrir.Trava;

using System.ComponentModel;
using System.ComponentModel.DataAnnotations;
using System.Runtime.InteropServices;
using MUnique.OpenMU.DataModel.Configuration.Items;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.NPC;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.PlugIns;

[PlugIn]
[Display(Name = "Item excelente de monstro", Description = "As chances de full e de duas opções do excelente que cai na caça.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-455843414341")]
public class ExcelenteDaCaca : IMonsterItemDropPlugIn, ISupportCustomConfiguration<ConfiguracaoDasCaixas>, ISupportDefaultCustomConfiguration
{
    public ConfiguracaoDasCaixas? Configuration { get; set; } = new();

    public object CreateDefaultConfig() => new ConfiguracaoDasCaixas();

    public void ItemDropping(AttackableNpcBase monster, Player killer, Item item, CancelEventArgs eventArgs)
    {
        if (item.Definition is not null && item.ItemOptions.Any(o => object.Equals(o.ItemOption?.OptionType, ItemOptionTypes.Excellent)))
        {
            SorteioDaCaixa.Acertar(item, this.Configuration ?? new());
        }
    }
}
