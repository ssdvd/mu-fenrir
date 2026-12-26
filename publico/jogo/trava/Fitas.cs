// Caixas de fita nos eventos, decidido pelo David em 2026-12-26: a cor é sorteada, e não uma por evento, porque quase ninguém faz o Chaos Castle.
// Blood Castle: uma para cada um que terminou no grupo que devolveu a arma. Devil Square: uma para os quatro primeiros, os mesmos que já ganham
// Zen pela posição. Chaos Castle: duas para o vencedor, para dar motivo de ir. O que há dentro delas está em ConteudoDasCaixas.cs.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Reflection;
using System.Runtime.InteropServices;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.DataModel.Configuration;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.MiniGames;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.GameLogic.Views.Inventory;
using MUnique.OpenMU.PlugIns;

[PlugIn]
[Display(Name = "Fitas dos eventos", Description = "Caixa de fita de cor sorteada para quem vence o Blood Castle, a Devil Square e o Chaos Castle.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-464954415331")]
public class Fitas : IMiniGameEndedPlugIn
{
    private const int DoChaosCastle = 2, PremiadosDaDevilSquare = 4;

    private static readonly (short Numero, int Chance, string Nome)[] Cores = [(32, 50, "Vermelha"), (33, 35, "Verde"), (34, 15, "Azul")];

    // A posição na Devil Square é interna do OpenMU (0.10.1). Se ele mudar, o plugin não carrega e o teste acusa (testes/testar_caixas.py).
    private static readonly FieldInfo Placar = typeof(DevilSquareContext).GetField("_highScoreTable", BindingFlags.Instance | BindingFlags.NonPublic)
        ?? throw new InvalidOperationException("O placar da Devil Square mudou de lugar no OpenMU.");

    /// <summary>A cor da vez, para o testes/fases medir as chances.</summary>
    public static short SortearCor() => ConteudoDasCaixas.Sorteada(Cores, c => c.Chance).Numero;

    public async ValueTask MiniGameEndedAsync(MiniGameContext miniGame, Player? winner, IReadOnlyCollection<Player> finishers)
    {
        IEnumerable<Player> premiados = miniGame.Definition.Type switch
        {
            MiniGameType.BloodCastle when winner is not null => finishers.Where(p => p == winner || (winner.Party is { } grupo && p.Party == grupo)),
            MiniGameType.DevilSquare => DaDevilSquare(miniGame, finishers),
            MiniGameType.ChaosCastle when winner is not null => finishers.Where(p => p == winner),
            _ => [],
        };
        var quantas = miniGame.Definition.Type == MiniGameType.ChaosCastle ? DoChaosCastle : 1;
        foreach (var player in premiados.ToList())
        {
            try
            {
                await player.RunPersistenceExclusiveAsync(async () =>
                {
                    for (var i = 0; i < quantas; i++)
                    {
                        await EntregarAsync(player, miniGame.Map).ConfigureAwait(false);
                    }
                }).ConfigureAwait(false);
            }
            catch (Exception e)
            {
                player.Logger.LogError(e, "Fitas: falha no prêmio de {Evento}.", miniGame.Definition.Name);
            }
        }
    }

    // Só quem fez ponto: ficar parado até o fim não dá fita.
    private static IEnumerable<Player> DaDevilSquare(MiniGameContext jogo, IReadOnlyCollection<Player> finishers)
        => (Placar.GetValue(jogo) as IReadOnlyCollection<(string Name, int Score, int BonusExp, int BonusMoney)> ?? [])
            .Where(l => l.Score > 0).Take(PremiadosDaDevilSquare).Select(l => finishers.FirstOrDefault(p => p.Name == l.Name)).OfType<Player>();

    private static async ValueTask EntregarAsync(Player player, GameMap mapa)
    {
        var numero = SortearCor();
        var definicao = player.GameContext.Configuration.Items.First(i => i.Group == 12 && i.Number == numero);
        var fita = new TemporaryItem { Definition = definicao, Durability = 1 };
        var nome = Cores.First(c => c.Numero == numero).Nome;

        // Como o prêmio de item do próprio OpenMU: no inventário e, se ele estiver cheio, no chão ao lado, só para o dono.
        if (player.Inventory is { } inventario && inventario.CheckInvSpace(fita) is { } casa && await inventario.AddItemAsync(casa, fita).ConfigureAwait(false))
        {
            var guardada = inventario.GetItem(casa)!;
            await player.InvokeViewPlugInAsync<IItemAppearPlugIn>(v => v.ItemAppearAsync(guardada)).ConfigureAwait(false);
            await player.ShowBlueMessageAsync($"Você ganhou uma Caixa de Fita {nome}.").ConfigureAwait(false);
            return;
        }

        await mapa.AddAsync(new DroppedItem(fita, player.RandomPosition, mapa, player, player.GetAsEnumerable())).ConfigureAwait(false);
        await player.ShowBlueMessageAsync($"Inventário cheio: a Caixa de Fita {nome} caiu no chão. Pegue antes de sair do evento.").ConfigureAwait(false);
    }
}
