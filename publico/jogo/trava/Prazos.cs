// Itens da loja que valem 24 horas do relógio, dentro ou fora do jogo, a partir do momento em que saem do Baú da loja. No OpenMU eles só
// gastavam com o uso: o anel de transformação sumia em 3 horas e meia vestido, e o mascote, conforme o dano recebido. A hora em que o item vence fica nele mesmo, no campo de
// experiência de mascote (PetExperience), que só o Corvo e o Cavalo usam: ela vai junto no baú, no chão e na gravação, e não precisa de
// tabela. O cliente já sabe mostrar a data: basta a marca de item com prazo e o pacote D2 12.
// Aqui também: os itens de festa voltam ao entrar no jogo com o tempo que falta. Fora do jogo o relógio deles continua correndo.
namespace Fenrir.Trava;

using System.Buffers.Binary;
using System.ComponentModel.DataAnnotations;
using System.Globalization;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.DataModel.Configuration;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.Attributes;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.GameLogic.Views.Inventory;
using MUnique.OpenMU.GameServer;
using MUnique.OpenMU.GameServer.RemoteView;
using MUnique.OpenMU.Network;
using MUnique.OpenMU.Network.PlugIns;
using MUnique.OpenMU.Persistence;
using MUnique.OpenMU.PlugIns;

internal static class Prazos
{
    public static readonly TimeSpan Duracao = TimeSpan.FromHours(24);

    // Grupo 13, só o que vem da loja. O Imp, o Anjo da Guarda e os outros que caem de monstro seguem gastando com o dano.
    private static readonly Dictionary<short, string> Nomes = new()
    {
        [64] = "Demônio", [65] = "Espírito do Guardião", [80] = "Mascote Panda", [106] = "Mascote Unicórnio", [123] = "Mascote Esqueleto",
        [76] = "Anel do Panda", [122] = "Anel do Esqueleto",
    };

    private static readonly TimeSpan Brasilia = TimeSpan.FromHours(-3);

    public static bool Tem(Item item) => item.Definition is { Group: 13 } definicao && Nomes.ContainsKey(definicao.Number);

    public static string Nome(Item item) => Nomes[item.Definition!.Number];

    /// <summary>Quando o item vence, em segundos do Unix. Zero é o item de antes desta regra, ainda sem data.</summary>
    public static int Fim(Item item) => item.PetExperience;

    public static void Comecar(Item item) => item.PetExperience = (int)DateTimeOffset.UtcNow.Add(Duracao).ToUnixTimeSeconds();

    public static string Data(Item item)
        => DateTimeOffset.FromUnixTimeSeconds(Fim(item)).ToOffset(Brasilia).ToString("dd/MM 'às' HH:mm", CultureInfo.InvariantCulture);
}

[PlugIn]
[Display(Name = "Itens com prazo", Description = "Os itens da loja com prazo valem 24 horas do relógio e não gastam com o uso.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4C4F4A41000B")]
public class ItensComPrazo : IPeriodicTaskPlugIn
{
    // O cliente esquece a data quando o item muda de lugar ou o inventário é mandado inteiro: por isso ela vai de novo.
    private static readonly TimeSpan DeNovo = TimeSpan.FromSeconds(10);
    private static readonly ConditionalWeakTable<Player, Dictionary<(byte Lugar, int Fim), long>> Mandados = new();

    /// <summary>O OpenMU chama a cada segundo, uma vez por servidor.</summary>
    public async ValueTask ExecuteTaskAsync(GameContext gameContext)
    {
        foreach (var player in await gameContext.GetPlayersAsync().ConfigureAwait(false))
        {
            try
            {
                await ConferirAsync(player).ConfigureAwait(false);
            }
            catch (Exception e)
            {
                // Um jogador saindo no meio não pode parar os outros.
                player.Logger.LogWarning(e, "Itens com prazo: não conferidos.");
            }
        }
    }

    public void ForceStart()
    {
        // Roda sozinho.
    }

    private static async ValueTask ConferirAsync(Player player)
    {
        if (player.SelectedCharacter is null || player.PlayerState.CurrentState != PlayerState.EnteredWorld || player.Inventory is not { } inventario)
        {
            return;
        }

        var mandados = Mandados.GetOrCreateValue(player);
        foreach (var item in inventario.Items.Where(Prazos.Tem).ToList())
        {
            if (Prazos.Fim(item) == 0)
            {
                Prazos.Comecar(item);
                await player.ShowBlueMessageAsync($"{Prazos.Nome(item)}: agora vale 24 horas corridas, até {Prazos.Data(item)}.").ConfigureAwait(false);
            }

            if (Prazos.Fim(item) <= DateTimeOffset.UtcNow.ToUnixTimeSeconds())
            {
                await player.DestroyInventoryItemAsync(item).ConfigureAwait(false);
                await player.ShowBlueMessageAsync($"{Prazos.Nome(item)}: as 24 horas acabaram.").ConfigureAwait(false);
                continue;
            }

            // Desfaz o desgaste do último segundo. A sobra de 0,9 evita que o do anel, de 0,02, mude o número que o cliente mostra.
            var antes = (int)item.Durability;
            item.Durability = item.Definition!.Durability + .9;
            if (antes != item.Definition.Durability)
            {
                await player.InvokeViewPlugInAsync<IItemDurabilityChangedPlugIn>(p => p.ItemDurabilityChangedAsync(item, false)).ConfigureAwait(false);
            }

            var chave = (item.ItemSlot, Prazos.Fim(item));
            if (player is RemotePlayer remoto && (!mandados.TryGetValue(chave, out var quando) || Environment.TickCount64 - quando >= DeNovo.TotalMilliseconds))
            {
                mandados[chave] = Environment.TickCount64;
                await MandarAsync(remoto, item).ConfigureAwait(false);
            }
        }
    }

    // C1 D2 12: código do item, lugar e quando vence, tudo do byte menor para o maior.
    private static async ValueTask MandarAsync(RemotePlayer player, Item item)
    {
        if (Pontos.Conexao(player) is not { Connected: true } conexao)
        {
            return;
        }

        int Escrever()
        {
            const int tamanho = 12;
            var span = conexao.Output.GetSpan(tamanho)[..tamanho];
            (span[0], span[1], span[2], span[3]) = (0xC1, tamanho, 0xD2, 0x12);
            BinaryPrimitives.WriteUInt16LittleEndian(span[4..], (ushort)((item.Definition!.Group * 512) + item.Definition.Number));
            BinaryPrimitives.WriteUInt16LittleEndian(span[6..], item.ItemSlot);
            BinaryPrimitives.WriteInt32LittleEndian(span[8..], Prazos.Fim(item));
            return tamanho;
        }

        await conexao.SendAsync(Escrever).ConfigureAwait(false);
    }
}

[PlugIn]
[Display(Name = "Marca de item com prazo", Description = "Diz ao cliente que o item tem data para acabar, e ele a mostra na descrição.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4C4F4A41000C")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class MarcaDePrazo : IItemSerializer
{
    private const byte ComPrazo = 0x40; // junto do nível do item, que só usa os bits de baixo

    private readonly ItemSerializerExtended _original = new();

    public int NeededSpace => this._original.NeededSpace;

    public int SerializeItem(Span<byte> target, Item item)
    {
        var tamanho = this._original.SerializeItem(target, item);
        if (Prazos.Tem(item))
        {
            target[2] |= ComPrazo;
        }

        return tamanho;
    }

    public Item DeserializeItem(Span<byte> source, GameConfiguration gameConfiguration, IContext persistenceContext)
        => this._original.DeserializeItem(source, gameConfiguration, persistenceContext);
}

/// <summary>
/// Itens de cerejeira e do Jack O'Lantern. O OpenMU apagava o efeito na saída; aqui a hora em que ele acaba fica em loja.efeitos, como a
/// dos selos. A morte continua tirando, e um substitui o outro, porque são todos do mesmo tipo.
/// </summary>
[PlugIn]
[Display(Name = "Itens de festa com prazo", Description = "O efeito dos itens de festa volta ao entrar no jogo, com o tempo que falta.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4C4F4A41000D")]
public class FestaComPrazo : IItemConsumedPlugIn, IAttackableGotKilledPlugIn
{
    private static readonly short[] Efeitos = [35, 36, 37, 38, 39, 78, 79, 80];

    public void ItemConsumed(Player player, Item item, Item? targetItem)
    {
        if (item.Definition?.ConsumeEffect is { } efeito && Efeitos.Contains(efeito.Number) && Segundos(efeito) is { } segundos && player.SelectedCharacter is { } personagem)
        {
            _ = TentarAsync(player, () => BancoDaLoja.LerAsync(
                """
                with fora as (delete from loja.efeitos where personagem = $1 and efeito = any($4) and efeito <> $2)
                insert into loja.efeitos (personagem, efeito, ate) values ($1, $2, now() + $3) on conflict (personagem, efeito) do update set ate = excluded.ate
                """,
                personagem.GetId(),
                efeito.Number,
                TimeSpan.FromSeconds(segundos),
                Efeitos));
        }
    }

    public ValueTask AttackableGotKilledAsync(IAttackable killed, IAttacker? killer)
    {
        // Sem olhar se o efeito está ligado: ele só volta dois segundos depois da entrada, e quem morresse antes ficaria com ele.
        if (killed is Player { SelectedCharacter: { } personagem } player)
        {
            _ = TentarAsync(player, () => BancoDaLoja.LerAsync("delete from loja.efeitos where personagem = $1 and efeito = any($2)", personagem.GetId(), Efeitos));
        }

        return ValueTask.CompletedTask;
    }

    /// <summary>Religa o efeito na entrada. Os que não são de festa ficam com o EfeitosDaLoja.</summary>
    public static async ValueTask ReativarAsync(Player player, short numero, TimeSpan resta)
    {
        if (resta <= TimeSpan.Zero || !Efeitos.Contains(numero) || player.Attributes is not { } atributos
            || player.GameContext.Configuration.MagicEffects.FirstOrDefault(e => e.Number == numero) is not { } efeito)
        {
            return;
        }

        var ganhos = efeito.PowerUpDefinitions.Where(p => p is { Boost: not null, TargetAttribute: not null })
            .Select(p => new MagicEffect.ElementWithTarget(atributos.CreateElement(p), p.TargetAttribute!)).ToArray();
        await player.MagicEffectList.AddEffectAsync(new MagicEffect(resta, efeito, ganhos)).ConfigureAwait(false);
    }

    private static float? Segundos(MagicEffectDefinition efeito) => efeito.Duration?.ConstantValue.Value;

    private static async Task TentarAsync(Player player, Func<Task> gravar)
    {
        try
        {
            await gravar().ConfigureAwait(false);
        }
        catch (Exception e)
        {
            player.Logger.LogError(e, "Loja: prazo do item de festa não gravado.");
        }
    }
}
