// Clique nos guardas. O OpenMU não tem conversa para eles e mostrava "Falar com este NPC (249, ...) ainda não foi implementado".
// O Guarda de Crywolf (224) é o mesmo do Vale de Loren, que tem conversa própria no OpenMU: por isso ele só entra em Crywolf.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Runtime.InteropServices;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.NPC;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.PlugIns;

[PlugIn]
[Display(Name = "Conversa dos guardas", Description = "Fala dos guardas das cidades quando o jogador clica neles.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552475531")]
public class Guardas : IPlayerTalkToNpcPlugIn
{
    private const short Lorencia = 0, Devias = 2, Arena = 6, Crywolf = 34;

    private static readonly Dictionary<(short Npc, short Mapa), string[]> Falas = new()
    {
        [(249, Lorencia)] = ["Lorencia está segura. Lá fora, cuidado com os monstros.", "Está começando? Aperte F1 e veja o guia."],
        [(247, Lorencia)] = ["Daqui eu vejo quem entra e quem sai. Siga em paz.", "Guarde o que tem de valor com o Baz antes de sair."],
        [(247, Devias)] = ["Faz frio, mas a guarda de Devias não dorme.", "Leve poções. A neve lá fora esconde muita coisa."],
        [(239, Arena)] = ["Aqui dentro vale lutar. Quem cai renasce na Arena.", "Os monstros dos cercados não perdoam. Vá em grupo."],
        [(224, Crywolf)] = ["Proteja a estátua do lobo. Crywolf depende dela.", "Quando Balgass vier, toda ajuda conta."],
    };

    public async ValueTask PlayerTalksToNpcAsync(Player player, NonPlayerCharacter npc, NpcTalkEventArgs eventArgs)
    {
        if (Falas.TryGetValue((npc.Definition.Number, player.CurrentMap?.Definition.Number ?? -1), out var falas))
        {
            eventArgs.HasBeenHandled = true;
            await PerguntasDeReset.FalarAsync(player, npc, falas[Random.Shared.Next(falas.Length)]).ConfigureAwait(false);
        }
    }
}
