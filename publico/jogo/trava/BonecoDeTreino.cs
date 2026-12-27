// Bonecos de treino de Lorencia, pedido do David em 2026-12-27: três, no pátio da cidade, ao lado do portão da arena dourada. Servem para treinar o
// combo: não morrem, não atacam e não dão nada, porque XP, Zen, itens, Pontos Goblin e missões só vêm de morte.
// O combo do OpenMU só conta fora da zona segura, e o pátio inteiro é seguro. Aqui o chão em volta deles deixa de ser, mas ninguém acerta outro
// jogador lá dentro, e monstro não chega, porque em toda a volta continua seguro. O monstro 700 e os lugares entram pelo arenas.sql, e a
// aparência sai de docs/design/gerar-boneco.py. Mudou o lugar? Mude nos dois e no guia. testes/testar_boneco.py confere.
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
public class BonecoDeTreino : IObjectAddedToMapPlugIn, IAttackableGotHitPlugIn, IPlayerAttackRestrictionPlugIn
{
    private const short Numero = 700, Lorencia = 0;
    private const int Vida = 2_000_000_000; // a mesma do arenas.sql; nenhum golpe chega perto

    private static readonly (byte StartX, byte StartY, byte EndX, byte EndY)[] Patio = [(143, 131, 151, 138)];
    private static readonly ConditionalWeakTable<Player, object> Avisados = new();

    public async ValueTask ObjectAddedToMapAsync(GameMap map, ILocateable addedObject)
    {
        if (map.Definition.Number != Lorencia || addedObject is not Player player)
        {
            return;
        }

        // Quem chega primeiro abre para todos; repetir não muda nada. O cliente relê o terreno do arquivo a cada entrada no mapa.
        foreach (var (x1, y1, x2, y2) in Patio)
        {
            for (var x = x1; x <= x2; x++)
            {
                for (var y = y1; y <= y2; y++)
                {
                    map.Terrain.ApplyTerrainAttribute(x, y, TerrainAttributeType.Safezone, false);
                }
            }
        }

        await player.InvokeViewPlugInAsync<IChangeTerrainAttributesViewPlugin>(p =>
            p.ChangeAttributesAsync(TerrainAttributeType.Safezone, false, Patio)).ConfigureAwait(false);
    }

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
        if (attacker.CurrentMap?.Definition.Number == Lorencia && (NoPatio(attacker.Position) || NoPatio(defender.Position)))
        {
            eventArgs.Cancel = true;
        }
    }

    private static bool NoPatio(Point p) => Patio.Any(a => p.X >= a.StartX && p.X <= a.EndX && p.Y >= a.StartY && p.Y <= a.EndY);
}
