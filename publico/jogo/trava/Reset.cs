// O reset do Fenrir. Os números (custo, pontos por faixa, limite) continuam no painel, na configuração de reset do OpenMU. O que é nosso:
//   - o VIP reseta 20 níveis antes e ganha 10% a mais de pontos naquele reset;
//   - os pontos a mais do personagem (o bônus inicial de 1.500 e os do VIP) ficam num atributo dele e voltam a cada reset. Sem isso o
//     próximo reset os apagaria, porque ele devolve de uma vez os pontos de todos os resets, contados pela tabela.
// O jogador normal reseta com o Leo (ResetComPergunta.cs); o VIP também usa /reset.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Globalization;
using System.Runtime.InteropServices;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.AttributeSystem;
using MUnique.OpenMU.DataModel.Configuration;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.Attributes;
using MUnique.OpenMU.GameLogic.PlayerActions;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands;
using MUnique.OpenMU.GameLogic.Resets;
using MUnique.OpenMU.GameLogic.Views.Login;
using MUnique.OpenMU.PlugIns;

internal static class Reset
{
    public const int NiveisAMenosDoVip = 20;
    public const int PorcentoAMaisDoVip = 10;

    public static readonly CultureInfo Brasil = CultureInfo.GetCultureInfo("pt-BR");

    // O mesmo do preparo.sql.
    private static readonly Guid PontosAMais = new("7c0c1e52-54d3-4c0b-9e9e-4d5552505045");

    public sealed record Proximo(int Numero, int Limite, int Nivel, int Zen, int Pontos, int PontosAMais, int Total, int NivelDepois);

    /// <summary>As contas do próximo reset deste jogador, ou nulo se o reset está desligado.</summary>
    public static Proximo? Calcular(Player player)
    {
        if (Regras(player.GameContext) is not { } regras || player.Attributes is not { } atributos || player.SelectedCharacter is not { } personagem)
        {
            return null;
        }

        var vip = Vip.Ativo(player);
        var conta = ResetProgressionCalculator.Calculate((int)atributos[Stats.Resets], (int)atributos[Stats.PointsPerReset], regras);
        var doVip = vip ? conta.PointsForReset * PorcentoAMaisDoVip / 100 : 0;
        return new(
            conta.NextResetCount,
            regras.ResetLimit ?? 0,
            regras.RequiredLevel - (vip ? NiveisAMenosDoVip : 0),
            conta.RequiredZen,
            conta.PointsForReset + doVip,
            Guardados(personagem) + doVip,
            conta.TotalPointsAfterReset + Guardados(personagem) + doVip,
            regras.LevelAfterReset);
    }

    /// <summary>Por que não dá para resetar agora, ou nulo se dá.</summary>
    public static string? Impedimento(Player player, Proximo reset)
        => player.Level < reset.Nivel ? $"Volte no nível {reset.Nivel} para fazer o reset."
            : reset.Limite > 0 && reset.Numero > reset.Limite ? $"Você já fez todos os {reset.Limite} resets."
            : player.Money < reset.Zen ? $"O reset {reset.Numero} custa {reset.Zen.ToString("N0", Brasil)} de Zen. Falta Zen."
            : null;

    /// <summary>
    /// Faz o reset e devolve nulo, ou o motivo de não ter feito. Igual ao ResetCharacterAction do OpenMU 0.10.1, com os números de
    /// <see cref="Calcular"/>. Não cobra item: se um dia o painel pedir item no reset, isto precisa cobrar também.
    /// </summary>
    public static async ValueTask<string?> FazerAsync(Player player)
    {
        if (Regras(player.GameContext) is not { } regras || Calcular(player) is not { } reset || player.SelectedCharacter is not { CharacterClass: { } classe } personagem)
        {
            return "O reset não está ligado neste servidor.";
        }

        if (Impedimento(player, reset) is { } motivo)
        {
            return motivo;
        }

        if (Definicao(player.GameContext.Configuration) is null)
        {
            return "O reset não está pronto neste servidor. Avise a equipe.";
        }

        if (reset.Zen > 0 && !player.TryRemoveMoney(reset.Zen))
        {
            return "Falta Zen para o reset.";
        }

        var atributos = player.Attributes!;
        atributos[Stats.Resets] = reset.Numero;
        atributos[Stats.Level] = reset.NivelDepois;
        personagem.Experience = 0;
        RankingSemanal.Somar(RankingSemanal.DeReset, personagem);
        Guardar(player, personagem, reset.PontosAMais);
        if (regras.ResetStats)
        {
            foreach (var atributo in classe.StatAttributes.Where(a => a.IncreasableByPlayer))
            {
                atributos[atributo.Attribute] = atributo.BaseValue;
            }
        }

        personagem.LevelUpPoints = regras.ReplacePointsPerReset ? reset.Total : personagem.LevelUpPoints + reset.Pontos;
        if (regras.MoveHome && classe.HomeMap is { } casa
            && await player.GameContext.GetMapAsync((ushort)casa.Number).ConfigureAwait(false) is { SafeZoneSpawnGate: { } porta })
        {
            personagem.PositionX = (byte)Rand.NextInt(porta.X1, porta.X2);
            personagem.PositionY = (byte)Rand.NextInt(porta.Y1, porta.Y2);
            personagem.CurrentMap = porta.Map;
            player.Rotation = porta.Direction;
        }

        await new LogoutAction().LogoutAsync(player, LogoutType.BackToCharacterSelection).ConfigureAwait(false);
        return null;
    }

    public static ResetConfiguration? Regras(IGameContext jogo) => jogo.FeaturePlugIns.GetPlugIn<ResetFeaturePlugIn>()?.Configuration;

    public static AttributeDefinition? Definicao(GameConfiguration configuracao) => configuracao.Attributes.FirstOrDefault(a => a.Id == PontosAMais);

    /// <summary>Se o personagem já tem o atributo, mesmo zerado. Quem não tem ainda não recebeu o bônus inicial.</summary>
    public static bool Tem(Character personagem) => Linha(personagem) is not null;

    public static void Guardar(Player player, Character personagem, int pontos)
    {
        if (Linha(personagem) is { } linha)
        {
            linha.Value = pontos;
        }
        else
        {
            personagem.Attributes.Add(player.PersistenceContext.CreateNew<StatAttribute>(Definicao(player.GameContext.Configuration)!, (float)pontos));
        }
    }

    private static int Guardados(Character personagem) => (int)(Linha(personagem)?.Value ?? 0);

    private static StatAttribute? Linha(Character personagem) => personagem.Attributes.FirstOrDefault(a => a.Definition?.Id == PontosAMais);
}

/// <summary>
/// Todo personagem, novo ou antigo, recebe uma vez 1.500 pontos e, se tem menos de 5 resets, vai a 5 com os pontos deles. Acontece ao entrar
/// no jogo, com o personagem na memória: mudar as contas direto no banco perderia o bônus de quem estivesse jogando na hora. A marca de que já
/// recebeu é o próprio atributo dos pontos a mais, gravado junto com os pontos: ou os dois ficam, ou nenhum, e não repete.
/// </summary>
[PlugIn]
[Display(Name = "Bônus inicial", Description = "Uma vez por personagem: 1.500 pontos e, no mínimo, 5 resets.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552505046")]
public class BonusInicial : IPlayerStateChangingPlugIn
{
    public const int Pontos = 1500;
    public const int Resets = 5;

    public ValueTask PlayerStateChangingAsync(Player player, StateMachine.StateChangeEventArgs eventArgs)
    {
        // Antes de entrar no mundo o OpenMU ainda não montou os atributos: o que muda aqui já vai certo para a tela.
        if (eventArgs.NextState == PlayerState.EnteredWorld && player.PlayerState.CurrentState == PlayerState.CharacterSelection
            && player.SelectedCharacter is { } personagem && !Reset.Tem(personagem))
        {
            try
            {
                this.Dar(player, personagem);
            }
            catch (Exception e)
            {
                player.Logger.LogError(e, "Bônus inicial: falha com {Personagem}. Fica para a próxima entrada.", personagem.Name);
            }
        }

        return ValueTask.CompletedTask;
    }

    private void Dar(Player player, Character personagem)
    {
        if (Reset.Definicao(player.GameContext.Configuration) is null || Reset.Regras(player.GameContext) is not { } regras
            || personagem.Attributes.FirstOrDefault(a => a.Definition == Stats.Resets) is not { } resets)
        {
            player.Logger.LogWarning("Bônus inicial: falta o atributo no banco ou o reset está desligado. Reinicie o jogo depois do \"banco preparado\".");
            return;
        }

        var antes = (int)resets.Value;
        var depois = Math.Max(antes, Resets);
        var pontos = Pontos + Total(depois) - Total(antes);
        Reset.Guardar(player, personagem, Pontos);
        resets.Value = depois;
        personagem.LevelUpPoints += pontos;
        player.Logger.LogInformation("Bônus inicial: {Personagem} foi de {Antes} para {Depois} resets e ganhou {Pontos} pontos.", personagem.Name, antes, depois, pontos);
        _ = AvisarAsync(player, personagem, antes, depois, pontos);

        int Total(int quantos) => quantos == 0 ? 0 : ResetProgressionCalculator.Calculate(quantos - 1, 0, regras).TotalPointsAfterReset;
    }

    private static async Task AvisarAsync(Player player, Character personagem, int antes, int depois, int pontos)
    {
        try
        {
            await Task.Delay(TimeSpan.FromSeconds(3)).ConfigureAwait(false);
            if (player.SelectedCharacter == personagem)
            {
                var ate = depois > antes ? $" e {depois} resets" : string.Empty;
                await player.ShowBlueMessageAsync($"Bônus inicial: {pontos.ToString("N0", Reset.Brasil)} pontos para distribuir{ate}.").ConfigureAwait(false);
            }
        }
        catch (Exception e)
        {
            player.Logger.LogWarning(e, "Bônus inicial: aviso não enviado.");
        }
    }
}

[PlugIn]
[Display(Name = "Reset", Description = "Só VIP: faz o reset em qualquer lugar, a partir do nível 380, sem perguntar.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552505047")]
[ChatCommandHelp("/reset")]
public class ResetDoVip : IChatCommandPlugIn, IComandoNoLugar
{
    public string Key => "/reset";

    public Type Original => typeof(ResetChatCommandPlugIn);

    public CharacterStatus MinCharacterStatusRequirement => CharacterStatus.Normal;

    public async ValueTask HandleCommandAsync(Player player, string command)
    {
        var motivo = !Vip.PodeUsar(player) ? "O /reset é só para VIP. Para resetar, fale com o Leo em Lorencia, Devias, Noria ou Elvenland."
            : player.PlayerState.CurrentState != PlayerState.EnteredWorld ? "Feche as janelas abertas antes do reset."
            : await Reset.FazerAsync(player).ConfigureAwait(false);
        if (motivo is not null)
        {
            await player.ShowBlueMessageAsync(motivo).ConfigureAwait(false);
        }
    }
}

[PlugIn]
[Display(Name = "Próximo reset", Description = "Mostra o nível, o custo e os pontos do próximo reset.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552505048")]
[ChatCommandHelp("/resetinfo")]
public class ProximoReset : IChatCommandPlugIn, IComandoNoLugar
{
    public string Key => "/resetinfo";

    public Type Original => typeof(ResetInfoChatCommandPlugIn);

    public CharacterStatus MinCharacterStatusRequirement => CharacterStatus.Normal;

    public async ValueTask HandleCommandAsync(Player player, string command)
    {
        if (Reset.Calcular(player) is not { } r)
        {
            await player.ShowBlueMessageAsync("O reset não está ligado neste servidor.").ConfigureAwait(false);
            return;
        }

        await player.ShowBlueMessageAsync(r.Limite > 0 && r.Numero > r.Limite ? $"Você já fez todos os {r.Limite} resets."
            : $"Reset {r.Numero}: nível {r.Nivel}, {r.Zen.ToString("N0", Reset.Brasil)} de Zen, rende {r.Pontos} pontos. Total depois: {r.Total.ToString("N0", Reset.Brasil)}.").ConfigureAwait(false);
    }
}
