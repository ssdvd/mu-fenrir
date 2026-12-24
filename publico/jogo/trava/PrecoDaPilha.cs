// O OpenMU arredonda o total da compra para baixo, de 100 em 100, e o cliente não arredonda as poções: o pacote de 255 poções
// médias aparecia por 84.150 e saía por 84.100. Aqui a poção custa o preço de uma vezes a quantidade, igual ao que está na tela.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Runtime.InteropServices;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.NPC;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.PlugIns;

[PlugIn]
[Display(Name = "Preço da pilha de poções", Description = "Cobra pelas poções o mesmo total que o cliente mostra na loja.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552505133")]
public class PrecoDaPilha : INpcItemPurchasePlugIn
{
    private readonly ItemPriceCalculator _calculadora = new();

    public ValueTask BeforePurchaseAsync(Player player, NonPlayerCharacter merchant, NpcItemPurchaseArgs eventArgs)
    {
        // Só as poções que o cliente calcula sem arredondar: maçã, vida, mana e antídoto. Não mexe em quem já definiu outro preço.
        if (eventArgs is { Price: null, ReplacementItem: null, StoreItem: { Definition: { Group: 14, Number: (>= 0 and <= 6) or 8 } definicao } item })
        {
            var uma = new TemporaryItem { Definition = definicao, Level = item.Level, Durability = 1 };
            eventArgs.Price = this._calculadora.CalculateFinalBuyingPrice(uma) * (int)item.Durability;
        }

        return ValueTask.CompletedTask;
    }

    public ValueTask AfterPurchaseAsync(Player player, NonPlayerCharacter merchant, NpcItemPurchaseArgs eventArgs, Item boughtItem)
        => ValueTask.CompletedTask;
}
