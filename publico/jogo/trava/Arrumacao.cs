// A conta da arrumação de /organizar: recebe as peças e a grade, devolve onde cada uma fica. Não conhece o jogo nem mexe em nada; quem aplica é
// Organizar.cs. testes/organizar confere com milhares de sorteios.
namespace Fenrir.Trava;

/// <summary>Um item visto pela arrumação. Dois com a mesma definição têm sempre o mesmo tamanho.</summary>
/// <param name="Slot">Onde está agora.</param>
/// <param name="Vestir">Primeiro lugar do corpo em que o item entra (0 a 11), ou -1.</param>
/// <param name="Pilha">Quantos há na pilha; 0 no que não empilha, senão o desgaste mudaria a ordem.</param>
public readonly record struct Peca(int Slot, int Grupo, int Numero, int Nivel, int Largura, int Altura, int Vestir = -1, double Pilha = 0);

/// <summary>Uma grade do cliente, de 8 colunas. Nenhum item pode ficar metade em uma e metade em outra.</summary>
public readonly record struct Grade(int Inicio, int Linhas);

public static class Arrumacao
{
    public const int Colunas = 8;

    private static readonly HashSet<(int, int)> Joias =
        [(12, 15), (14, 13), (14, 14), (14, 16), (14, 22), (14, 31), (14, 41), (14, 42), (14, 43), (14, 44),
         (12, 30), (12, 31), .. Enumerable.Range(136, 8).Select(n => (12, n))]; // pacotes do Lahap

    private static readonly HashSet<(int, int)> Caixas =
        [(14, 11), (12, 32), (12, 33), (12, 34), (14, 32), (14, 33), (14, 34), (14, 45), (14, 51), (14, 52), (14, 63), (14, 84), (14, 99),
         (14, 141), (14, 142), (14, 143), (14, 144)];

    private static readonly HashSet<int> Pocoes = [.. Enumerable.Range(0, 10), .. Enumerable.Range(35, 6), .. Enumerable.Range(46, 5), 70, 71, 94, 133];

    /// <summary>
    /// O lugar novo de cada peça, na ordem em que vieram, ou nulo se não couber: aí nada deve mudar. O resultado só depende das peças, e
    /// organizar de novo não muda nada: peças iguais ficam na ordem em que já estão, e a primeira vaga delas é sempre depois da anterior.
    /// </summary>
    public static int[]? Planejar(IReadOnlyList<Peca> pecas, IReadOnlyList<Grade> grades)
    {
        // Por tipo é o que se quer ver. Com a grade quase cheia pode não caber por causa do formato: aí as maiores entram antes.
        return Encaixar(pecas, grades, PorTipo(Enumerable.Range(0, pecas.Count), pecas))
            ?? Encaixar(pecas, grades, PorTipo(Enumerable.Range(0, pecas.Count).OrderByDescending(i => pecas[i].Altura).ThenByDescending(i => pecas[i].Largura), pecas))
            ?? Encaixar(pecas, grades, PorTipo(Enumerable.Range(0, pecas.Count).OrderByDescending(i => pecas[i].Largura).ThenByDescending(i => pecas[i].Altura), pecas));
    }

    /// <summary>Armas, escudos, conjuntos, asas e mascotes, pendentes e anéis, joias, caixas, poções e o resto.</summary>
    public static int Tipo(Peca p) => p switch
    {
        { Vestir: 7 or 8 } => 3,
        { Vestir: 9 or 10 or 11 } => 4,
        { Grupo: < 6 } => 0,
        { Grupo: 6 } => 1,
        { Grupo: < 12 } => 2,
        _ when Joias.Contains((p.Grupo, p.Numero)) => 5,
        _ when Caixas.Contains((p.Grupo, p.Numero)) => 6,
        { Grupo: 14 } when Pocoes.Contains(p.Numero) => 7,
        _ => 8,
    };

    private static IEnumerable<int> PorTipo(IEnumerable<int> indices, IReadOnlyList<Peca> pecas)
    {
        var ordem = indices as IOrderedEnumerable<int> ?? indices.OrderBy(_ => 0);
        return ordem.ThenBy(i => Tipo(pecas[i]))
            .ThenByDescending(i => Tipo(pecas[i]) == 0 ? pecas[i].Altura : 0) // armas da maior para a menor: a borda de baixo fica mais reta
            .ThenBy(i => Tipo(pecas[i]) == 2 ? pecas[i].Numero : pecas[i].Grupo) // elmo, armadura, calça, luvas e botas do mesmo conjunto juntos
            .ThenBy(i => Tipo(pecas[i]) == 2 ? pecas[i].Grupo : pecas[i].Numero)
            .ThenByDescending(i => pecas[i].Nivel)
            .ThenByDescending(i => pecas[i].Pilha) // o jogo bebe da última pilha: a menor acaba primeiro
            .ThenBy(i => pecas[i].Slot);
    }

    private static int[]? Encaixar(IReadOnlyList<Peca> pecas, IReadOnlyList<Grade> grades, IEnumerable<int> ordem)
    {
        var cheias = grades.Select(g => new bool[g.Linhas, Colunas]).ToArray();
        var lugares = new int[pecas.Count];
        foreach (var i in ordem)
        {
            if (Vaga(pecas[i], grades, cheias) is not { } lugar)
            {
                return null;
            }

            lugares[i] = lugar;
        }

        return lugares;
    }

    private static int? Vaga(Peca peca, IReadOnlyList<Grade> grades, bool[][,] cheias)
    {
        for (var g = 0; g < grades.Count; g++)
        {
            for (var linha = 0; linha + peca.Altura <= grades[g].Linhas; linha++)
            {
                for (var coluna = 0; coluna + peca.Largura <= Colunas; coluna++)
                {
                    if (Livre(cheias[g], linha, coluna, peca))
                    {
                        for (var c = 0; c < peca.Altura * peca.Largura; c++)
                        {
                            cheias[g][linha + (c / peca.Largura), coluna + (c % peca.Largura)] = true;
                        }

                        return grades[g].Inicio + (linha * Colunas) + coluna;
                    }
                }
            }
        }

        return null;
    }

    private static bool Livre(bool[,] cheia, int linha, int coluna, Peca peca)
    {
        for (var c = 0; c < peca.Altura * peca.Largura; c++)
        {
            if (cheia[linha + (c / peca.Largura), coluna + (c % peca.Largura)])
            {
                return false;
            }
        }

        return true;
    }
}
