// Missão do combo do Cavaleiro para quem passou dela. No OpenMU 0.10.1 as missões do Marlon e do Devin formam uma fila só: quem termina uma do
// Devin (a partir do nível 380) deixa para trás as do Marlon que não fez, e o Mestre da Lâmina nem é da classe da missão. Para esses, o Marlon
// oferece a mesma missão, com o mesmo nível, preço, item e prêmio. Como no Confessor, o primeiro clique diz o preço e o segundo, em até um minuto, paga.
// O andamento fica em um grupo de missões só nosso. No grupo original, terminar esta voltaria a fila para trás e deixaria repetir as do Devin e os
// pontos delas. O item cai e se deixa pegar do mesmo jeito, porque para isso o OpenMU olha as missões ativas de todos os grupos.
// O cliente não conhece este grupo e não o mostra na lista de missões (T): o andamento se vê clicando no Marlon.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using MUnique.OpenMU.AttributeSystem;
using MUnique.OpenMU.DataModel.Configuration.Quests;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.Attributes;
using MUnique.OpenMU.GameLogic.NPC;
using MUnique.OpenMU.GameLogic.PlayerActions;
using MUnique.OpenMU.GameLogic.PlayerActions.Quests;
using MUnique.OpenMU.GameLogic.Views.Quest;
using MUnique.OpenMU.GameServer;
using MUnique.OpenMU.GameServer.MessageHandler;
using MUnique.OpenMU.Network.Packets.ClientToServer;
using MUnique.OpenMU.Network.PlugIns;
using MUnique.OpenMU.PlugIns;

internal static class MissaoDoCombo
{
    public const short Marlon = 229;
    public const short Numero = 3;
    public const short GrupoOriginal = 0;
    public const short Grupo = 7003;
    private static readonly TimeSpan Validade = TimeSpan.FromMinutes(1);

    private static readonly ConditionalWeakTable<Player, Oferta> Ofertas = new();

    /// <summary>Atende quem perdeu a missão. Falso se a conversa é a de sempre.</summary>
    public static async ValueTask<bool> AtenderAsync(Player player, NonPlayerCharacter npc)
    {
        if (npc.Definition.Number != Marlon || player.SelectedCharacter is not { } personagem
            || npc.Definition.Quests.FirstOrDefault(q => q.Group == GrupoOriginal && q.Number == Numero) is not { } missao
            || !Perdeu(player, personagem, missao))
        {
            return false;
        }

        // Com outra janela aberta ou morto, o OpenMU também não responde.
        if (player.PlayerState.CurrentState != PlayerState.EnteredWorld || !player.IsAlive)
        {
            return true;
        }

        var andamento = player.GetQuestState(Grupo);
        if (andamento?.ActiveQuest is not null)
        {
            await EntregarAsync(player, npc, personagem, missao, andamento).ConfigureAwait(false);
        }
        else
        {
            await OferecerAsync(player, npc, personagem, missao, andamento).ConfigureAwait(false);
        }

        return true;
    }

    /// <summary>Se é da linha do Cavaleiro, ainda não tem o combo e não consegue mais a missão pela fila do OpenMU.</summary>
    private static bool Perdeu(Player player, Character personagem, QuestDefinition missao)
        => missao.QualifiedCharacter is { } segunda
           && (Equals(personagem.CharacterClass, segunda.NextGenerationClass)
               || (Equals(personagem.CharacterClass, segunda) && player.GetQuestState(GrupoOriginal)?.LastFinishedQuest?.Number > Numero))
           && !personagem.Attributes.Any(a => a.Definition == Stats.IsSkillComboAvailable && a.Value > 0);

    private static async ValueTask OferecerAsync(Player player, NonPlayerCharacter npc, Character personagem, QuestDefinition missao, CharacterQuestState? andamento)
    {
        // Tirar a oferta antes de tudo impede cobrar duas vezes em cliques repetidos.
        Ofertas.Remove(player, out var oferta);
        if (player.Level < missao.MinimumCharacterLevel)
        {
            await PerguntasDeReset.FalarAsync(player, npc, $"Volte no nível {missao.MinimumCharacterLevel} para a missão do combo.").ConfigureAwait(false);
            return;
        }

        var zen = missao.RequiredStartMoney.ToString("N0", Reset.Brasil);
        if (player.Money < missao.RequiredStartMoney)
        {
            await PerguntasDeReset.FalarAsync(player, npc, $"A missão do combo custa {zen} de Zen. Falta Zen.").ConfigureAwait(false);
            return;
        }

        if (oferta is null || oferta.Personagem != personagem || DateTime.UtcNow - oferta.Quando > Validade)
        {
            Ofertas.AddOrUpdate(player, new(personagem, DateTime.UtcNow));
            await PerguntasDeReset.FalarAsync(player, npc, $"A missão do combo custa {zen} de Zen. Clique de novo para aceitar.").ConfigureAwait(false);
            return;
        }

        if (!player.TryRemoveMoney(missao.RequiredStartMoney))
        {
            await PerguntasDeReset.FalarAsync(player, npc, "Falta Zen.").ConfigureAwait(false);
            return;
        }

        if (andamento is null)
        {
            andamento = player.PersistenceContext.CreateNew<CharacterQuestState>();
            andamento.Group = Grupo;
            personagem.QuestStates.Add(andamento);
        }

        andamento.ActiveQuest = missao;
        await PedirAsync(player, npc, missao).ConfigureAwait(false);
    }

    private static async ValueTask EntregarAsync(Player player, NonPlayerCharacter npc, Character personagem, QuestDefinition missao, CharacterQuestState andamento)
    {
        var entregas = new List<Item>();
        foreach (var pedido in missao.RequiredItems)
        {
            var nivel = pedido.DropItemGroup?.ItemLevel;
            var achados = player.Inventory?.Items.Where(i => Equals(i.Definition, pedido.Item) && (nivel is null || nivel == i.Level)).Take(pedido.MinimumNumber).ToList() ?? [];
            if (achados.Count < pedido.MinimumNumber)
            {
                await PedirAsync(player, npc, missao).ConfigureAwait(false);
                return;
            }

            entregas.AddRange(achados);
        }

        foreach (var item in entregas)
        {
            await player.DestroyInventoryItemAsync(item).ConfigureAwait(false);
        }

        andamento.LastFinishedQuest = missao;
        await andamento.ClearAsync(player.PersistenceContext).ConfigureAwait(false);
        var premio = missao.Rewards.First(r => r.RewardType == QuestRewardType.Attribute && r.AttributeReward == Stats.IsSkillComboAvailable);
        if (personagem.Attributes.FirstOrDefault(a => a.Definition == premio.AttributeReward) is { } combo)
        {
            combo.Value = premio.Value;
        }
        else
        {
            personagem.Attributes.Add(player.PersistenceContext.CreateNew<StatAttribute>(premio.AttributeReward!, (float)premio.Value));

            // Os atributos em uso foram montados na entrada: sem isto o combo só valeria na próxima. Não é gravado.
            player.Attributes?.AddElement(new SimpleElement(premio.Value, AggregateType.AddRaw), Stats.IsSkillComboAvailable);
        }

        await player.InvokeViewPlugInAsync<ILegacyQuestRewardPlugIn>(p => p.ShowAsync(player, QuestRewardType.Attribute, premio.Value, premio.AttributeReward)).ConfigureAwait(false);
        await PerguntasDeReset.FalarAsync(player, npc, "O poder da Pedra Negra é seu: o combo está liberado.").ConfigureAwait(false);
    }

    private static ValueTask PedirAsync(Player player, NonPlayerCharacter npc, QuestDefinition missao)
    {
        var queda = missao.RequiredItems.FirstOrDefault()?.DropItemGroup;
        return PerguntasDeReset.FalarAsync(player, npc, $"Traga a Pedra Negra. Cai de monstros do nível {queda?.MinimumMonsterLevel} ao {queda?.MaximumMonsterLevel}.");
    }

    private sealed record Oferta(Character Personagem, DateTime Quando);
}

/// <summary>O clique em NPC, igual ao do OpenMU 0.10.1, com o Marlon atendendo antes quem perdeu a missão do combo.</summary>
[PlugIn]
[Display(Name = "Missão do combo", Description = "O Marlon oferece a missão do combo ao Cavaleiro que passou dela, inclusive ao Mestre da Lâmina.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-434F4D424F01")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class ConversaComNpc : IPacketHandlerPlugIn
{
    private readonly TalkNpcAction _falar = new();

    public bool IsEncryptionExpected => true;

    public byte Key => TalkToNpcRequest.Code;

    public async ValueTask HandlePacketAsync(Player player, Memory<byte> packet)
    {
        TalkToNpcRequest pedido = packet;
        if (player.CurrentMap?.GetObject(pedido.NpcId) is NonPlayerCharacter npc && !await MissaoDoCombo.AtenderAsync(player, npc).ConfigureAwait(false))
        {
            await this._falar.TalkToNpcAsync(player, npc).ConfigureAwait(false);
        }
    }
}
