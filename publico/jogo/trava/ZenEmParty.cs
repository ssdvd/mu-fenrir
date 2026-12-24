// Zen em party. O OpenMU divide o Zen do monstro pelo XP que cada um ganhou, e o XP segue o nível: com um forte de nível 400 e um
// novato de nível 20, o novato pegava o Zen do chão e ficava com uns 5% dele. Aqui o Zen que cai é dividido em partes iguais entre
// os membros que estavam perto na hora da morte. O total não muda, e quem está fora de party continua recebendo tudo.
// Nos eventos (Devil Square etc.) nada cai no chão: o OpenMU paga direto, sem ponto de extensão, e segue dividindo pelo XP.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.NPC;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.PlugIns;

[PlugIn]
[Display(Name = "Zen igual na party", Description = "Divide em partes iguais, entre os membros por perto, o Zen que o monstro deixa cair.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D555A454E50")]
public class ZenEmParty : IMonsterMoneyDroppedPlugIn
{
    public ValueTask MonsterMoneyDroppedAsync(AttackableNpcBase monster, Player killer, DroppedMoney droppedMoney)
    {
        ref var partes = ref Partes(droppedMoney);
        if (partes.Count > 1)
        {
            partes = Dividir(droppedMoney.Amount, partes, Random.Shared.Next(partes.Count));
        }

        return ValueTask.CompletedTask;
    }

    /// <summary>O que sobra da divisão vai de 1 em 1, a partir de um membro sorteado, para não favorecer sempre o mesmo.</summary>
    internal static MoneyShare[] Dividir(uint total, IReadOnlyList<MoneyShare> partes, int primeiro)
    {
        var (cada, sobra) = Math.DivRem(total, (uint)partes.Count);
        return partes.Select((p, i) => new MoneyShare(p.Player, cada + ((i - primeiro + partes.Count) % partes.Count < sobra ? 1u : 0u))).ToArray();
    }

    // O campo é interno no OpenMU. Se mudar de nome em outra versão, isto falha no primeiro Zen que cair (testes/testar_zen_party.py).
    [UnsafeAccessor(UnsafeAccessorKind.Field, Name = "_shares")]
    private static extern ref IReadOnlyList<MoneyShare> Partes(DroppedMoney zen);
}
