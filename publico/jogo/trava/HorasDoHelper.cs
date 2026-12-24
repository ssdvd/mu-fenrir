// Limite diário do MU Helper por conta: 8 horas, ou 16 com VIP, contando junto o tempo do /offlevel. O dia vira à meia-noite de Brasília.
// O tempo usado fica no banco (vip.helper, em vip.sql), gravado a cada minuto e quando o helper para.
namespace Fenrir.Trava;

using System.Collections.Concurrent;
using System.ComponentModel.DataAnnotations;
using System.Diagnostics;
using System.Runtime.InteropServices;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.Attributes;
using MUnique.OpenMU.GameLogic.Offline;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.Persistence;
using MUnique.OpenMU.PlugIns;

[PlugIn]
[Display(Name = "Horas de MU Helper", Description = "Limita o MU Helper e o /offlevel a 8 horas por dia e por conta, ou 16 com VIP.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-564950000008")]
public class HorasDoHelper : IPeriodicTaskPlugIn
{
    private static readonly TimeSpan Normal = TimeSpan.FromHours(8);
    private static readonly TimeSpan DoVip = TimeSpan.FromHours(16);
    private static readonly TimeSpan EntreGravacoes = TimeSpan.FromMinutes(1);
    private static readonly TimeSpan AvisoAntes = TimeSpan.FromMinutes(15);

    // Por conta, para os dois servidores: a mesma conta pode sair de um e entrar no outro.
    private static readonly ConcurrentDictionary<Guid, Uso> Usos = new();

    private static DateOnly Hoje => DateOnly.FromDateTime(DateTime.UtcNow.AddHours(-3));

    public static async ValueTask<string> RestaAsync(Player player)
    {
        var uso = await DeAsync(player).ConfigureAwait(false);
        var limite = Limite(player);
        return $"MU Helper hoje: resta {Tempo(limite - uso.Tempo)} de {limite.TotalHours:0} h, contando o /offlevel.";
    }

    /// <summary>Minutos que restam hoje e horas do dia, para o painel do MU Helper (NaTela.cs).</summary>
    public static async ValueTask<(int Minutos, int Horas)> NumerosAsync(Player player)
    {
        var uso = await DeAsync(player).ConfigureAwait(false);
        var limite = Limite(player);
        return (Minutos(limite - uso.Tempo), (int)limite.TotalHours);
    }

    /// <summary>O OpenMU chama a cada segundo, uma vez por servidor.</summary>
    public async ValueTask ExecuteTaskAsync(GameContext gameContext)
    {
        foreach (var player in await gameContext.GetPlayersAsync().ConfigureAwait(false))
        {
            try
            {
                await ContarAsync(player).ConfigureAwait(false);
            }
            catch (Exception e)
            {
                // Um jogador saindo no meio da conta não pode parar o relógio dos outros.
                player.Logger.LogWarning(e, "Horas de MU Helper: tempo não contado.");
            }
        }
    }

    public void ForceStart()
    {
        // Não há o que adiantar.
    }

    private static TimeSpan Limite(Player player) => Vip.Ativo(player) ? DoVip : Normal;

    private static int Minutos(TimeSpan resta) => Math.Max(0, (int)Math.Ceiling(resta.TotalMinutes));

    private static string Tempo(TimeSpan resta)
    {
        var minutos = Minutos(resta);
        return minutos < 60 ? $"{minutos} min" : minutos % 60 == 0 ? $"{minutos / 60} h" : $"{minutos / 60} h {minutos % 60} min";
    }

    private static async ValueTask ContarAsync(Player player)
    {
        if (player.Account is not { } conta || player.SelectedCharacter is null)
        {
            return;
        }

        var foraDoJogo = player.GetType() == typeof(OfflinePlayer);
        if (!foraDoJogo && !(player.Attributes?[Stats.IsMuHelperActive] > 0))
        {
            if (Usos.TryGetValue(conta.GetId(), out var parado) && parado.Ultima is not null)
            {
                parado.Ultima = null;
                await GravarAsync(player, parado).ConfigureAwait(false);
            }

            return;
        }

        var uso = await DeAsync(player).ConfigureAwait(false);
        var agora = Stopwatch.GetTimestamp();
        var comecou = uso.Ultima is null;
        if (uso.Ultima is { } ultima)
        {
            uso.Tempo += Stopwatch.GetElapsedTime(ultima, agora);
        }

        uso.Ultima = agora;
        var limite = Limite(player);
        if (uso.Tempo >= limite)
        {
            uso.Ultima = null;
            await GravarAsync(player, uso).ConfigureAwait(false);
            if (foraDoJogo)
            {
                player.Logger.LogInformation("Horas de MU Helper: {Conta} usou as {Horas} h de hoje e saiu do offlevel.", conta.LoginName, limite.TotalHours);
                await player.GameContext.OfflinePlayerManager.StopAsync(conta.LoginName).ConfigureAwait(false);
                return;
            }

            await player.MuHelper.StopAsync().ConfigureAwait(false);
            var mais = Vip.Ativo(player) ? string.Empty : $" Com VIP são {DoVip.TotalHours:0}.";
            await player.ShowBlueMessageAsync($"Você usou as {limite.TotalHours:0} horas de MU Helper de hoje. Ele volta à meia-noite.{mais}").ConfigureAwait(false);
            return;
        }

        // Quem liga já no fim vê o tempo na mensagem do começo: o aviso é para quem passa dos 15 minutos com ele ligado. O VIP comprado
        // no meio dá mais horas, e o aviso volta a valer.
        var noFim = limite - uso.Tempo <= AvisoAntes;
        var avisar = noFim && !uso.Avisado && !comecou && !foraDoJogo;
        uso.Avisado = noFim;
        if (avisar)
        {
            await player.ShowBlueMessageAsync($"Faltam {Tempo(limite - uso.Tempo)} de MU Helper hoje. Ele volta à meia-noite.").ConfigureAwait(false);
        }

        if (comecou && !foraDoJogo)
        {
            await player.ShowBlueMessageAsync(await RestaAsync(player).ConfigureAwait(false)).ConfigureAwait(false);
        }

        if (uso.Tempo - uso.Gravado >= EntreGravacoes)
        {
            await GravarAsync(player, uso).ConfigureAwait(false);
        }
    }

    private static async ValueTask<Uso> DeAsync(Player player)
    {
        var id = player.Account!.GetId();
        var hoje = Hoje;
        if (Usos.TryGetValue(id, out var uso))
        {
            if (uso.Dia != hoje)
            {
                (uso.Dia, uso.Tempo, uso.Gravado) = (hoje, TimeSpan.Zero, TimeSpan.Zero);
            }

            return uso;
        }

        var gravado = TimeSpan.FromSeconds(await BancoDaLoja.LerAsync("select segundos from vip.helper where conta = $1 and dia = $2", id, hoje).ConfigureAwait(false) as int? ?? 0);
        return Usos.GetOrAdd(id, new Uso { Dia = hoje, Tempo = gravado, Gravado = gravado });
    }

    private static async ValueTask GravarAsync(Player player, Uso uso)
    {
        await BancoDaLoja.LerAsync(
            """
            insert into vip.helper as h (conta, dia, segundos) values ($1, $2, $3)
            on conflict (conta) do update set dia = excluded.dia, segundos = excluded.segundos
            """,
            player.Account!.GetId(),
            uso.Dia,
            (int)uso.Tempo.TotalSeconds).ConfigureAwait(false);
        uso.Gravado = uso.Tempo;
    }

    private sealed class Uso
    {
        public DateOnly Dia { get; set; }

        public TimeSpan Tempo { get; set; }

        public TimeSpan Gravado { get; set; }

        /// <summary>Gets or sets a value indicating whether o aviso dos últimos minutos já saiu.</summary>
        public bool Avisado { get; set; }

        /// <summary>Gets or sets o instante da última conta, ou nulo com o helper parado.</summary>
        public long? Ultima { get; set; }
    }
}
