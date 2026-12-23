// Frases que o OpenMU 0.10.1 manda escritas direto no código, sem passar pelos arquivos de idioma.
// Estas visões traduzem o texto e entregam às originais, que continuam ativas: sem este plugin, a frase só sai em inglês.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Runtime.InteropServices;
using System.Text.RegularExpressions;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.Views;
using MUnique.OpenMU.GameLogic.Views.NPC;
using MUnique.OpenMU.GameServer;
using MUnique.OpenMU.GameServer.RemoteView;
using MUnique.OpenMU.GameServer.RemoteView.NPC;
using MUnique.OpenMU.Interfaces;
using MUnique.OpenMU.Network.PlugIns;
using MUnique.OpenMU.PlugIns;

[PlugIn]
[Display(Name = "Avisos em português", Description = "Traduz os avisos que o OpenMU só tem em inglês.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414C49")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class AvisosEmPortugues(RemotePlayer player) : IShowMessagePlugIn
{
    private readonly ShowMessagePlugIn _original = new(player);

    public ValueTask ShowMessageAsync(string message, MessageType messageType)
        => this._original.ShowMessageAsync(Frases.Traduzir(message, player), messageType);
}

[PlugIn]
[Display(Name = "Falas de NPC em português", Description = "Traduz as falas de NPC que o OpenMU só tem em inglês.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414C4A")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class FalasEmPortugues(RemotePlayer player) : IShowMessageOfObjectPlugIn
{
    private readonly ShowMessageOfObjectPlugIn _original = new(player);

    public ValueTask ShowMessageOfObjectAsync(string message, IIdentifiable sender)
        => this._original.ShowMessageOfObjectAsync(Frases.Traduzir(message, player), sender);
}

internal static class Frases
{
    // {n} no inglês é um número qualquer e volta no mesmo lugar no português.
    private static readonly (Regex Ingles, string Portugues)[] Todas =
    [
        .. new (string, string)[]
        {
            ("You need to be level {n} in order to warp", "Você precisa estar no nível {n} para se teleportar"),
            ("You need {n} in order to warp", "Você precisa de {n} Zen para se teleportar"),
            ("The warp target is not initialized", "Este destino não está disponível"),
            ("I have no quests for you.", "Não tenho missões para você."),
            ("I have nothing to do for you. Come back with more power.", "Não tenho nada para você agora. Volte mais forte."),
            ("I have nothing to do for you. You solved all my quests already.", "Não tenho mais nada para você. Você já terminou todas as minhas missões."),
            ("Your level should be at least level 100", "Você precisa estar pelo menos no nível 100"),
            ("You already belong to a guild", "Você já faz parte de uma guilda"),
            ("You don't have the required item in your inventory.", "Você não tem o item necessário no inventário."),
            ("You have reached the maximum inventory money limit.", "Você chegou ao limite de Zen no inventário."),
            ("Registered {n}/{n} items! Reward claimed.", "{n}/{n} itens registrados! Prêmio recebido."),
            ("Registered {n}/{n} items.", "{n}/{n} itens registrados."),
            ("Total items registered all-time: {n}.", "Total de itens registrados até hoje: {n}."),
            ("Registration for this NPC is not yet available. It can be expanded in the future.", "O registro com este NPC ainda não está disponível."),
            ("O máximo de {n} Base Strength foi atingido.", "Sua força já está no máximo, que é {n}."),
            ("O máximo de {n} Base Agility foi atingido.", "Sua agilidade já está no máximo, que é {n}."),
            ("O máximo de {n} Base Vitality foi atingido.", "Sua vitalidade já está no máximo, que é {n}."),
            ("O máximo de {n} Base Energy foi atingido.", "Sua energia já está no máximo, que é {n}."),
            ("O máximo de {n} Base Leadership foi atingido.", "Seu comando já está no máximo, que é {n}."),
            ("Castle Siege starts in {n} minute(s).", "O Cerco ao Castelo começa em {n} min."),
            ("Castle Siege guild registration is open.", "As inscrições de guildas no Cerco ao Castelo estão abertas."),
            ("Castle Siege mark registration is open.", "O registro de marcas do Cerco ao Castelo está aberto."),
            ("Castle Siege preparations are in progress.", "O Cerco ao Castelo está em preparação."),
            ("Castle Siege is in progress.", "O Cerco ao Castelo está em andamento."),
        }.Select(f => (new Regex("^" + Regex.Escape(f.Item1).Replace("\\{n}", "([\\d.,]+)") + "$", RegexOptions.CultureInvariant), f.Item2)),
    ];

    public static string Traduzir(string texto, Player player)
    {
        if (player.Culture.TwoLetterISOLanguageName != "pt" || string.IsNullOrEmpty(texto))
        {
            return texto;
        }

        foreach (var (ingles, portugues) in Todas)
        {
            if (ingles.Match(texto) is { Success: true } achado)
            {
                var numero = 0;
                return Regex.Replace(portugues, "\\{n}", _ => achado.Groups[++numero].Value);
            }
        }

        return texto;
    }
}
