// Bonecos de treino, pedido do David em 2026-12-27: quatro, na arena de treino de Lorencia, a ilha ao lado da ponte norte. Servem para treinar o
// combo: não morrem, não atacam e não dão nada, porque XP, Zen, itens, Pontos Goblin e missões só vêm de morte.
// O combo do OpenMU só conta fora da zona segura, então a ilha não é segura, mas ninguém acerta outro jogador lá dentro, e monstro não chega: em
// volta é fosso, e a passagem é segura. O chão é aberto por ArenasDeX1.cs, e o desenho da ilha é de launcher/arenas.py. O monstro 700 e os lugares
// entram pelo arenas.sql, e o modelo sai de docs/design/gerar-boneco.py. testes/testar_boneco.py confere.
namespace Fenrir.Trava;

using System.ComponentModel;
using System.ComponentModel.DataAnnotations;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.DataModel.Configuration;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.MiniGames;
using MUnique.OpenMU.GameLogic.NPC;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.Pathfinding;
using MUnique.OpenMU.PlugIns;

[PlugIn]
[Display(Name = "Boneco de treino", Description = "Bonecos de Lorencia para treinar o combo: não morrem, não dão nada, e em volta deles não há PvP.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-424F4E45434F")]
public class BonecoDeTreino : IAttackableGotHitPlugIn, IPlayerAttackRestrictionPlugIn
{
    private const short Numero = 700, Lorencia = 0;
    private const int Vida = 2_000_000_000; // a mesma do arenas.sql; nenhum golpe chega perto

    private static readonly ConditionalWeakTable<Player, object> Avisados = new();

    public void AttackableGotHit(IAttackable attackable, IAttacker attacker, HitInfo hitInfo)
    {
        if (attackable is not Destructible { Definition.Number: Numero } boneco)
        {
            return;
        }

        boneco.Health = Vida;
        if ((attacker as Player ?? (attacker as IPlayerSurrogate)?.Owner) is { } player && Avisados.TryAdd(player, player))
        {
            _ = Task.Run(async () =>
            {
                try
                {
                    await player.ShowBlueMessageAsync("Boneco de treino: não morre e não dá experiência nem itens. Aqui ninguém pode atacar você.").ConfigureAwait(false);
                }
                catch (Exception ex)
                {
                    player.Logger.LogDebug(ex, "Aviso do boneco de treino não chegou a {player}.", player);
                }
            });
        }
    }

    public void CheckAttack(Player attacker, Player defender, CancelEventArgs eventArgs)
    {
        if (attacker.CurrentMap?.Definition.Number == Lorencia && (Dentro(attacker.Position) || Dentro(defender.Position)))
        {
            eventArgs.Cancel = true;
        }
    }

    private static bool Dentro(Point p) => p.X is >= 138 and <= 147 && p.Y is >= 152 and <= 161;
}
