// O que o jogo mostra na tela e só o servidor sabe: a poção automática, no botão do inventário, e o tempo de MU Helper que resta, no painel
// dele. Vai no pacote 0x82 com o código 17, que só o nosso cliente lê (launcher/codigo/pocao.c).
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.GameServer.RemoteView;
using MUnique.OpenMU.PlugIns;

[PlugIn]
[Display(Name = "Poção e MU Helper na tela", Description = "Mostra a poção automática no inventário e o tempo de MU Helper que resta no painel dele.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-564950000018")]
public class NaTela : IPeriodicTaskPlugIn
{
    private const byte Codigo = 17;

    // O cliente refaz as telas quando a janela muda de tamanho, e o que estava nelas some: por isso vai de novo, mesmo igual.
    private static readonly TimeSpan DeNovo = TimeSpan.FromSeconds(10);
    private static readonly ConditionalWeakTable<Player, Ultimo> Ultimos = new();

    public static async ValueTask MandarAsync(Player player)
    {
        if (player is not RemotePlayer || player.Account is null || player.SelectedCharacter is null || player.PlayerState.CurrentState != PlayerState.EnteredWorld)
        {
            return;
        }

        var (minutos, horas) = await HorasDoHelper.NumerosAsync(player).ConfigureAwait(false);
        var limite = await PocaoAutomatica.LimiteAsync(player).ConfigureAwait(false);
        var agora = (Vip.Ativo(player), limite, minutos, horas);
        var ultimo = Ultimos.GetOrCreateValue(player);
        if (ultimo.Estado == agora && Environment.TickCount64 - ultimo.Quando < DeNovo.TotalMilliseconds)
        {
            return;
        }

        (ultimo.Estado, ultimo.Quando) = (agora, Environment.TickCount64);
        await Baus.MandarATelaAsync(player, Codigo, (byte)(agora.Item1 ? 1 : 0), (byte)limite, (byte)minutos, (byte)(minutos >> 8), (byte)horas).ConfigureAwait(false);
    }

    /// <summary>O OpenMU chama a cada segundo, uma vez por servidor.</summary>
    public async ValueTask ExecuteTaskAsync(GameContext gameContext)
    {
        foreach (var player in await gameContext.GetPlayersAsync().ConfigureAwait(false))
        {
            try
            {
                await MandarAsync(player).ConfigureAwait(false);
            }
            catch (Exception e)
            {
                // Um jogador saindo no meio não pode parar os outros.
                player.Logger.LogWarning(e, "Na tela: estado não enviado.");
            }
        }
    }

    public void ForceStart()
    {
        // Roda sozinho.
    }

    private sealed class Ultimo
    {
        public (bool Vip, int Limite, int Minutos, int Horas) Estado { get; set; }

        public long Quando { get; set; } = long.MinValue / 2;
    }
}
