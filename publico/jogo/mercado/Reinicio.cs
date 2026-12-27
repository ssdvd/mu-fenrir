// O jogo lê o banco uma vez só, na subida. Numa versão nova, o mu-online-backup acaba de preparar o banco com o jogo já de pé: ele então
// marca em site.preparo que o jogo precisa ler de novo, e este serviço o desliga por bem, salvando quem estiver dentro. O Docker sobe de novo.
// Ele também atende o pedido de parar do Docker (deploy, restart). O OpenMU 0.10.1 ignora esse pedido e era morto à força depois de 10 segundos.
namespace Fenrir.Mercado;

using System.Diagnostics;
using System.Net.Sockets;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Npgsql;

public class Reinicio(IServiceProvider servicos, IHostApplicationLifetime vida, ILogger<Reinicio> logger) : BackgroundService
{
    // As portas do Odin e do Thor só abrem no fim da subida. Desligar antes disso cortaria a carga do jogo pelo meio.
    private static readonly int[] Portas = [45902, 45904];

    public override Task StartAsync(CancellationToken parar)
    {
        // Em outra tarefa: o StopAsync espera este serviço acabar, e quem pediu para parar pode estar esperando por aqui.
        vida.ApplicationStopping.Register(() => _ = Task.Run(this.DesligarAsync));
        return base.StartAsync(parar);
    }

    private async Task DesligarAsync()
    {
        try
        {
            // Para os servidores do jogo, que tiram os jogadores e salvam cada um.
            await servicos.GetRequiredService<IHost>().StopAsync().ConfigureAwait(false);
            logger.LogWarning("Jogo parado.");
        }
        catch (Exception e)
        {
            logger.LogError(e, "Falha ao parar o jogo.");
        }

        Environment.Exit(0);
    }

    protected override async Task ExecuteAsync(CancellationToken parar)
    {
        var subida = Process.GetCurrentProcess().StartTime.ToUniversalTime();
        while (!await NoArAsync(parar).ConfigureAwait(false))
        {
            await Task.Delay(TimeSpan.FromSeconds(3), parar).ConfigureAwait(false);
        }

        while (true)
        {
            try
            {
                await using var comando = Banco.Comando(
                    "select exists (select from site.preparo where reiniciar and quando > $1)", new NpgsqlParameter { Value = subida });
                if (await comando.ExecuteScalarAsync(parar).ConfigureAwait(false) is true)
                {
                    logger.LogWarning("O banco foi preparado para uma versão nova depois da subida: reiniciando o jogo.");
                    vida.StopApplication();
                    return;
                }
            }
            catch (PostgresException e) when (e.SqlState == PostgresErrorCodes.UndefinedTable)
            {
                // Banco novo, ainda sem preparo.
            }
            catch (Exception e) when (e is not OperationCanceledException)
            {
                logger.LogWarning(e, "Não deu para ver se o jogo precisa reiniciar. Tenta de novo.");
            }

            await Task.Delay(TimeSpan.FromSeconds(5), parar).ConfigureAwait(false);
        }
    }

    private static async Task<bool> NoArAsync(CancellationToken parar)
    {
        try
        {
            foreach (var porta in Portas)
            {
                using var conexao = new TcpClient();
                await conexao.ConnectAsync("127.0.0.1", porta, parar).ConfigureAwait(false);
            }

            return true;
        }
        catch (SocketException)
        {
            return false;
        }
    }
}
