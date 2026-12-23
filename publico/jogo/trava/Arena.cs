// Arena: portas dos cercados e renascimento no lugar da morte.
// Portas dos cercados da Arena. No desenho do mapa cada cercado tem uma porta aberta, mas o terreno nela é bloqueado, no servidor
// e no cliente, e ninguém entrava. Aqui o servidor libera as casas da porta e avisa o cliente de cada um que chega ao mapa: o
// cliente relê o terreno do arquivo a cada entrada e guarda os avisos até terminar de carregar. Os spots estão em spots.sql.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Runtime.InteropServices;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.MiniGames;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.PlugIns;
using MUnique.OpenMU.DataModel.Configuration;

[PlugIn]
[Display(Name = "Portas dos cercados da Arena", Description = "Libera a passagem para dentro dos cercados da Arena.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D555241524E")]
public class Arena : IObjectAddedToMapPlugIn
{
    internal const short Mapa = 6;

    private static readonly (byte StartX, byte StartY, byte EndX, byte EndY)[] Portas =
    [
        (16, 38, 16, 39), (35, 38, 35, 39), (53, 38, 53, 39),
        (16, 56, 16, 57), (35, 56, 35, 57), (53, 56, 53, 57),
        (16, 74, 16, 75), (35, 74, 35, 75), (53, 81, 53, 82),
        (16, 86, 17, 87), (29, 86, 30, 86),
    ];

    public async ValueTask ObjectAddedToMapAsync(GameMap map, ILocateable addedObject)
    {
        if (map.Definition.Number != Mapa || addedObject is not Player player)
        {
            return;
        }

        foreach (var (x1, y1, x2, y2) in Portas)
        {
            for (var x = x1; x <= x2; x++)
            {
                for (var y = y1; y <= y2; y++)
                {
                    map.Terrain.ApplyTerrainAttribute(x, y, TerrainAttributeType.Blocked, false);
                }
            }
        }

        await player.InvokeViewPlugInAsync<IChangeTerrainAttributesViewPlugin>(p =>
            p.ChangeAttributesAsync(TerrainAttributeType.Blocked, false, Portas)).ConfigureAwait(false);
    }
}

[PlugIn]
[Display(Name = "Renascer na Arena", Description = "Quem morre na Arena renasce no mesmo lugar, e não na cidade.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D555241524D")]
public class RenascerNaArena : IPlayerSpawnGateSelectionPlugIn
{
    public ValueTask SelectSpawnGateAsync(Player player, SpawnGateSelectionArgs args)
    {
        // Duelo e futebol de guilda também passam pela Arena e escolhem o próprio lugar. Vivo, vale o caminho normal para a cidade.
        if (args.Gate is null && !player.IsAlive && player.DuelRoom is null && player.GuildWarContext is null
            && player.CurrentMap?.Definition is { Number: Arena.Mapa } mapa)
        {
            var (x, y) = (player.Position.X, player.Position.Y);
            args.Gate = new ExitGate { Map = mapa, X1 = x, Y1 = y, X2 = x, Y2 = y };
        }

        return ValueTask.CompletedTask;
    }
}
