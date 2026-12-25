// Sorteia mochilas e baús, organiza com o código que vai ao ar (Arrumacao.cs e Deposito.cs), nos depósitos do próprio OpenMU, e confere que só o
// lugar mudou. Uso: Fenrir.TesteOrganizar [sorteios]. A semente é fixa: uma falha se repete igual.
using System.Reflection;
using Fenrir.Trava;
using MUnique.OpenMU.DataModel.Configuration.Items;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;

var sorteios = args.Length > 0 ? int.Parse(args[0]) : 20000;
var sorte = new Random(20261224);
var (falhas, organizados, semLugar, outraOrdem, itensVistos) = (new List<string>(), 0, 0, 0, 0L);
var lotados = 0;

for (var n = 0; n < sorteios && falhas.Count < 20; n++)
{
    // De quase vazio a lotado; mochila com 0 a 4 extensões, baú comum e expandido.
    var (ehBau, extensoes, cheio) = (n % 2 == 1, sorte.Next(5), sorte.NextDouble() * 1.1);
    var deposito = new Guarda();
    var grades = ehBau
        ? Enumerable.Range(0, 1 + (n / 2 % 2)).Select(i => new Grade(i * 120, 15)).ToList()
        : [new Grade(12, 8), .. Enumerable.Range(0, extensoes).Select(i => new Grade(76 + (i * 32), 4))];
    var lotado = n % 5 == 0;
    if (lotado)
    {
        lotados++;
        Lotar(deposito, grades, sorte.Next(4)); // sem casa livre, ou com até 3 itens a menos
    }
    else
    {
        Encher(deposito, grades, cheio);
    }

    if (!ehBau)
    {
        for (byte corpo = 0; corpo < 12; corpo += 3)
        {
            deposito.Items.Add(Sortear(corpo));
        }

        deposito.Items.Add(Sortear(204)); // na loja pessoal: não é da mochila e não pode mudar
    }

    // Na mochila, o corpo (0 a 11) e a loja pessoal (204 em diante) não entram na arrumação. No baú expandido, 204 é uma casa comum.
    bool DaLoja(int lugar) => !ehBau && lugar >= 204;
    bool Entra(int lugar) => ehBau || lugar is >= 12 and < 204;
    IStorage Montar() => ehBau ? new Storage(120 * grades.Count, deposito) : new Mochila(deposito, extensoes);
    var parte = Montar();
    var (antes, retratos, lugares) = (deposito.Items.ToList(), deposito.Items.Select(Retrato).ToList(), deposito.Items.Select(i => i.ItemSlot).ToList());
    itensVistos += antes.Count;
    void Confere(bool certo, string o) => Falha(certo, $"sorteio {n}: {o}");
    void NadaMudou(string quando)
    {
        Confere(antes.Select(i => i.ItemSlot).SequenceEqual(lugares), $"{quando}, e um item mudou de lugar");
        Confere(antes.All(i => DaLoja(i.ItemSlot) || parte.GetItem(i.ItemSlot) == i), $"{quando}, e o depósito perdeu um item de vista");
        Confere(parte.FreeSlots.SequenceEqual(Montar().FreeSlots), $"{quando}, e as casas livres mudaram");
    }

    Confere((ehBau ? Deposito.GradesDoBau(parte) : Deposito.GradesDaMochila(parte)).SequenceEqual(grades), "as grades não são as do cliente");
    var plano = Deposito.Planejar(parte, grades);
    NadaMudou("só planejou");
    if (plano is null)
    {
        semLugar++;
        Confere(lotado, "não coube com espaço de sobra");
        continue;
    }

    if (plano.Count > 1)
    {
        // Plano estragado (dois no mesmo lugar) ou velho (um item saiu do lugar depois): recusado, sem mexer em nada.
        var torto = plano.ToList();
        torto[^1] = torto[^1] with { Para = torto[0].Para };
        Confere(!Deposito.Aplicar(parte, torto), "aceitou dois itens no mesmo lugar");
        NadaMudou("recusou o plano torto");
        torto[^1] = plano[^1] with { De = (byte)(plano[^1].De + 1) };
        Confere(!Deposito.Aplicar(parte, torto), "aceitou um plano velho");
        NadaMudou("recusou o plano velho");
    }

    Confere(Deposito.Aplicar(parte, plano), "não aplicou o próprio plano");
    organizados++;
    Confere(deposito.Items.SequenceEqual(antes, ReferenceEqualityComparer.Instance), "a lista de itens não é a mesma");
    Confere(deposito.Items.Select(Retrato).SequenceEqual(retratos), "um item mudou além do lugar");
    Confere(antes.Zip(lugares).All(x => Entra(x.Second) ? Entra(x.First.ItemSlot) : x.First.ItemSlot == x.Second), "mexeu no corpo ou na loja pessoal");
    Confere(antes.All(i => DaLoja(i.ItemSlot) || parte.GetItem(i.ItemSlot) == i), "um item não está no lugar que ele diz");

    var casas = new HashSet<int>();
    foreach (var item in antes.Where(i => Entra(i.ItemSlot)))
    {
        var grade = grades.Single(g => item.ItemSlot >= g.Inicio && item.ItemSlot < g.Inicio + (g.Linhas * 8));
        var (linha, coluna) = ((item.ItemSlot - grade.Inicio) / 8, (item.ItemSlot - grade.Inicio) % 8);
        Confere(linha + item.Definition!.Height <= grade.Linhas && coluna + item.Definition.Width <= 8, "um item sai da grade");
        for (var c = 0; c < item.Definition.Width * item.Definition.Height; c++)
        {
            Confere(casas.Add(item.ItemSlot + (c / item.Definition.Width * 8) + (c % item.Definition.Width)), "dois itens na mesma casa");
        }
    }

    var livres = grades.SelectMany(g => Enumerable.Range(g.Inicio, g.Linhas * 8)).Where(c => !casas.Contains(c)).Select(c => (byte)c);
    Confere(parte.FreeSlots.SequenceEqual(livres), "as casas livres do OpenMU não batem");
    Confere(Montar().Items.Count() == parte.Items.Count() && antes.All(i => DaLoja(i.ItemSlot) || Montar().GetItem(i.ItemSlot) == i), "ao entrar de novo, algum item não cabe onde ficou");
    Confere(Deposito.Planejar(parte, grades) is { Count: 0 }, "organizar de novo muda alguma coisa");

    // Os mesmos itens em outra bagunça: o desenho final é o mesmo.
    var desenho = Desenho();
    var pecas = antes.Where(i => Entra(i.ItemSlot)).ToList();
    var embaralhadas = pecas.OrderBy(_ => sorte.Next()).Select((i, slot) => new Peca(slot, i.Definition!.Group, i.Definition.Number, i.Level, i.Definition.Width, i.Definition.Height, Vestir(i), Vestir(i) < 0 ? i.Durability : 0)).ToList();
    var deNovo = Arrumacao.Planejar(embaralhadas, grades);
    var outro = deNovo is null ? "" : string.Join(' ', embaralhadas.Zip(deNovo).OrderBy(x => x.Second).Select(x => $"{x.First.Grupo},{x.First.Numero}+{x.First.Nivel}x{x.First.Pilha}@{x.Second}"));
    if (outro != desenho)
    {
        outraOrdem++;
    }

    string Desenho() => string.Join(' ', antes.Where(i => Entra(i.ItemSlot)).OrderBy(i => i.ItemSlot)
        .Select(i => $"{i.Definition!.Group},{i.Definition.Number}+{i.Level}x{(Vestir(i) < 0 ? i.Durability : 0)}@{i.ItemSlot}"));
}

Falha(outraOrdem == 0, $"{outraOrdem} desenhos dependem da bagunça de antes");
Falha(organizados > sorteios / 2 && semLugar > 0 && semLugar < lotados, "os sorteios não passaram pelos dois casos (organizar e não caber)");
Console.WriteLine($"{sorteios} sorteios, {itensVistos} itens: {organizados} organizados, {semLugar} mantidos como estavam por não caber, todos entre os {lotados} lotados.");
falhas.ForEach(f => Console.WriteLine($"FALHA {f}"));
Console.WriteLine(falhas.Count == 0 ? "ORGANIZAR OK" : "ORGANIZAR COM FALHAS");
return falhas.Count == 0 ? 0 : 1;

void Falha(bool certo, string o)
{
    if (!certo)
    {
        falhas.Add(o);
    }
}

static int Vestir(Item item) => item.Definition!.ItemSlot?.ItemSlots.Min() ?? -1;

// Tudo que o item tem, menos o lugar: se o OpenMU ganhar um atributo novo, ele entra sozinho.
static string Retrato(Item item) => string.Join('|', typeof(Item).GetProperties().Where(p => p.Name != nameof(Item.ItemSlot) && p.GetIndexParameters().Length == 0)
    .Select(p => p.GetValue(item) is System.Collections.IEnumerable lista and not string ? string.Join(',', lista.Cast<object>().Select(o => o.GetHashCode())) : p.GetValue(item) is { } v ? $"{p.Name}={(v is ValueType ? v : v.GetHashCode())}" : ""));

void Encher(Guarda deposito, List<Grade> grades, double cheio)
{
    var casas = new HashSet<int>();
    var tentativas = (int)(cheio * cheio * grades.Sum(g => g.Linhas) * 24);
    for (var t = 0; t < tentativas; t++)
    {
        var grade = grades[sorte.Next(grades.Count)];
        var item = Sortear(0);
        var (l, a) = (item.Definition!.Width, item.Definition.Height);
        var (linha, coluna) = (sorte.Next(grade.Linhas - a + 1), sorte.Next(8 - l + 1));
        var minhas = Enumerable.Range(0, l * a).Select(c => grade.Inicio + ((linha + (c / l)) * 8) + coluna + (c % l)).ToList();
        if (!minhas.Exists(casas.Contains))
        {
            casas.UnionWith(minhas);
            item.ItemSlot = (byte)minhas[0];
            deposito.Items.Add(item);
        }
    }
}

// A primeira casa livre recebe um item que caiba nela, até não sobrar nenhuma. Depois saem alguns.
void Lotar(Guarda deposito, List<Grade> grades, int sobra)
{
    var casas = new HashSet<int>();
    foreach (var grade in grades)
    {
        for (var casa = 0; casa < grade.Linhas * 8; casa++)
        {
            while (!casas.Contains(grade.Inicio + casa))
            {
                var item = Sortear((byte)(grade.Inicio + casa));
                var (l, a) = (item.Definition!.Width, item.Definition.Height);
                var minhas = Enumerable.Range(0, l * a).Select(c => grade.Inicio + casa + (c / l * 8) + (c % l)).ToList();
                if ((casa / 8) + a <= grade.Linhas && (casa % 8) + l <= 8 && !minhas.Exists(casas.Contains))
                {
                    casas.UnionWith(minhas);
                    deposito.Items.Add(item);
                }
            }
        }
    }

    for (; sobra > 0; sobra--)
    {
        deposito.Items.Remove(deposito.Items.ElementAt(sorte.Next(deposito.Items.Count)));
    }
}

Item Sortear(byte lugar)
{
    var item = new Peça
    {
        ItemSlot = lugar, Definition = Catalogo.Itens[sorte.Next(Catalogo.Itens.Length)], Level = (byte)sorte.Next(3), Durability = sorte.Next(1, 256),
        HasSkill = sorte.Next(2) == 0, SocketCount = sorte.Next(6), PetExperience = sorte.Next(1000), StorePrice = sorte.Next(3) == 0 ? sorte.Next() : null,
    };
    for (var o = sorte.Next(4); o > 0; o--)
    {
        item.ItemOptions.Add(new ItemOptionLink { Level = sorte.Next(5), Index = o });
    }

    return item;
}

internal sealed class Peça : Item
{
    public Peça() => (this.ItemOptions, this.ItemSetGroups) = (new List<ItemOptionLink>(), new List<ItemOfItemSet>());
}

internal sealed class Guarda : ItemStorage
{
    public Guarda() => this.Items = new List<Item>();
}

// Como o InventoryStorage do OpenMU monta a mochila, sem precisar de um jogador.
internal sealed class Mochila : Storage
{
    public Mochila(ItemStorage deposito, int extensoes)
        : base(76, 12, 0, new ItemStorageAdapter(deposito, 0, (byte)(76 + (32 * extensoes))))
        => this.Extensions = Enumerable.Range(0, extensoes).Select(i => new Storage(32, 0, 76 + (32 * i), this.ItemStorage)).ToList();
}

internal static class Catalogo
{
    // Grupo, número, largura, altura e onde veste. Tamanhos do jogo.
    public static readonly ItemDefinition[] Itens = new (byte, short, byte, byte, int)[]
    {
        (0, 0, 1, 2, 0), (0, 3, 1, 3, 0), (0, 5, 1, 3, 0), (0, 17, 2, 3, 0), (1, 6, 2, 3, 0), (2, 5, 1, 4, 0), (3, 8, 2, 4, 0), (4, 6, 2, 3, 0), (4, 15, 1, 1, 0),
        (5, 5, 2, 4, 0), (6, 4, 2, 2, 1), (6, 13, 2, 3, 1), (7, 1, 2, 2, 2), (8, 1, 2, 3, 3), (9, 1, 2, 2, 4), (10, 1, 2, 2, 5), (11, 1, 2, 2, 6), (7, 9, 2, 2, 2),
        (8, 9, 2, 2, 3), (9, 9, 2, 2, 4), (12, 0, 3, 2, 7), (12, 3, 4, 2, 7), (12, 5, 4, 3, 7), (13, 3, 1, 1, 8), (13, 37, 2, 2, 8), (13, 8, 1, 1, 10), (13, 12, 1, 1, 9),
        (12, 15, 1, 1, -1), (14, 13, 1, 1, -1), (14, 13, 1, 1, -1), (14, 14, 1, 1, -1), (14, 14, 1, 1, -1), (14, 16, 1, 1, -1), (14, 22, 1, 1, -1), (12, 30, 1, 1, -1),
        (14, 11, 1, 1, -1), (12, 32, 1, 1, -1), (14, 3, 1, 1, -1), (14, 6, 1, 1, -1), (14, 35, 1, 1, -1), (14, 8, 1, 1, -1), (12, 11, 1, 1, -1), (15, 4, 1, 2, -1),
        (13, 14, 1, 2, -1), (14, 19, 1, 1, -1), (13, 15, 1, 1, -1),
    }.Select(i => Definir(i.Item1, i.Item2, i.Item3, i.Item4, i.Item5)).ToArray();

    private static ItemDefinition Definir(byte grupo, short numero, byte largura, byte altura, int veste)
        => new() { Group = grupo, Number = numero, Width = largura, Height = altura, ItemSlot = veste < 0 ? null : new Veste(veste) };

    private sealed class Veste : ItemSlotType
    {
        public Veste(int lugar) => this.ItemSlots = [lugar];
    }
}
