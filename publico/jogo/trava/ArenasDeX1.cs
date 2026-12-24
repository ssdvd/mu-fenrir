// Arenas de Lorencia, no fosso. A aberta fica encostada na margem de fora: entra-se andando, e lá dentro o PvP é livre e sem PK.
// As duas de x1 são ilhas, uma de cada lado da ponte sul. São as duas primeiras salas do duelo do OpenMU
// (publico/backup/arenas.sql); as outras duas continuam na Arena de Duelo. O desenho das ilhas é do cliente (launcher/arenas.py), com as
// mesmas casas daqui: testes/testar_arenas.py confere. O fosso em volta é bloqueado, então só entra quem o duelo leva.
namespace Fenrir.Trava;

using System.ComponentModel;
using System.ComponentModel.DataAnnotations;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.DataModel.Configuration;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.MiniGames;
using MUnique.OpenMU.GameLogic.PlayerActions.Duel;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.GameLogic.Views.Duel;
using MUnique.OpenMU.GameServer.MessageHandler;
using MUnique.OpenMU.Network.Packets.ClientToServer;
using MUnique.OpenMU.Network.PlugIns;
using MUnique.OpenMU.Pathfinding;
using MUnique.OpenMU.PlugIns;

[PlugIn]
[Display(Name = "Arenas de x1 em Lorencia", Description = "Abre o chão das duas arenas, encerra o duelo de quem sai delas e tira quem ficou lá sem duelo.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-583141524531")]
public class ArenasDeX1 : IObjectAddedToMapPlugIn
{
    internal const short Mapa = 0;

    // Cada ilha tem 10 por 10 casas; ficam de fora os cantos (bandeiras e estátuas) e as duas casas da fogueira.
    private static readonly (byte StartX, byte StartY, byte EndX, byte EndY)[] Livres =
    [
        (158, 113, 167, 120), (159, 121, 166, 121), (159, 112, 161, 112), (164, 112, 166, 112), // azul
        (158, 134, 167, 141), (159, 133, 166, 133), (159, 142, 161, 142), (164, 142, 166, 142), // dourada
        (158, 147, 167, 158), (159, 146, 166, 146), (159, 159, 166, 159), // aberta: a passagem de três casas até a margem já é livre no mapa
    ];

    internal static bool Dentro(Point p) => p.X is >= 158 and <= 167 && p.Y is (>= 112 and <= 121) or (>= 133 and <= 142);

    internal static bool NaAberta(Point p) => p.X is >= 158 and <= 167 && p.Y is >= 146 and <= 159;

    internal static bool NaAberta(Player p) => p.CurrentMap?.Definition.Number == Mapa && NaAberta(p.Position);

    public async ValueTask ObjectAddedToMapAsync(GameMap map, ILocateable addedObject)
    {
        if (map.Definition.Number != Mapa || addedObject is not Player player)
        {
            return;
        }

        foreach (var (x1, y1, x2, y2) in Livres)
        {
            for (var x = x1; x <= x2; x++)
            {
                for (var y = y1; y <= y2; y++)
                {
                    map.Terrain.ApplyTerrainAttribute(x, y, TerrainAttributeType.Blocked, false);
                }
            }
        }

        // O cliente relê o terreno do arquivo a cada entrada no mapa.
        await player.InvokeViewPlugInAsync<IChangeTerrainAttributesViewPlugin>(p =>
            p.ChangeAttributesAsync(TerrainAttributeType.Blocked, false, Livres)).ConfigureAwait(false);

        var dentro = Dentro(player.Position);
        if (player.DuelRoom is { State: DuelState.DuelAccepted or DuelState.DuelStarted } sala && sala.IsDuelist(player)
            && sala.Area.FirstPlayerGate?.Map?.Number == Mapa)
        {
            if (!dentro)
            {
                // Saiu por teleporte ou pergaminho para a própria Lorencia: o OpenMU só encerra quando se troca de mapa.
                await sala.CancelDuelAsync().ConfigureAwait(false);
            }
        }
        else if (dentro && player.DuelRoom is null && player.SelectedCharacter?.CharacterStatus is not CharacterStatus.GameMaster)
        {
            // Caiu do jogo durante a luta e voltou. Fora desta chamada, porque a entrada no mapa ainda não terminou.
            _ = Task.Run(async () =>
            {
                try
                {
                    await Task.Delay(1000).ConfigureAwait(false);
                    if (player.DuelRoom is null && player.CurrentMap == map && Dentro(player.Position))
                    {
                        await player.WarpToSafezoneAsync().ConfigureAwait(false);
                    }
                }
                catch (Exception ex)
                {
                    player.Logger.LogError(ex, "Arenas de x1: não consegui tirar {player} da arena.", player);
                }
            });
        }
    }
}

[PlugIn]
[Display(Name = "Quem acerta quem nas arenas de Lorencia", Description = "No x1, só os dois do duelo, depois da contagem. Na aberta, só quem está dentro dela.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-583141524532")]
public class LutaDoX1 : IPlayerAttackRestrictionPlugIn
{
    public void CheckAttack(Player attacker, Player defender, CancelEventArgs eventArgs)
    {
        if (attacker.CurrentMap?.Definition.Number != ArenasDeX1.Mapa)
        {
            return;
        }

        if (ArenasDeX1.NaAberta(attacker) != ArenasDeX1.NaAberta(defender))
        {
            // Ninguém acerta de fora para dentro, nem de dentro para fora.
            eventArgs.Cancel = true;
        }
        else if ((ArenasDeX1.Dentro(attacker.Position) || ArenasDeX1.Dentro(defender.Position))
            && !(attacker.DuelRoom is { State: DuelState.DuelStarted } sala && sala == defender.DuelRoom && sala.IsDuelist(attacker) && sala.IsDuelist(defender)))
        {
            eventArgs.Cancel = true;
        }
    }
}

[PlugIn]
[Display(Name = "Teleporte nas arenas de x1", Description = "Magia de teleporte não entra nem sai das arenas de Lorencia.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-583141524533")]
public class TeleporteDoX1 : IPlayerTeleportRestrictionPlugIn
{
    public void CheckTeleport(Player player, Point target, CancelEventArgs eventArgs)
    {
        if (player.CurrentMap?.Definition.Number == ArenasDeX1.Mapa && (ArenasDeX1.Dentro(player.Position) != ArenasDeX1.Dentro(target) || ArenasDeX1.NaAberta(player.Position) != ArenasDeX1.NaAberta(target)))
        {
            eventArgs.Cancel = true;
        }
    }
}

[PlugIn]
[Display(Name = "Arena aberta sem PK", Description = "Golpes e mortes entre jogadores dentro da arena aberta de Lorencia não contam para PK nem abrem legítima defesa.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-583141524536")]
public class ArenaAbertaSemPk : IPlayerKillPenaltyExemptionPlugIn
{
    public void CheckExemption(Player attacker, Player defender, PlayerKillPenaltyExemptionArgs eventArgs)
    {
        // Quem morreu continua no lugar até renascer, três segundos depois.
        if (ArenasDeX1.NaAberta(attacker) && ArenasDeX1.NaAberta(defender))
        {
            eventArgs.IsExempted = true;
        }
    }
}

[PlugIn]
[Display(Name = "Aviso da arena aberta", Description = "Avisa no chat quem entra andando na arena aberta de Lorencia.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-583141524537")]
public class AvisoDaArenaAberta : IAttackableMovedPlugIn
{
    private static readonly ConditionalWeakTable<Player, object> LaDentro = new();

    public void AttackableMoved(IAttackable attackable)
    {
        if (attackable is not Player player)
        {
            return;
        }

        if (!ArenasDeX1.NaAberta(player))
        {
            LaDentro.Remove(player);
        }
        else if (LaDentro.TryAdd(player, player))
        {
            _ = Task.Run(async () =>
            {
                try
                {
                    await player.ShowBlueMessageAsync("Arena aberta: PvP livre, sem PK. Segure Ctrl e clique para atacar.").ConfigureAwait(false);
                }
                catch (Exception ex)
                {
                    player.Logger.LogDebug(ex, "Aviso da arena aberta não chegou a {player}.", player);
                }
            });
        }
    }
}

/// <summary>O começo do duelo, igual para o convite (tecla D) e para a fila do Mestre das Arenas.</summary>
internal static class Duelos
{
    private static readonly MethodInfo Conferir = typeof(DuelActions).GetMethod("CheckIfDuelCanBeStartedAsync", BindingFlags.NonPublic | BindingFlags.Static)
        ?? throw new MissingMethodException("O DuelActions do OpenMU mudou: reveja a classe Duelos.");

    /// <summary>As regras do OpenMU: mapa, nível, Zen, PK, guerra de guildas, janela aberta. O motivo da recusa vai para o primeiro.</summary>
    public static ValueTask<bool> PodemAsync(Player player, Player outro) => (ValueTask<bool>)Conferir.Invoke(null, [player, outro])!;

    public static async ValueTask ComecarAsync(DuelRoom sala, Player desafiante, Player desafiado, ExitGate primeira, ExitGate segunda)
    {
        var entrada = desafiado.GameContext.Configuration.DuelConfiguration?.EntranceFee ?? 0;
        desafiado.TryRemoveMoney(entrada);
        desafiante.TryRemoveMoney(entrada);
        sala.State = DuelState.DuelAccepted;
        await desafiante.WarpToAsync(primeira).ConfigureAwait(false);
        await desafiado.WarpToAsync(segunda).ConfigureAwait(false);

        _ = Task.Run(async () =>
        {
            // Se alguém não carregar a tempo, o próprio duelo se cancela e devolve a sala.
            for (var i = 0; i < 120 && (desafiado.CurrentMap is null || desafiante.CurrentMap is null); i++)
            {
                await Task.Delay(250).ConfigureAwait(false);
            }

            await sala.RunDuelAsync().ConfigureAwait(false);
        });
    }
}

/// <summary>
/// No lugar da resposta original, que o arenas.sql desliga. O duelo do OpenMU começa a contar logo depois de mover os dois e se cancela se um
/// deles ainda estiver carregando o mapa; vindo de outro mapa ele espera, mas de Lorencia para Lorencia não. Aqui ele espera sempre.
/// </summary>
[PlugIn]
[Display(Name = "Resposta do duelo", Description = "Leva os dois para a arena e começa quando ambos carregaram o mapa.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-583141524534")]
[BelongsToGroup(0xAA)]
public class RespostaDoDuelo : ISubPacketHandlerPlugIn
{
    private readonly DuelActions _original = new();

    public bool IsEncryptionExpected => false;

    public byte Key => DuelStartResponse.SubCode;

    public async ValueTask HandlePacketAsync(Player player, Memory<byte> packet)
    {
        if (packet.Length < DuelStartResponse.Length)
        {
            return;
        }

        DuelStartResponse resposta = packet;
        var (aceitou, id, nome) = (resposta.Response, resposta.PlayerId, resposta.PlayerName);
        if (await player.GetObservingPlayerWithIdAsync(id).ConfigureAwait(false) is not { } desafiante || desafiante.Name != nome)
        {
            return;
        }

        if (!aceitou || player.DuelRoom is not { State: DuelState.DuelRequested } sala || sala != desafiante.DuelRoom || sala.Requester != desafiante
            || sala.Area is not { FirstPlayerGate: { } primeira, SecondPlayerGate: { } segunda }
            || !await Duelos.PodemAsync(player, desafiante).ConfigureAwait(false))
        {
            // Recusa, pedido vencido ou alguém que não pode duelar: o original responde.
            await this._original.HandleDuelResponseAsync(player, desafiante, aceitou).ConfigureAwait(false);
            return;
        }

        await Duelos.ComecarAsync(sala, desafiante, player, primeira, segunda).ConfigureAwait(false);
    }
}

[PlugIn]
[Display(Name = "Pedidos de duelo sem resposta", Description = "Depois de um minuto, o pedido de duelo sem resposta vence e a arena fica livre.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-583141524535")]
public class PedidosDeDuelo : IPeriodicTaskPlugIn
{
    private static readonly TimeSpan Validade = TimeSpan.FromMinutes(1);

    public async ValueTask ExecuteTaskAsync(GameContext gameContext)
    {
        var salas = gameContext.DuelRoomManager;
        for (byte i = 0; i < salas.MaxRoomCount; i++)
        {
            if (salas.GetRoomByIndex(i) is { State: DuelState.DuelRequested } sala && DateTime.UtcNow - sala.CreatedAt > Validade)
            {
                await sala.ResetAndDisposeAsync(DuelStartResult.Refused).ConfigureAwait(false);
            }
        }
    }

    public void ForceStart()
    {
        // Roda sozinho.
    }
}
