// Pontos Goblin só para quem está caçando, decidido pelo David em 2026-12-26. O do OpenMU contava o tempo parado na cidade; ele fica desligado no vip.sql.
// Conta o minuto de quem matou um monstro nos últimos cinco, na mão ou com o MU Helper, no mapa ou em evento. Quem está em grupo por perto conta junto,
// para a Elfa que só ajuda não ficar sem. O /offlevel segue sem dar pontos, como antes. Parar não perde o que já contou: o relógio só espera.
namespace Fenrir.Trava;

using System.Collections.Concurrent;
using System.ComponentModel.DataAnnotations;
using System.Runtime.InteropServices;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.NPC;
using MUnique.OpenMU.GameLogic.Offline;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.Persistence;
using MUnique.OpenMU.PlugIns;

public class ConfiguracaoDosPontosPorCaca
{
    [Display(Name = "Pontos", Description = "Pontos Goblin a cada período de caça.")]
    public int Pontos { get; set; } = 100;

    [Display(Name = "Minutos de caça", Description = "Quanto tempo de caça rende os pontos.")]
    public double Minutos { get; set; } = 60;

    [Display(Name = "Minutos sem matar", Description = "Depois deste tempo sem matar nenhum monstro, o relógio espera.")]
    public double SemMatar { get; set; } = 5;
}

[PlugIn]
[Display(Name = "Pontos Goblin por caça", Description = "Dá Pontos Goblin pelo tempo caçando, sozinho ou em grupo. Parado não conta.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-474F424C494E")]
public class PontosPorCaca : IPeriodicTaskPlugIn, IAttackableGotKilledPlugIn, ISupportCustomConfiguration<ConfiguracaoDosPontosPorCaca>, ISupportDefaultCustomConfiguration
{
    private const int Perto = 18; // casas entre quem matou e o companheiro de grupo
    private static readonly TimeSpan MaiorPasso = TimeSpan.FromSeconds(10); // o OpenMU chama a cada segundo; um engasgo não vira tempo de caça

    // Por conta, para os dois servidores. Sair e voltar ao jogo não zera; reiniciar o servidor, sim.
    private static readonly ConcurrentDictionary<Guid, Caca> Cacas = new();

    public ConfiguracaoDosPontosPorCaca? Configuration { get; set; } = new();

    public object CreateDefaultConfig() => new ConfiguracaoDosPontosPorCaca();

    public void ForceStart()
    {
        // Não há o que adiantar.
    }

    public ValueTask AttackableGotKilledAsync(IAttackable killed, IAttacker? killer)
    {
        if (killed is Monster { SummonedBy: null } && (killer as Player ?? (killer as IPlayerSurrogate)?.Owner) is { } player)
        {
            Marcar(player);
            foreach (var outro in player.Party?.PartyList.OfType<Player>().ToList() ?? [])
            {
                if (outro != player && outro.CurrentMap == player.CurrentMap && outro.IsInRange(player.Position, Perto))
                {
                    Marcar(outro);
                }
            }
        }

        return ValueTask.CompletedTask;
    }

    public async ValueTask ExecuteTaskAsync(GameContext gameContext)
    {
        var regras = this.Configuration ?? new();
        var agora = DateTime.UtcNow;
        foreach (var player in await gameContext.GetPlayersAsync().ConfigureAwait(false))
        {
            if (player is OfflinePlayer || player.Account is not { } conta || !Cacas.TryGetValue(conta.GetId(), out var caca))
            {
                continue;
            }

            var passo = agora - caca.Visto;
            caca.Visto = agora;
            if (agora - caca.Morte > TimeSpan.FromMinutes(regras.SemMatar))
            {
                continue;
            }

            caca.Tempo += passo > MaiorPasso ? MaiorPasso : passo;
            if (caca.Tempo >= TimeSpan.FromMinutes(regras.Minutos))
            {
                caca.Tempo = TimeSpan.Zero;
                await DarAsync(player, regras.Pontos).ConfigureAwait(false);
            }
        }
    }

    private static void Marcar(Player player)
    {
        if (player is not OfflinePlayer && player.Account is { } conta)
        {
            var agora = DateTime.UtcNow;
            Cacas.GetOrAdd(conta.GetId(), _ => new Caca { Visto = agora }).Morte = agora;
        }
    }

    private static async ValueTask DarAsync(Player player, int pontos)
    {
        try
        {
            await player.RunPersistenceExclusiveAsync(() =>
            {
                player.Account!.GoblinPoints = (int)Math.Min((long)player.Account.GoblinPoints + pontos, int.MaxValue);
                return ValueTask.CompletedTask;
            }).ConfigureAwait(false);
            await player.ShowBlueMessageAsync($"Você ganhou {pontos} Pontos Goblin pelo tempo de caça.").ConfigureAwait(false);
        }
        catch (Exception e)
        {
            player.Logger.LogError(e, "Pontos por caça: falha ao dar os pontos de {Personagem}.", player.Name);
        }
    }

    private sealed class Caca
    {
        public DateTime Morte { get; set; }

        public DateTime Visto { get; set; }

        public TimeSpan Tempo { get; set; }
    }
}
