// Bônus de novato: todo personagem criado ganha XP multiplicado por um tempo de jogo. O tempo só corre com ele conectado.
// O que falta, em segundos, é um atributo do próprio personagem, gravado pelo OpenMU junto com o resto dele. A definição do
// atributo entra no banco pelo preparo.sql. Quem já existia não tem o atributo e por isso não ganha nada.
// Multiplicador e horas mudam no painel; as horas valem para os personagens criados depois da mudança.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Diagnostics;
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

    [Display(Name = "Horas de jogo", Description = "Quanto dura, só com o personagem conectado. Vale para os criados depois da mudança.")]
    public double Horas { get; set; } = 24;
}

[PlugIn]
[Display(Name = "Bônus de novato", Description = "Personagem novo ganha mais XP nas primeiras horas de jogo.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552424E31")]
public class BonusDeNovato : ICharacterCreatedPlugIn, IExperienceCalculationPlugIn, IPeriodicTaskPlugIn,
    ISupportCustomConfiguration<ConfiguracaoDoBonus>, ISupportDefaultCustomConfiguration
{
    private static readonly Guid Atributo = new("7c0c1e52-54d3-4c0b-9e9e-4d5552424e30"); // o mesmo do preparo.sql
    private static readonly CultureInfo Brasil = CultureInfo.GetCultureInfo("pt-BR");
    private readonly ConditionalWeakTable<Player, Contagem> _contagens = new();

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

        createdCharacter.Attributes.Add(persistenceContext.CreateNew<StatAttribute>(definicao, (float)(regras.Horas * 3600)));
    }

    public ValueTask CalculateExperienceAsync(Player player, ExperienceCalculationArgs args)
    {
        if (Falta(player) > 0)
        {
            args.Experience *= this.Multiplicador;
        }

        return ValueTask.CompletedTask;
    }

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

    /// <summary>Menos de um segundo já é fim: o atributo do OpenMU ignora mudanças de até 0,01, e um resto assim nunca chegaria a zero.</summary>
    private static float Falta(Player player)
        => player.Attributes is { } atributos && Definicao(player.GameContext.Configuration) is { } definicao && atributos[definicao] is >= 1 and var falta ? falta : 0;

    private static string Tempo(float segundos)
    {
        var minutos = (int)Math.Ceiling(segundos / 60);
        return minutos < 60 ? $"{minutos} min" : minutos % 60 == 0 ? $"{minutos / 60} h" : $"{minutos / 60} h {minutos % 60} min";
    }

    private async ValueTask ContarAsync(Player player)
    {
        if (player.SelectedCharacter is not { } personagem || player.Attributes is not { } atributos || Falta(player) is not (> 0 and var falta))
        {
            this._contagens.Remove(player);
            return;
        }

        var agora = Stopwatch.GetTimestamp();
        if (!this._contagens.TryGetValue(player, out var contagem) || !ReferenceEquals(contagem.Personagem, personagem))
        {
            this._contagens.AddOrUpdate(player, new(personagem) { Ultima = agora });
            await player.ShowBlueMessageAsync($"Bônus de novato: XP x{this.Multiplicador.ToString("0.##", Brasil)} por mais {Tempo(falta)} de jogo.").ConfigureAwait(false);
            return;
        }

        var resto = falta - (float)Stopwatch.GetElapsedTime(contagem.Ultima, agora).TotalSeconds;
        resto = resto < 1 ? 0 : resto;
        contagem.Ultima = agora;
        atributos[Definicao(player.GameContext.Configuration)] = resto;
        if (resto == 0)
        {
            await player.ShowBlueMessageAsync("Seu bônus de novato acabou. A XP voltou ao normal.").ConfigureAwait(false);
        }
    }

    private sealed class Contagem(Character personagem)
    {
        public Character Personagem { get; } = personagem;

        public long Ultima { get; set; }
    }
}
