// Prêmio dos bosses, aprovado pelo David em 2026-12-25: Caixas de Kundun em toda morte, conforme a dificuldade, e um drop especial. Nenhum boss dá Zen.
// O sorteio comum deles fica desligado no banco (NumberOfMaximumItemDrops = 0, no fim do spots.sql, junto com os tempos de renascimento).
// Ficam fora desta tabela: os dourados, que já dão a caixa pelo banco, e os três que dão item da missão do nível 380, que só perdem o Zen.
// Em 2026-12-26 ele somou um bônus raro, sem tirar nada: chocolate rosa ou vermelho nos bosses de campo e azul nos mais difíceis.
// O prêmio especial de uma fase futura (ancient, Fenrir, socket) vira um item excelente até ela chegar.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Runtime.InteropServices;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.DataModel.Configuration;
using MUnique.OpenMU.DataModel.Configuration.Items;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.NPC;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.PlugIns;

[PlugIn]
[Display(Name = "Prêmio dos bosses", Description = "Caixas de Kundun e o drop especial de cada boss, sem Zen.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D55424F5353")]
public class Bosses : IAttackableGotKilledPlugIn, IMonsterMoneyDroppedPlugIn
{
    private const int Raio = 4; // 20 caixas no raio normal, de 2 casas, ficariam umas em cima das outras

    private static readonly (byte, short)[] Joias = [(14, 13), (14, 14), (14, 16), (14, 22)]; // Bênção, Alma, Vida e Criação
    private static readonly (byte, short)[] PedraPreciosa = [(14, 41)];
    private static readonly (byte, short)[] MaterialDoFenrir = [(13, 32), (13, 33), (13, 34)];
    private static readonly (byte, short)[] RosaEVermelho = [(14, 32), (14, 33)];
    private static readonly (byte, short)[] ChocolateAzul = [(14, 34)];

    // Pelo número do monstro. "Kundun" é o +1 a +5 da caixa.
    private static readonly Dictionary<short, Premio> Premios = new()
    {
        [38] = new(3, 2, Joias: 1, RosaOuVermelho: 10), // Balrog
        [49] = new(3, 3, Excelente: 20, RosaOuVermelho: 10), // Hydra
        [59] = new(4, 4, Excelente: 20, RosaOuVermelho: 10), // Zaikan
        [161] = new(3, 1, Joias: 1), // Ilusão de Kundun, Kalima 1 a 7
        [181] = new(4, 2, Joias: 1),
        [189] = new(5, 3, Joias: 1),
        [197] = new(6, 4, Excelentes: 1, Ancient: 5),
        [267] = new(7, 5, Excelentes: 1, Ancient: 5, Azul: 25),
        [338] = new(8, 5, Excelentes: 1, Ancient: 10, Azul: 25),
        [275] = new(10, 5, Excelentes: 1, Ancient: 10, Azul: 25),
        [295] = new(20, 5, Joias: 3, Excelentes: 1, Ancient: 30, Azul: 25), // Erohim
        [459] = new(20, 5, Joias: 3, Excelentes: 2, Socket: 30, Azul: 25), // Selupan
        [362] = new(4, 5, Joias: 1, Evento: true), // as duas mãos de Maya
        [363] = new(4, 5, Joias: 1, Evento: true),
        [361] = new(12, 5, Pedras: 3, Excelentes: 1, Evento: true), // Pesadelo
        [349] = new(12, 5, Joias: 2, Excelentes: 1, Fenrir: 1), // Balgass
        [44] = new(2, 2), // Dragão Vermelho: a joia vem do banco
        [135] = new(3, 3), // Mago Branco: a Joia da Bênção vem do banco
    };

    // Death Beam Knight, Dark Phoenix e Hell Maine: item da missão da terceira classe.
    private static readonly HashSet<short> SoSemZen = [63, 77, 309];

    public ValueTask AttackableGotKilledAsync(IAttackable killed, IAttacker? killer)
    {
        // Hydra e Kundun também nascem na Devil Square, que tem prêmio próprio.
        if (killed is Monster { SummonedBy: null } boss && Premios.TryGetValue(boss.Definition.Number, out var premio)
            && (killer as Player ?? (killer as IPlayerSurrogate)?.Owner) is { } player && (premio.Evento || player.CurrentMiniGame is null))
        {
            _ = SoltarAsync(boss, player, premio);
        }

        return ValueTask.CompletedTask;
    }

    public async ValueTask MonsterMoneyDroppedAsync(AttackableNpcBase monster, Player killer, DroppedMoney droppedMoney)
    {
        if (SoSemZen.Contains(monster.Definition.Number))
        {
            await droppedMoney.DisposeAsync().ConfigureAwait(false);
        }
    }

    private static async Task SoltarAsync(Monster boss, Player player, Premio premio)
    {
        try
        {
            var (mapa, lugar) = (boss.CurrentMap, boss.Position);
            var donos = player.Party?.PartyList.AsEnumerable<object>().ToList() ?? [player];
            await Task.Delay(TimeSpan.FromSeconds(1)).ConfigureAwait(false);
            foreach (var item in Sortear(player.GameContext, premio))
            {
                await mapa.AddAsync(new DroppedItem(item, mapa.Terrain.GetRandomCoordinate(lugar, Raio), mapa, null, donos)).ConfigureAwait(false);
            }
        }
        catch (Exception e)
        {
            player.Logger.LogError(e, "Bosses: falha no prêmio de {Boss}.", boss.Definition.Number);
        }
    }

    private static IEnumerable<Item> Sortear(IGameContext contexto, Premio premio)
    {
        var (jogo, gerador) = (contexto.Configuration, contexto.DropGenerator);
        var caixa = jogo.Items.First(i => i is { Group: 14, Number: 11 });
        var nivel = (byte)(premio.Kundun + 7);
        var excelentes = SorteioDaCaixa.Possiveis(caixa, nivel); // os mesmos itens da caixa que o boss deixa

        Item? Um(IEnumerable<ItemDefinition> itens, byte? nivelDoItem = null, SpecialItemType tipo = SpecialItemType.None)
            => gerador.GenerateItemDrop(new Grupo([.. itens], nivelDoItem, tipo));
        Item? Destes((byte, short)[] quais) => Um(jogo.Items.Where(i => i.IsActive && quais.Contains((i.Group, i.Number))));
        Item? Excelente() => SorteioDaCaixa.Sortear(gerador, excelentes, new()) is { } item ? NivelDoAnel.Sortear(contexto, item) : null;

        // A fase que ainda não tem ancient troca todos os grupos desse tipo por excelente (fases.sql). Sem nenhum grupo, é cedo.
        Item? Ancient() => jogo.DropItemGroups.Any(g => g.ItemType == SpecialItemType.Ancient) ? Um([], null, SpecialItemType.Ancient) : null;
        Item? Socket() => Um(jogo.Items.Where(i => i.Group <= 11 && i.IsActive && i.DropsFromMonsters && i.MaximumSockets > 0));

        var saida = Enumerable.Repeat(() => Um([caixa], nivel), premio.Caixas)
            .Concat(Enumerable.Repeat(() => Destes(Joias), premio.Joias))
            .Concat(Enumerable.Repeat(() => Destes(PedraPreciosa), premio.Pedras))
            .Concat(Enumerable.Repeat(Excelente, premio.Excelentes))
            .Concat(Enumerable.Repeat(() => Destes(MaterialDoFenrir) ?? Excelente(), premio.Fenrir))
            .Concat(Enumerable.Repeat(Excelente, Caiu(premio.Excelente)))
            .Concat(Enumerable.Repeat(() => Ancient() ?? Excelente(), Caiu(premio.Ancient)))
            .Concat(Enumerable.Repeat(() => Socket() ?? Excelente(), Caiu(premio.Socket)))
            .Concat(Enumerable.Repeat(() => Destes(RosaEVermelho), Caiu(premio.RosaOuVermelho)))
            .Concat(Enumerable.Repeat(() => Destes(ChocolateAzul), Caiu(premio.Azul)));
        return saida.Select(f => f()).OfType<Item>();
    }

    private static int Caiu(int porCento) => Rand.NextInt(0, 100) < porCento ? 1 : 0;

    /// <summary>Quantidades certas e, em Excelente, Ancient, Socket, RosaOuVermelho e Azul (caixas de chocolate), a chance em % de vir um. Evento: vale dentro da Torre de Kanturu.</summary>
    private sealed record Premio(int Caixas, int Kundun, int Joias = 0, int Pedras = 0, int Excelentes = 0, int Fenrir = 0, int Excelente = 0, int Ancient = 0, int Socket = 0, int RosaOuVermelho = 0, int Azul = 0, bool Evento = false);

    private sealed class Grupo : DropItemGroup
    {
        public Grupo(ICollection<ItemDefinition> itens, byte? nivel, SpecialItemType tipo)
        {
            this.Chance = 1;
            this.ItemType = tipo;
            this.ItemLevel = nivel;
            this.PossibleItems = itens;
        }
    }
}
