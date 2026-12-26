// O que sai das fitas, dos chocolates e da Caixa da Sorte, decidido pelo David em 2026-12-26: joias na Caixa da Sorte e no chocolate rosa, anéis e
// pendentes no vermelho, armas e sets nas fitas e no azul, sempre excelentes e nunca asa. As outras caixas seguem as listas do banco (Caixas.cs).
// Mudou aqui? Mude também a página Caixas do guia (launcher/textos/ajuda.json).
namespace Fenrir.Trava;

using MUnique.OpenMU.DataModel.Configuration;
using MUnique.OpenMU.DataModel.Configuration.Items;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;

/// <summary>O sorteio, sem jogador nem mapa, para o testes/fases usar o mesmo código.</summary>
public static class ConteudoDasCaixas
{
    // Caos, Bênção, Alma, Vida, Criação, Harmonia e Guardião. Sai um tipo por caixa, de tantas a tantas joias; quanto mais, mais raro.
    // Vinte Dragões Budge Dourados por invasão, seis vezes por dia, deixam a da Sorte: mais que isto encheria o servidor de joias.
    private static readonly Joia[] DaSorte =
        [new(12, 15, 40, 1, 3), new(14, 13, 28, 1, 2), new(14, 14, 22, 1, 2), new(14, 16, 5, 1, 1), new(14, 22, 3, 1, 1), new(14, 42, 1, 1, 1), new(14, 31, 1, 1, 1)];

    private static readonly Joia[] DoRosa =
        [new(12, 15, 15, 3, 5), new(14, 13, 25, 2, 4), new(14, 14, 25, 2, 4), new(14, 16, 15, 1, 3), new(14, 22, 10, 1, 2), new(14, 42, 7, 1, 2), new(14, 31, 3, 1, 1)];

    // Os sets, pelo número da peça, e as armas e escudos pelo nível em que caem.
    private static readonly Faixa[] DaFitaVermelha = [new(100, [0, 2, 4, 5, 6, 10, 11, 25, 39], 10, 38)];
    private static readonly Faixa[] DaFitaVerde = [new(100, [7, 8, 9, 12, 13, 25, 40, 59], 39, 62)];
    private static readonly Faixa[] DaFitaAzul = [new(100, [1, 3, 14, 15, 26, 41, 60], 63, 85)];
    private static readonly Faixa[] DoAzul = [new(60, [16, 18, 19, 27, 42], 86, 99), new(25, [17, 20, 61], 100, 110), new(15, [21, 22, 23, 24, 28, 43], 111, 149)];

    private static readonly HashSet<short> AneisEPendentes = [8, 9, 12, 13, 21, 22, 23, 24, 25, 26, 27, 28];
    private static readonly HashSet<(byte, short)> DoArcanjo = [(0, 19), (2, 13), (4, 18), (5, 10), (5, 36)];

    /// <summary>Se a caixa sai destas listas. O nível 1 dos chocolates são as caixas de doces, que dão o mesmo.</summary>
    public static bool Tem(ItemDefinition caixa, byte nivel)
        => caixa is { Group: 12, Number: >= 32 and <= 34 } or { Group: 14, Number: >= 32 and <= 34 } || (caixa is { Group: 14, Number: 11 } && nivel == 0);

    public static List<Item> Sortear(ItemDefinition caixa, GameConfiguration jogo, IDropGenerator gerador, ConfiguracaoDasCaixas regras)
    {
        return (caixa.Group, caixa.Number) switch
        {
            (14, 11) => Joias(DaSorte, jogo, gerador),
            (14, 32) => Joias(DoRosa, jogo, gerador),
            (14, 33) => Excelente(jogo.Items.Where(i => i.Group == 13 && AneisEPendentes.Contains(i.Number))),
            (14, 34) => Excelente(DaFaixa(DoAzul, jogo)),
            (12, 32) => Excelente(DaFaixa(DaFitaVermelha, jogo)),
            (12, 33) => Excelente(DaFaixa(DaFitaVerde, jogo)),
            (12, 34) => Excelente(DaFaixa(DaFitaAzul, jogo)),
            _ => [],
        };

        List<Item> Excelente(IEnumerable<ItemDefinition> itens)
            => SorteioDaCaixa.Sortear(gerador, itens.Where(SorteioDaCaixa.PodeSerExcelente).ToList(), regras) is { } item ? [item] : [];
    }

    private static IEnumerable<ItemDefinition> DaFaixa(Faixa[] faixas, GameConfiguration jogo)
    {
        var faixa = Sorteada(faixas, f => f.Peso);
        return jogo.Items.Where(i => i.Group is >= 7 and <= 11
            ? faixa.Sets.Contains(i.Number)
            : i.Group <= 6 && i.DropLevel >= faixa.De && i.DropLevel <= faixa.Ate && !DoArcanjo.Contains((i.Group, i.Number)));
    }

    // A fase atual vale aqui também: joia que ela não libera sai do sorteio.
    private static List<Item> Joias(Joia[] lista, GameConfiguration jogo, IDropGenerator gerador)
    {
        var liberadas = lista.Select(j => (Joia: j, Item: jogo.Items.FirstOrDefault(i => i.Group == j.Grupo && i.Number == j.Numero && i.IsActive))).Where(j => j.Item is not null).ToList();
        if (liberadas.Count == 0)
        {
            return [];
        }

        var (joia, definicao) = Sorteada(liberadas, j => j.Joia.Peso);
        var quantas = joia.De;
        while (quantas < joia.Ate && Rand.NextInt(0, 100) < 25)
        {
            quantas++;
        }

        return Enumerable.Range(0, quantas).Select(_ => gerador.GenerateItemDrop(new Uma(definicao!))).OfType<Item>().ToList();
    }

    internal static T Sorteada<T>(IReadOnlyList<T> opcoes, Func<T, int> peso)
    {
        var sorte = Rand.NextInt(0, opcoes.Sum(peso));
        foreach (var opcao in opcoes)
        {
            sorte -= peso(opcao);
            if (sorte < 0)
            {
                return opcao;
            }
        }

        return opcoes[^1];
    }

    private sealed record Joia(byte Grupo, short Numero, int Peso, int De, int Ate);

    private sealed record Faixa(int Peso, short[] Sets, int De, int Ate);

    private sealed class Uma : DropItemGroup
    {
        public Uma(ItemDefinition item)
        {
            this.Chance = 1;
            this.PossibleItems = [item];
        }
    }
}
