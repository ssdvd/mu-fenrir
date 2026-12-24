// O Confessor limpa o PK por Zen, para quem não é VIP (o VIP tem o /pkclear, em Vip.cs). O primeiro clique diz o preço; o segundo, em até um
// minuto, cobra e limpa. Não há janela: o cliente só mostra a fala em cima dele. O NPC entra nas cidades pelo vip.sql.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.NPC;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.GameLogic.Views.Character;
using MUnique.OpenMU.PlugIns;

[PlugIn]
[Display(Name = "Confessor", Description = "NPC que limpa o PK por 10 milhões de Zen por morte.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-564950000009")]
public class Confessor : IPlayerTalkToNpcPlugIn
{
    private const short Numero = 372;
    private const long ZenPorMorte = 10_000_000;
    private static readonly TimeSpan Validade = TimeSpan.FromMinutes(1);

    private static readonly ConditionalWeakTable<Player, Oferta> Ofertas = new();

    public async ValueTask PlayerTalksToNpcAsync(Player player, NonPlayerCharacter npc, NpcTalkEventArgs eventArgs)
    {
        if (npc.Definition.Number != Numero)
        {
            return;
        }

        eventArgs.HasBeenHandled = true;
        if (player.SelectedCharacter is not { } personagem)
        {
            return;
        }

        // Tirar a oferta antes de tudo impede cobrar duas vezes em cliques repetidos.
        Ofertas.Remove(player, out var oferta);
        if (personagem.PlayerKillCount == 0 && personagem.State < HeroState.PlayerKillWarning)
        {
            await PerguntasDeReset.FalarAsync(player, npc, "Você não tem culpa nenhuma. Vá em paz.").ConfigureAwait(false);
            return;
        }

        var mortes = Math.Max(personagem.PlayerKillCount, 1);
        var preco = (int)Math.Min(mortes * ZenPorMorte, int.MaxValue);
        var zen = preco.ToString("N0", Reset.Brasil);
        if (player.Money < preco)
        {
            await PerguntasDeReset.FalarAsync(player, npc, $"Limpar o seu PK custa {zen} de Zen. Falta Zen.").ConfigureAwait(false);
            return;
        }

        if (oferta is null || oferta.Personagem != personagem || oferta.Preco != preco || DateTime.UtcNow - oferta.Quando > Validade)
        {
            Ofertas.AddOrUpdate(player, new(personagem, preco, DateTime.UtcNow));
            await PerguntasDeReset.FalarAsync(player, npc, $"Limpar o seu PK custa {zen} de Zen. Clique de novo para pagar.").ConfigureAwait(false);
            return;
        }

        if (!player.TryRemoveMoney(preco))
        {
            await PerguntasDeReset.FalarAsync(player, npc, "Falta Zen.").ConfigureAwait(false);
            return;
        }

        personagem.State = HeroState.Normal;
        personagem.StateRemainingSeconds = 0;
        personagem.PlayerKillCount = 0;
        await player.ForEachWorldObserverAsync<IUpdateCharacterHeroStatePlugIn>(p => p.UpdateCharacterHeroStateAsync(player), true).ConfigureAwait(false);
        await PerguntasDeReset.FalarAsync(player, npc, "Seu PK está limpo.").ConfigureAwait(false);
    }

    private sealed record Oferta(Character Personagem, int Preco, DateTime Quando);
}
