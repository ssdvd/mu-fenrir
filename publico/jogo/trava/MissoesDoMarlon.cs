// Missões do Marlon (a do herói e a do combo do Cavaleiro) para quem passou delas. No OpenMU 0.10.1 as missões do Marlon e do Devin formam uma fila
// só: quem termina uma do Devin (a partir do nível 380) deixa para trás as do Marlon que não fez, e quem chega à terceira classe nem é da classe
// delas. Para esses, o Marlon oferece as mesmas missões, uma de cada vez, com o mesmo nível, preço, item e prêmios. Como no Confessor, o primeiro
// clique diz o preço e o segundo, em até um minuto, paga.
// O andamento fica em grupos de missões só nossos. No grupo original, terminar uma destas voltaria a fila para trás e deixaria repetir as do Devin e
// os pontos delas. O item cai e se deixa pegar do mesmo jeito, porque para isso o OpenMU olha as missões ativas de todos os grupos.
// O cliente não conhece estes grupos e não os mostra na lista de missões (T): o andamento se vê clicando no Marlon.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using Microsoft.Extensions.Logging;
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

internal static class MissoesDoMarlon
{
    private const short Marlon = 229;
    private const short GrupoOriginal = 0;
    private const short PrimeiroGrupo = 7000; // mais o número da missão

    // Cada missão, na ordem em que é oferecida, e o atributo que diz que o personagem já a fez.
    private static readonly Missao[] Todas =
    [
        new(2, Stats.GainHeroStatusQuestCompleted, "missão do herói", "o Anel da Honra", "Você agora é um herói: mais 1 ponto por nível."),
        new(3, Stats.IsSkillComboAvailable, "missão do combo", "a Pedra Negra", "O poder da Pedra Negra é seu: o combo está liberado."),
    ];

    private static readonly TimeSpan Validade = TimeSpan.FromMinutes(1);

    private static readonly ConditionalWeakTable<Player, Oferta> Ofertas = new();

    /// <summary>Atende quem perdeu alguma missão. Falso se a conversa é a de sempre.</summary>
    public static async ValueTask<bool> AtenderAsync(Player player, NonPlayerCharacter npc)
    {
        if (npc.Definition.Number != Marlon || player.SelectedCharacter is not { } personagem || Perdida(player, npc, personagem) is not var (missao, regra))
        {
            return false;
        }

        // Com outra janela aberta ou morto, o OpenMU também não responde.
        if (player.PlayerState.CurrentState != PlayerState.EnteredWorld || !player.IsAlive)
        {
            return true;
        }

        var andamento = player.GetQuestState((short)(PrimeiroGrupo + missao.Numero));
        if (andamento?.ActiveQuest is not null)
        {
            await EntregarAsync(player, npc, personagem, missao, regra, andamento).ConfigureAwait(false);
        }
        else
        {
            await OferecerAsync(player, npc, personagem, missao, regra, andamento).ConfigureAwait(false);
        }

        return true;
    }

    /// <summary>A primeira missão da linha do personagem que ele não fez e não consegue mais pela fila do OpenMU.</summary>
    private static (Missao Missao, QuestDefinition Regra)? Perdida(Player player, NonPlayerCharacter npc, Character personagem)
    {
        var ultima = player.GetQuestState(GrupoOriginal)?.LastFinishedQuest?.Number;
        foreach (var missao in Todas.Where(m => !personagem.Attributes.Any(a => a.Definition == m.Feita && a.Value > 0)))
        {
            var regra = npc.Definition.Quests.FirstOrDefault(q => q.Group == GrupoOriginal && q.Number == missao.Numero && q.QualifiedCharacter is { } segunda
                && (Equals(personagem.CharacterClass, segunda.NextGenerationClass) || (Equals(personagem.CharacterClass, segunda) && ultima > missao.Numero)));
            if (regra is not null)
            {
                return (missao, regra);
            }
        }

        return null;
    }

    private static async ValueTask OferecerAsync(Player player, NonPlayerCharacter npc, Character personagem, Missao missao, QuestDefinition regra, CharacterQuestState? andamento)
    {
        // Tirar a oferta antes de tudo impede cobrar duas vezes em cliques repetidos.
        Ofertas.Remove(player, out var oferta);
        if (player.Level < regra.MinimumCharacterLevel)
        {
            await PerguntasDeReset.FalarAsync(player, npc, $"Volte no nível {regra.MinimumCharacterLevel} para a {missao.Nome}.").ConfigureAwait(false);
            return;
        }

        var zen = regra.RequiredStartMoney.ToString("N0", Reset.Brasil);
        if (player.Money < regra.RequiredStartMoney)
        {
            await PerguntasDeReset.FalarAsync(player, npc, $"A {missao.Nome} custa {zen} de Zen. Falta Zen.").ConfigureAwait(false);
            return;
        }

        if (oferta is null || oferta.Personagem != personagem || oferta.Missao != missao || DateTime.UtcNow - oferta.Quando > Validade)
        {
            Ofertas.AddOrUpdate(player, new(personagem, missao, DateTime.UtcNow));
            await PerguntasDeReset.FalarAsync(player, npc, $"A {missao.Nome} custa {zen} de Zen. Clique de novo para aceitar.").ConfigureAwait(false);
            return;
        }

        if (!player.TryRemoveMoney(regra.RequiredStartMoney))
        {
            await PerguntasDeReset.FalarAsync(player, npc, "Falta Zen.").ConfigureAwait(false);
            return;
        }

        if (andamento is null)
        {
            andamento = player.PersistenceContext.CreateNew<CharacterQuestState>();
            andamento.Group = (short)(PrimeiroGrupo + missao.Numero);
            personagem.QuestStates.Add(andamento);
        }

        andamento.ActiveQuest = regra;
        await PedirAsync(player, npc, missao, regra).ConfigureAwait(false);
    }

    private static async ValueTask EntregarAsync(Player player, NonPlayerCharacter npc, Character personagem, Missao missao, QuestDefinition regra, CharacterQuestState andamento)
    {
        var entregas = new List<Item>();
        foreach (var pedido in regra.RequiredItems)
        {
            var nivel = pedido.DropItemGroup?.ItemLevel;
            var achados = player.Inventory?.Items.Where(i => Equals(i.Definition, pedido.Item) && (nivel is null || nivel == i.Level)).Take(pedido.MinimumNumber).ToList() ?? [];
            if (achados.Count < pedido.MinimumNumber)
            {
                await PedirAsync(player, npc, missao, regra).ConfigureAwait(false);
                return;
            }

            entregas.AddRange(achados);
        }

        foreach (var item in entregas)
        {
            await player.DestroyInventoryItemAsync(item).ConfigureAwait(false);
        }

        andamento.LastFinishedQuest = regra;
        await andamento.ClearAsync(player.PersistenceContext).ConfigureAwait(false);
        foreach (var premio in regra.Rewards)
        {
            await PremiarAsync(player, personagem, regra, premio).ConfigureAwait(false);
        }

        await PerguntasDeReset.FalarAsync(player, npc, missao.Pronto).ConfigureAwait(false);
    }

    /// <summary>Igual ao QuestCompletionAction do OpenMU 0.10.1, para os dois tipos de prêmio destas missões.</summary>
    private static async ValueTask PremiarAsync(Player player, Character personagem, QuestDefinition regra, QuestReward premio)
    {
        if (premio.RewardType == QuestRewardType.Skill)
        {
            if (premio.SkillReward is { } habilidade && player.SkillList is { } lista && !lista.ContainsSkill((ushort)habilidade.Number))
            {
                await lista.AddLearnedSkillAsync(habilidade).ConfigureAwait(false);
            }

            return;
        }

        if (premio.RewardType != QuestRewardType.Attribute || premio.AttributeReward is not { } atributo)
        {
            player.Logger.LogError("Missões do Marlon: prêmio {Tipo} não é conhecido aqui.", premio.RewardType);
            return;
        }

        if (personagem.Attributes.FirstOrDefault(a => a.Definition == atributo) is { } linha)
        {
            linha.Value += premio.Value;
        }
        else
        {
            personagem.Attributes.Add(player.PersistenceContext.CreateNew<StatAttribute>(atributo, (float)premio.Value));

            // Os atributos em uso foram montados na entrada: sem isto o prêmio só valeria na próxima. Não é gravado.
            player.Attributes?.AddElement(new SimpleElement(premio.Value, AggregateType.AddRaw), atributo);
        }

        if (atributo == Stats.PointsPerLevelUp)
        {
            // Os níveis que já passaram do nível da missão também rendem.
            personagem.LevelUpPoints += Math.Max(player.Level - regra.MinimumCharacterLevel, 0) * premio.Value;
        }

        await player.InvokeViewPlugInAsync<ILegacyQuestRewardPlugIn>(p => p.ShowAsync(player, QuestRewardType.Attribute, premio.Value, atributo)).ConfigureAwait(false);
    }

    private static ValueTask PedirAsync(Player player, NonPlayerCharacter npc, Missao missao, QuestDefinition regra)
    {
        var queda = regra.RequiredItems.FirstOrDefault()?.DropItemGroup;
        return PerguntasDeReset.FalarAsync(player, npc, $"Traga {missao.Item}. Cai de monstros do nível {queda?.MinimumMonsterLevel} ao {queda?.MaximumMonsterLevel}.");
    }

    private sealed record Missao(short Numero, AttributeDefinition Feita, string Nome, string Item, string Pronto);

    private sealed record Oferta(Character Personagem, Missao Missao, DateTime Quando);
}

/// <summary>O clique em NPC, igual ao do OpenMU 0.10.1, com o Marlon atendendo antes quem perdeu alguma missão dele.</summary>
[PlugIn]
[Display(Name = "Missões do Marlon", Description = "O Marlon oferece a missão do herói e a do combo a quem passou delas, inclusive na terceira classe.")]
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
        if (player.CurrentMap?.GetObject(pedido.NpcId) is NonPlayerCharacter npc && !await MissoesDoMarlon.AtenderAsync(player, npc).ConfigureAwait(false))
        {
            await this._falar.TalkToNpcAsync(player, npc).ConfigureAwait(false);
        }
    }
}
