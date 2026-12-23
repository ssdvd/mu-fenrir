// Pergunta antes do reset no NPC Leo. O reset original do OpenMU acontece no primeiro clique; aqui o clique só abre a janela de
// sim ou não que o cliente já tem para este NPC, e o reset sai quando chega o sim. O texto da janela é fixo no cliente
// (launcher/textos/jogo.json); número, custo e pontos vão no chat. O NPC original fica desligado no preparo.sql.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Globalization;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.Attributes;
using MUnique.OpenMU.GameLogic.NPC;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.GameLogic.Resets;
using MUnique.OpenMU.GameLogic.Views.Character;
using MUnique.OpenMU.GameLogic.Views.NPC;
using MUnique.OpenMU.GameServer.MessageHandler;
using MUnique.OpenMU.Network.Packets.ClientToServer;
using MUnique.OpenMU.PlugIns;

/// <summary>O que foi perguntado a cada jogador. Cada pergunta vale um reset só, do personagem que a recebeu.</summary>
internal static class PerguntasDeReset
{
    public const short Leo = 371;
    public const int DistanciaMaxima = 6;
    public static readonly TimeSpan Validade = TimeSpan.FromMinutes(1);
    public static readonly CultureInfo Brasil = CultureInfo.GetCultureInfo("pt-BR");
    public static readonly ConditionalWeakTable<Player, Pergunta> Abertas = new();

    public sealed record Pergunta(NonPlayerCharacter Npc, Character Personagem, int Reset, DateTime Quando);

    public static ValueTask FalarAsync(Player player, NonPlayerCharacter npc, string texto)
        => player.InvokeViewPlugInAsync<IShowMessageOfObjectPlugIn>(p => p.ShowMessageOfObjectAsync(texto, npc));
}

[PlugIn]
[Display(Name = "Reset com pergunta", Description = "Ao clicar no Leo, mostra o custo e os pontos e pergunta antes de fazer o reset.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552505131")]
public class ResetComPergunta : IPlayerTalkToNpcPlugIn
{
    public async ValueTask PlayerTalksToNpcAsync(Player player, NonPlayerCharacter npc, NpcTalkEventArgs eventArgs)
    {
        if (npc.Definition.Number != PerguntasDeReset.Leo)
        {
            return;
        }

        eventArgs.HasBeenHandled = true;
        PerguntasDeReset.Abertas.Remove(player);
        if (player.Attributes is not { } atributos || player.SelectedCharacter is not { } personagem)
        {
            return;
        }

        if (player.GameContext.FeaturePlugIns.GetPlugIn<ResetFeaturePlugIn>()?.Configuration is not { } regras)
        {
            await PerguntasDeReset.FalarAsync(player, npc, "O reset não está ligado neste servidor.").ConfigureAwait(false);
            return;
        }

        // Só para não perguntar à toa: quem decide é o reset original, que confere tudo de novo depois do sim.
        var reset = ResetProgressionCalculator.Calculate((int)atributos[Stats.Resets], (int)atributos[Stats.PointsPerReset], regras);
        var zen = reset.RequiredZen.ToString("N0", PerguntasDeReset.Brasil);
        var impedimento = player.Level < regras.RequiredLevel ? $"Volte no nível {regras.RequiredLevel} para fazer o reset."
            : regras.ResetLimit > 0 && reset.NextResetCount > regras.ResetLimit ? $"Você já fez todos os {regras.ResetLimit} resets."
            : player.Money < reset.RequiredZen ? $"O reset {reset.NextResetCount} custa {zen} de Zen. Falta Zen."
            : null;
        if (impedimento is not null)
        {
            await PerguntasDeReset.FalarAsync(player, npc, impedimento).ConfigureAwait(false);
            return;
        }

        var limite = regras.ResetLimit > 0 ? $" de {regras.ResetLimit}" : string.Empty;
        await player.ShowBlueMessageAsync($"Reset {reset.NextResetCount}{limite}: custa {zen} de Zen e rende {reset.PointsForReset} pontos.").ConfigureAwait(false);
        await player.ShowBlueMessageAsync($"Você volta ao nível {regras.LevelAfterReset} com {reset.TotalPointsAfterReset.ToString("N0", PerguntasDeReset.Brasil)} pontos para distribuir.").ConfigureAwait(false);
        await PerguntasDeReset.FalarAsync(player, npc, $"Quer fazer o reset {reset.NextResetCount} por {zen} de Zen?").ConfigureAwait(false);

        PerguntasDeReset.Abertas.AddOrUpdate(player, new(npc, personagem, reset.NextResetCount, DateTime.UtcNow));
        await player.InvokeViewPlugInAsync<IShowDialogPlugIn>(p => p.ShowDialogAsync(15, 1)).ConfigureAwait(false);
    }
}

/// <summary>O sim da janela. O não e o fechar não mandam nada: a pergunta vence sozinha.</summary>
[PlugIn]
[Display(Name = "Resposta do reset", Description = "Faz o reset quando o jogador confirma na janela do Leo.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552505132")]
[BelongsToGroup(0xD0)]
public class RespostaDoReset : ISubPacketHandlerPlugIn
{
    public bool IsEncryptionExpected => false;

    public byte Key => LeoHelperItemRequest.SubCode;

    public async ValueTask HandlePacketAsync(Player player, Memory<byte> packet)
    {
        // Tirar a pergunta da lista antes de tudo é o que impede o segundo reset em cliques repetidos.
        if (!PerguntasDeReset.Abertas.Remove(player, out var pergunta) || !ReferenceEquals(player.SelectedCharacter, pergunta.Personagem))
        {
            return;
        }

        var motivo = DateTime.UtcNow - pergunta.Quando > PerguntasDeReset.Validade ? "A pergunta venceu. Clique no Leo de novo."
            : player.PlayerState.CurrentState != PlayerState.EnteredWorld ? "Feche as outras janelas e clique no Leo de novo."
            : !player.IsAlive || player.CurrentMap is null || player.CurrentMap != pergunta.Npc.CurrentMap
                || !player.IsInRange(pergunta.Npc.Position, PerguntasDeReset.DistanciaMaxima) ? "Você se afastou do Leo. O reset não foi feito."
            : (int)(player.Attributes?[Stats.Resets] ?? -1) + 1 != pergunta.Reset ? "Seu número de resets mudou. Clique no Leo de novo."
            : null;
        if (motivo is not null)
        {
            await player.ShowBlueMessageAsync(motivo).ConfigureAwait(false);
            return;
        }

        await new ResetCharacterAction(player, pergunta.Npc).ResetCharacterAsync().ConfigureAwait(false);
    }
}
