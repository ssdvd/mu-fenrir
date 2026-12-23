// Fila de entrada: a conferência da senha é o que mais pesa no jogo, e muita gente entrando junta trava quem já está jogando.
// Vale para Odin e Thor somados. Com pouca gente ninguém espera. O cliente não tem prazo no login comum; na reconexão automática
// desiste em 10 s e tenta de novo, por isso quem já saiu é pulado sem gastar a vez.
namespace Fenrir.Trava;

using System.Diagnostics;
using System.Runtime.CompilerServices;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameServer.RemoteView;
using MUnique.OpenMU.Network;

internal static class Fila
{
    private const int AoMesmoTempo = 2;
    private static readonly TimeSpan Intervalo = TimeSpan.FromMilliseconds(250); // no máximo 4 entradas por segundo
    private static readonly TimeSpan VagaNoMaximo = TimeSpan.FromSeconds(5); // um login travado não segura a fila

    private static readonly SemaphoreSlim Vagas = new(AoMesmoTempo);
    private static readonly Lock Trinco = new();
    private static long _proxima;

    public static async ValueTask EntrarAsync(Player player, Func<ValueTask> login)
    {
        var chegada = Stopwatch.GetTimestamp();
        await Vagas.WaitAsync().ConfigureAwait(false);
        Task entrada;
        try
        {
            if (player is RemotePlayer remoto && Conexao(remoto) is not { Connected: true })
            {
                player.Logger.LogInformation("Fila de entrada: saiu antes da vez.");
                return;
            }

            await Task.Delay(ProximaVez()).ConfigureAwait(false);
            var espera = Stopwatch.GetElapsedTime(chegada);
            if (espera > TimeSpan.FromSeconds(1))
            {
                player.Logger.LogInformation("Fila de entrada: esperou {Segundos:0.0} s.", espera.TotalSeconds);
            }

            entrada = login().AsTask();
            await Task.WhenAny(entrada, Task.Delay(VagaNoMaximo)).ConfigureAwait(false);
        }
        finally
        {
            Vagas.Release();
        }

        await entrada.ConfigureAwait(false);
    }

    private static TimeSpan ProximaVez()
    {
        lock (Trinco)
        {
            var agora = Stopwatch.GetTimestamp();
            var vez = Math.Max(agora, _proxima);
            _proxima = vez + (long)(Intervalo.TotalSeconds * Stopwatch.Frequency);
            return Stopwatch.GetElapsedTime(agora, vez);
        }
    }

    [UnsafeAccessor(UnsafeAccessorKind.Method, Name = "get_Connection")]
    private static extern IConnection? Conexao(RemotePlayer player);
}
