// Bônus de novato: todo personagem criado ganha XP multiplicado por 24 horas do relógio, desde a criação, dentro ou fora do jogo.
// Quando ele acaba é um atributo do próprio personagem, gravado pelo OpenMU junto com o resto dele: em minutos desde 2026, porque o
// atributo é um float e não guarda uma data em segundos. Até a versão 1.5.0 o tempo só corria em jogo, e o atributo tinha os segundos que
// faltavam: um valor desses (até 100.000) vira data na primeira entrada, com o mesmo tempo. A definição entra no banco pelo preparo.sql. Quem já existia não tem o atributo e por isso não ganha nada.
// Multiplicador e horas mudam no painel; as horas valem para os personagens criados depois da mudança.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Globalization;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.AttributeSystem;
using MUnique.OpenMU.DataModel.Configuration;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.Persistence;
using MUnique.OpenMU.PlugIns;

public class ConfiguracaoDoBonus
{
    [Display(Name = "Multiplicador de XP", Description = "2 dobra a experiência, sobre a taxa do servidor.")]
    public double Multiplicador { get; set; } = 2;

    [Display(Name = "Horas", Description = "Quanto dura, no relógio, desde a criação do personagem. Vale para os criados depois da mudança.")]
    public double Horas { get; set; } = 24;
}

[PlugIn]
[Display(Name = "Bônus de novato", Description = "Personagem novo ganha mais XP nas primeiras horas, contadas no relógio.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552424E31")]
public class BonusDeNovato : ICharacterCreatedPlugIn, IExperienceCalculationPlugIn, IPeriodicTaskPlugIn,
    ISupportCustomConfiguration<ConfiguracaoDoBonus>, ISupportDefaultCustomConfiguration
{
    private static readonly Guid Atributo = new("7c0c1e52-54d3-4c0b-9e9e-4d5552424e30"); // o mesmo do preparo.sql
    private static readonly DateTime Comeco = new(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc);
    private const float MaiorTempoAntigo = 100_000;
    private static readonly CultureInfo Brasil = CultureInfo.GetCultureInfo("pt-BR");
    private readonly ConditionalWeakTable<Player, Character> _avisados = new();

    public ConfiguracaoDoBonus? Configuration { get; set; } = new();

    private double Multiplicador => this.Configuration?.Multiplicador ?? 1;

    public object CreateDefaultConfig() => new ConfiguracaoDoBonus();

    public void CharacterCreated(Account account, Character createdCharacter, IContext persistenceContext, GameConfiguration gameConfiguration, ILogger logger)
    {
        if (this.Configuration is not { Horas: > 0 } regras)
        {
            return;
        }

        if (Definicao(gameConfiguration) is not { } definicao)
        {
            logger.LogWarning("Bônus de novato: o atributo não está no banco. Reinicie o jogo depois do \"banco preparado\".");
            return;
        }

        createdCharacter.Attributes.Add(persistenceContext.CreateNew<StatAttribute>(definicao, FimDaqui(regras.Horas * 3600)));
    }

    public ValueTask CalculateExperienceAsync(Player player, ExperienceCalculationArgs args)
    {
        args.Experience *= this.VezesAgora(player);
        return ValueTask.CompletedTask;
    }

    /// <summary>Por quanto o bônus multiplica a XP deste jogador neste momento; 1 sem bônus.</summary>
    public double VezesAgora(Player player) => Falta(player) > 0 ? this.Multiplicador : 1;

    /// <summary>O OpenMU chama a cada segundo, uma vez por servidor.</summary>
    public async ValueTask ExecuteTaskAsync(GameContext gameContext)
    {
        foreach (var player in await gameContext.GetPlayersAsync().ConfigureAwait(false))
        {
            try
            {
                await this.ContarAsync(player).ConfigureAwait(false);
            }
            catch (Exception ex)
            {
                // Um jogador saindo no meio da conta não pode parar o relógio dos outros.
                player.Logger.LogWarning(ex, "Bônus de novato: tempo não contado.");
            }
        }
    }

    public void ForceStart()
    {
        // Não há o que adiantar: o tempo corre sozinho.
    }

    private static AttributeDefinition? Definicao(GameConfiguration configuracao) => configuracao.Attributes.FirstOrDefault(a => a.Id == Atributo);

    private static float FimDaqui(double segundos) => (float)Math.Ceiling((DateTime.UtcNow.AddSeconds(segundos) - Comeco).TotalMinutes);

    /// <summary>O atributo como está gravado, ou 0 se o personagem não tem bônus.</summary>
    private static float Gravado(Player player)
        => player.Attributes is { } atributos && Definicao(player.GameContext.Configuration) is { } definicao && atributos[definicao] is >= 1 and var valor ? valor : 0;

    /// <summary>Quantos segundos faltam; zero ou menos é fim.</summary>
    private static double Falta(Player player)
        => Gravado(player) is var valor && valor <= MaiorTempoAntigo ? valor : (Comeco.AddMinutes(valor) - DateTime.UtcNow).TotalSeconds;

    private static string Tempo(double segundos)
    {
        var minutos = Math.Max(1, (int)(segundos / 60)); // para baixo: o fim gravado já é arredondado para cima
        return minutos < 60 ? $"{minutos} min" : minutos % 60 == 0 ? $"{minutos / 60} h" : $"{minutos / 60} h {minutos % 60} min";
    }

    private async ValueTask ContarAsync(Player player)
    {
        if (player.SelectedCharacter is not { } personagem || player.Attributes is not { } atributos || Gravado(player) is not (> 0 and var valor))
        {
            this._avisados.Remove(player);
            return;
        }

        var definicao = Definicao(player.GameContext.Configuration)!;
        if (valor <= MaiorTempoAntigo)
        {
            atributos[definicao] = FimDaqui(valor);
        }

        if (Falta(player) is not (> 0 and var falta))
        {
            atributos[definicao] = 0;
            await player.ShowBlueMessageAsync("Seu bônus de novato acabou. A XP voltou ao normal.").ConfigureAwait(false);
        }
        else if (!this._avisados.TryGetValue(player, out var avisado) || !ReferenceEquals(avisado, personagem))
        {
            this._avisados.AddOrUpdate(player, personagem);
            await player.ShowBlueMessageAsync($"Bônus de novato: XP x{this.Multiplicador.ToString("0.##", Brasil)} por mais {Tempo(falta)}, dentro ou fora do jogo.").ConfigureAwait(false);
        }
    }
}
