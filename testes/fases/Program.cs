// Testa as fases de itens com o gerador de drops do próprio OpenMU e a configuração lida do banco, como o jogo faz ao subir.
// Passa por todas as fases, para a frente e para trás, e em cada uma sorteia em todos os monstros, caixas e prêmios de evento.
// Muda a fase do banco e deixa na que estava. Só rodar em cópia de teste. Uso: Fenrir.TesteFases <fases.json> [sorteios por grupo]
using System.Reflection;
using System.Text.Json;
using Fenrir.Trava;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using MUnique.OpenMU.DataModel.Configuration;
using MUnique.OpenMU.DataModel.Configuration.Items;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.Attributes;
using MUnique.OpenMU.Persistence.EntityFramework;
using Npgsql;

var lista = JsonDocument.Parse(File.ReadAllText(args[0])).RootElement;
var sorteios = args.Length > 1 ? int.Parse(args[1]) : 300;
var conexao = $"Server={Environment.GetEnvironmentVariable("DB_HOST")};Port=5432;User Id=postgres;Password={Environment.GetEnvironmentVariable("DB_ADMIN_PW")};Database=openmu;";
await new Conexao(conexao).InitializeAsync(default);
await using var banco = NpgsqlDataSource.Create(conexao);

var faseDaCategoria = lista.GetProperty("fases").EnumerateArray()
    .SelectMany(f => f.GetProperty("categorias").EnumerateArray().Select(c => (Categoria: c.GetString()!, Fase: f.GetProperty("fase").GetInt32())))
    .ToDictionary(c => c.Categoria, c => c.Fase);
var faseDoItem = lista.GetProperty("categorias").EnumerateObject()
    .SelectMany(c => c.Value.GetProperty("itens").EnumerateArray().Select(i => (Item: i.GetString()!.Split(' ')[0], Fase: faseDaCategoria[c.Name])))
    .ToDictionary(i => i.Item, i => i.Fase);
var ultima = faseDaCategoria.Values.Max();
var limite = lista.GetProperty("limite-de-opcoes-excelentes");
var (limiteComum, limiteJoia) = (limite.GetProperty("itens").GetInt32(), limite.GetProperty("aneis-e-pendentes").GetInt32());

var falhas = new List<string>();
void Confere(bool certo, string mensagem)
{
    if (!certo)
    {
        falhas.Add(mensagem);
    }
}

async Task<string> Sql(string texto) => (await banco.CreateCommand(texto).ExecuteScalarAsync())?.ToString() ?? string.Empty;

// Tudo que a fase pode mudar na configuração, e os itens que são de alguém.
const string Configuracao = """
    select md5(string_agg(t, '' order by t)) from (
      select 'i' || x::text t from config."ItemDefinition" x union all select 'g' || x::text from config."DropItemGroup" x union all
      select 'x' || x::text from config."ItemDropItemGroup" x union all select 'gi' || x::text from config."DropItemGroupItemDefinition" x union all
      select 'xi' || x::text from config."ItemDropItemGroupItemDefinition" x union all select 'mg' || x::text from config."MonsterDefinitionDropItemGroup" x union all
      select 'c' || x::text from config."ItemCrafting" x union all select 'r' || x::text from config."ItemCraftingResultItem" x union all
      select 's' || x::text from config."CastleSiegeConfiguration" x union all
      select 'q' || x::text from data."Item" x where "ItemStorageId" is null) q
    """;
const string Loja = """select md5(string_agg(x::text, '' order by "Id")) from config."CashShopProduct" x""";
const string DosJogadores = """select count(*) || md5(coalesce(string_agg(x::text, '' order by "Id"), '')) from data."Item" x where "ItemStorageId" is not null""";

var inicial = await Sql("select fase from fases.estado");
var itensDosJogadores = await Sql(DosJogadores);
var loja = await Sql(Loja);
var retrato = new Dictionary<int, string>();
var semDropNaUltima = new HashSet<short>();
var ordem = Enumerable.Range(1, ultima).Reverse().Concat(Enumerable.Range(1, ultima)).Append(1).ToList();
var testadas = new HashSet<int>();
try
{
    foreach (var fase in ordem)
    {
        await Sql($"select fases.aplicar({fase}, 'teste')");
        var agora = await Sql(Configuracao);
        Confere(retrato.TryAdd(fase, agora) || retrato[fase] == agora, $"a fase {fase} deu uma configuração diferente ao voltar a ela");
        Confere(await Sql(Loja) == loja, $"a fase {fase} mexeu na loja de cash");
        if (testadas.Add(fase))
        {
            await TestarFase(fase);
        }
    }

    Confere(await Sql($"select fases.aplicar({ordem[^1]}, 'teste')") is var resposta && resposta.Contains("já estava aplicada"), "repetir a fase aplicou de novo");
    Confere(await Sql(DosJogadores) == itensDosJogadores, "mudar de fase mexeu em item guardado por jogador ou loja");
    foreach (var invalida in new[] { 0, ultima + 1 })
    {
        try
        {
            await Sql($"select fases.aplicar({invalida})");
            falhas.Add($"aceitou a fase {invalida}");
        }
        catch (PostgresException)
        {
        }
    }
}
finally
{
    await Sql($"select fases.aplicar({inicial}, 'teste')");
}

foreach (var falha in falhas.Distinct().Take(40))
{
    Console.WriteLine("FALHA " + falha);
}

Console.WriteLine(falhas.Count == 0 ? $"TUDO OK: {ultima} fases, ida e volta" : $"{falhas.Distinct().Count()} falhas");
return falhas.Count == 0 ? 0 : 1;

async Task TestarFase(int fase)
{
    using var contexto = new PersistenceContextProvider(NullLoggerFactory.Instance, null).CreateNewConfigurationContext();
    var config = (await contexto.GetAsync<GameConfiguration>()).Single();
    var comAncient = faseDaCategoria["ancients"] <= fase;
    var gerador = new Gerador(config);
    int gerados = 0, ancients = 0, sockets = 0, maiorComum = 0, maiorJoia = 0;
    var vistos = new HashSet<ItemDefinition>();

    // Com a chance de fábrica (0,1%) a segunda e a terceira opção quase nunca sairiam, e o limite não seria posto à prova.
    foreach (var opcoes in config.ItemOptions.Where(o => o.PossibleOptions.Any(p => p.OptionType == ItemOptionTypes.Excellent)))
    {
        opcoes.AddChance = 0.9f;
    }

    bool Liberado(ItemDefinition d) => faseDoItem.TryGetValue($"{d.Group}-{d.Number}", out var f) && f <= fase;
    void Examinar(Item item, string origem)
    {
        var d = item.Definition!;
        gerados++;
        vistos.Add(d);
        Confere(Liberado(d), $"fase {fase}: {origem} deu {d.Name.ValueInNeutralLanguage} ({d.Group}-{d.Number})");
        var excelentes = item.ItemOptions.Count(o => o.ItemOption?.OptionType == ItemOptionTypes.Excellent);
        var joia = d.Group == 13;
        Confere(excelentes <= (joia ? limiteJoia : limiteComum), $"fase {fase}: {origem} deu {d.Name.ValueInNeutralLanguage} com {excelentes} opções excelentes");
        Confere(item.ItemOptions.Select(o => o.ItemOption).Distinct().Count() == item.ItemOptions.Count, $"fase {fase}: {origem} repetiu opção em {d.Name.ValueInNeutralLanguage}");
        maiorComum = joia ? maiorComum : Math.Max(maiorComum, excelentes);
        maiorJoia = joia ? Math.Max(maiorJoia, excelentes) : maiorJoia;
        ancients += item.ItemSetGroups.Any(g => g.AncientSetDiscriminator > 0) ? 1 : 0;
        sockets += item.SocketCount > 0 ? 1 : 0;
    }

    // Monstros e chefes: todos, com os grupos deles e os do mapa em que nascem (os de invasão e evento não têm lugar fixo: usam um mapa comum).
    var mapasDoMonstro = config.Maps.SelectMany(m => m.MonsterSpawns.Select(s => (s.MonsterDefinition, Mapa: m)))
        .Where(x => x.MonsterDefinition is not null).ToLookup(x => x.MonsterDefinition!.Number, x => x.Mapa);
    var comum = config.Maps.Single(m => m.Number == 0 && m.Discriminator == 0);
    var monstros = config.Monsters.Where(m => m.ObjectKind is NpcObjectKind.Monster or NpcObjectKind.Destructible && m.NumberOfMaximumItemDrops > 0).ToList();
    foreach (var monstro in monstros)
    {
        var nome = $"{monstro.Designation.ValueInNeutralLanguage} ({monstro.Number}, nível {(int?)monstro.Attributes.FirstOrDefault(a => a.AttributeDefinition == Stats.Level)?.Value})";
        var deuEquipamento = false;
        var especial = monstro.DropItemGroups.Any(g => g.Chance >= 1);
        foreach (var mapa in mapasDoMonstro[monstro.Number].DefaultIfEmpty(comum).Distinct())
        {
            // O sorteio como acontece no jogo, com as chances de fábrica.
            for (var i = 0; i < sorteios; i++)
            {
                foreach (var item in gerador.Matar(monstro, mapa))
                {
                    deuEquipamento |= item.Definition!.Group <= 11;
                    Examinar(item, nome);
                }
            }

            // Cada grupo por si, para os raros também saírem muitas vezes.
            foreach (var grupo in gerador.GruposDe(monstro, mapa))
            {
                for (var i = 0; i < Math.Max(sorteios / 10, 10); i++)
                {
                    if (gerador.Sortear(monstro, grupo) is { } item)
                    {
                        Examinar(item, $"{nome}, grupo {grupo.Description}");
                    }
                }
            }
        }

        // A volta começa pela última fase, com tudo liberado: quem dava equipamento lá tem de continuar dando em todas.
        if (fase == ultima && !deuEquipamento)
        {
            semDropNaUltima.Add(monstro.Number);
        }

        Confere(deuEquipamento || especial || semDropNaUltima.Contains(monstro.Number), $"fase {fase}: {nome} parou de dar equipamento");
    }

    // O que cai só em alguns mapas: o mesmo monstro, levado a todos os mapas, só dá o item nos da lista.
    foreach (var regra in lista.GetProperty("drops-por-mapa").EnumerateArray())
    {
        var item = regra.GetProperty("item").GetString()!;
        var mapas = regra.GetProperty("mapas").EnumerateArray().Select(m => short.Parse(m.GetString()!.Split(' ')[0])).ToHashSet();
        bool EhOItem(Item? i) => i is not null && $"{i.Definition!.Group}-{i.Definition.Number}" == item.Split(' ')[0];
        foreach (var mapa in config.Maps)
        {
            foreach (var monstro in monstros.Where(m => m.ObjectKind == NpcObjectKind.Monster && (m.Number is 39 or 350 or 361 || mapasDoMonstro[m.Number].Contains(mapa))))
            {
                var caiu = gerador.GruposDe(monstro, mapa).Except(monstro.DropItemGroups).Any(g => Enumerable.Range(0, 20).Any(_ => EhOItem(gerador.Sortear(monstro, g))));
                Confere(caiu == (mapas.Contains(mapa.Number) && faseDoItem[item.Split(' ')[0]] <= fase),
                    $"fase {fase}: {item} {(caiu ? "cai" : "não cai")} de {monstro.Designation.ValueInNeutralLanguage} no mapa {mapa.Number} {mapa.Name.ValueInNeutralLanguage}");
            }
        }

        if (fase == 1)
        {
            const int Mortes = 200_000;
            var (caca, onde) = (monstros.Single(m => m.Number == 354), config.Maps.First(m => mapas.Contains(m.Number)));
            var total = Enumerable.Range(0, Mortes).Sum(_ => gerador.Matar(caca, onde).Count(EhOItem));
            Confere(total > 0, $"{item} não caiu em {Mortes} mortes");
            Console.WriteLine($"   {item} em {onde.Name.ValueInNeutralLanguage}: {total} em {Mortes} mortes, uma a cada {Mortes / Math.Max(total, 1)}");
        }
    }

    // Joias dos monstros: a chance de cada uma, em mortes sorteadas como no jogo, por faixa de nível.
    var regraDasJoias = lista.GetProperty("joias-dos-monstros");
    var joias = regraDasJoias.GetProperty("itens").EnumerateArray().Select(j => config.Items.Single(i => $"{i.Group}-{i.Number}" == j.GetString()!.Split(' ')[0])).ToList();
    var chanceDeCada = regraDasJoias.GetProperty("chance-por-morte").GetDouble() / joias.Count;
    foreach (var monstro in monstros.Where(m => m.ObjectKind == NpcObjectKind.Monster))
    {
        // Enquanto a soma não passa de 1, um grupo a mais não tira nada dos outros (zen, itens comuns e excelentes).
        foreach (var mapa in mapasDoMonstro[monstro.Number].Distinct())
        {
            var soma = gerador.GruposDe(monstro, mapa).Where(g => g.Chance < 1).Sum(g => g.Chance);
            Confere(soma <= 1, $"fase {fase}: as chances de {monstro.Designation.ValueInNeutralLanguage} no mapa {mapa.Number} somam {soma:0.000}");
        }
    }

    if (fase == 1)
    {
        const int Mortes = 400_000;
        foreach (var (numeroDoMapa, numero) in new[] { (3, 26), (3, 29), (0, 14), (1, 5), (6, 39), (6, 48), (6, 62), (6, 75), (6, 565) })
        {
            var (monstro, mapa) = (config.Monsters.Single(m => m.Number == numero), config.Maps.Single(m => m.Number == numeroDoMapa && m.Discriminator == 0));
            var nivel = (int)monstro[Stats.Level];
            var caidos = Enumerable.Range(0, Mortes).SelectMany(_ => gerador.Matar(monstro, mapa)).GroupBy(i => i.Definition!).ToDictionary(g => g.Key, g => g.Count());
            foreach (var joia in joias)
            {
                var (vieram, esperado) = (caidos.GetValueOrDefault(joia), joia.DropLevel <= nivel ? Mortes * chanceDeCada : 0);
                Confere(Math.Abs(vieram - esperado) <= 5 * Math.Sqrt(esperado), $"{joia.Name.ValueInNeutralLanguage} do nível {nivel}: {vieram} em {Mortes} mortes, esperava {esperado:0}");
            }

            var total = joias.Sum(j => caidos.GetValueOrDefault(j));
            var comuns = caidos.Where(c => c.Key.Group <= 11).Sum(c => c.Value);
            Console.WriteLine($"   nível {nivel}: {100.0 * total / Mortes:0.000}% de joias ({string.Join(", ", joias.Select(j => $"{j.Name.ValueInNeutralLanguage[9..]} {caidos.GetValueOrDefault(j)}"))}); equipamento {100.0 * comuns / Mortes:0.0}%");
        }
    }

    // Excelentes de monstro: a chance por morte, também nos altos, que usam a cópia da fase. O Program põe 90% na segunda opção: o Acertar tem de tirar a sobra.
    var regraDoExcelente = lista.GetProperty("excelente-dos-monstros");
    foreach (var (numeroDoMapa, numero) in new[] { (3, 26), (0, 14), (1, 5), (6, 39), (6, 75), (6, 565) })
    {
        var (monstro, mapa) = (config.Monsters.Single(m => m.Number == numero), config.Maps.Single(m => m.Number == numeroDoMapa && m.Discriminator == 0));
        var chance = gerador.GruposDe(monstro, mapa).Where(g => g.ItemType == SpecialItemType.Excellent && g.Chance < 1).Sum(g => g.Chance);
        var daCopia = gerador.GruposDe(monstro, mapa).Any(g => g.ItemType == SpecialItemType.Excellent && g.Chance < 1 && g.PossibleItems.Count > 0);
        var chanceDoExcelente = regraDoExcelente.GetProperty(daCopia ? "chance-nos-mais-altos" : "chance-por-morte").GetDouble();
        Confere(Math.Abs(chance - chanceDoExcelente) < 1e-9, $"fase {fase}: excelente do nível {(int)monstro[Stats.Level]} a {chance}, esperava {chanceDoExcelente}");
        if (fase == 1 && monstro[Stats.Level] >= 40)
        {
            const int Mortes = 400_000, Excelentes = 20_000;
            bool EhExcelente(Item i) => i.ItemOptions.Any(o => o.ItemOption?.OptionType == ItemOptionTypes.Excellent);
            var (caiu, esperado) = (Enumerable.Range(0, Mortes).Sum(_ => gerador.Matar(monstro, mapa).Count(EhExcelente)), Mortes / 2000.0);
            Confere(Math.Abs(caiu - esperado) <= 5 * Math.Sqrt(esperado), $"excelente do nível {(int)monstro[Stats.Level]}: {caiu} em {Mortes} mortes, esperava {esperado:0}");
            var (grupo, regras, cheios, tirados) = (gerador.GruposDe(monstro, mapa).First(g => g.ItemType == SpecialItemType.Excellent && g.Chance < 1), new ConfiguracaoDasCaixas(), 0, 0);
            for (var i = 0; i < Excelentes; i++)
            {
                if (gerador.Sortear(monstro, grupo) is not { } item || !EhExcelente(item))
                {
                    continue;
                }

                tirados++;
                SorteioDaCaixa.Acertar(item, regras);
                Examinar(item, $"caça no nível {(int)monstro[Stats.Level]}");
                cheios += item.ItemOptions.Count(o => o.ItemOption?.OptionType == ItemOptionTypes.Excellent) == 2 && item.ItemOptions.Any(o => o.ItemOption?.OptionType == ItemOptionTypes.Luck) ? 1 : 0;
            }

            var full = tirados * regras.Full / 100;
            Confere(tirados > 0 && Math.Abs(cheios - full) <= 5 * Math.Sqrt(full), $"caça no nível {(int)monstro[Stats.Level]}: {cheios} full em {tirados}, esperava {full:0}");
            Console.WriteLine($"   nível {(int)monstro[Stats.Level]}: {caiu} excelentes em {Mortes} mortes, um a cada {Mortes / Math.Max(caiu, 1)}; {100.0 * cheios / Math.Max(tirados, 1):0.0}% full");
        }
    }

    // Caixas, com os grupos de cada nível juntos (como ao abrir) e cada um por si.
    var caixas = 0;
    var (deEquipamento, comLista) = (new List<string>(), new List<string>());
    foreach (var caixa in config.Items.Where(i => i.DropItems.Count > 0))
    {
        foreach (var grupos in caixa.DropItems.GroupBy(g => g.SourceItemLevel))
        {
            caixas++;
            var nome = $"{caixa.Name.ValueInNeutralLanguage}+{grupos.Key}";
            if (ConteudoDasCaixas.Tem(caixa, grupos.Key))
            {
                comLista.Add(nome);
                for (var i = 0; i < sorteios; i++)
                {
                    var itens = ConteudoDasCaixas.Sortear(caixa, config, gerador.Original, new());
                    Confere(itens.Count > 0, $"fase {fase}: {nome} ficou sem prêmio");
                    itens.ForEach(item => Examinar(item, nome));
                }

                continue;
            }

            if (SorteioDaCaixa.Possiveis(caixa, grupos.Key) is { Count: > 0 } possiveis)
            {
                deEquipamento.Add(nome);
                for (var i = 0; i < sorteios; i++)
                {
                    var item = SorteioDaCaixa.Sortear(gerador.Original, possiveis, new());
                    Confere(item?.ItemOptions.Any(o => o.ItemOption?.OptionType == ItemOptionTypes.Excellent) is true, $"fase {fase}: {nome} não deu item excelente");
                    if (item is not null)
                    {
                        Examinar(item, nome);
                    }
                }

                continue;
            }

            for (var i = 0; i < sorteios; i++)
            {
                if (gerador.Original.GenerateItemDrop(grupos).Item is { } item)
                {
                    Examinar(item, nome);
                }
            }

            foreach (var grupo in grupos.Where(g => g.PossibleItems.Count > 0))
            {
                for (var i = 0; i < sorteios; i++)
                {
                    var item = gerador.Original.GenerateItemDrop(grupo);
                    Confere(item is not null, $"fase {fase}: {nome} ficou sem prêmio em {grupo.Description}");
                    if (item is not null)
                    {
                        Examinar(item, nome);
                    }
                }
            }
        }
    }

    Confere(comLista.Count == 10, $"fase {fase}: esperava a Caixa da Sorte, as 3 fitas e os 3 chocolates nos dois níveis, achei {string.Join(", ", comLista)}");
    foreach (var nivel in Enumerable.Range(8, 5))
    {
        Confere(deEquipamento.Contains($"Box of Luck+{nivel}"), $"fase {fase}: a Kundun +{nivel - 7} não dá só excelente");
    }

    if (fase == 1)
    {
        const int Abertas = 200_000;
        var (regras, kundun) = (new ConfiguracaoDasCaixas(), config.Items.Single(i => i.Group == 14 && i.Number == 11));
        var possiveis = SorteioDaCaixa.Possiveis(kundun, 12).Where(d => d.Group <= 11).ToList();
        int full = 0, duas = 0;
        for (var i = 0; i < Abertas; i++)
        {
            var item = SorteioDaCaixa.Sortear(gerador.Original, possiveis, regras)!;
            var sorte = item.ItemOptions.Any(o => o.ItemOption?.OptionType == ItemOptionTypes.Luck);
            var opcoes = item.ItemOptions.Count(o => o.ItemOption?.OptionType == ItemOptionTypes.Excellent);
            full += opcoes == 2 && sorte ? 1 : 0;
            duas += opcoes == 2 && !sorte ? 1 : 0;
        }

        foreach (var (nome, vieram, chance) in new[] { ("full", full, regras.Full), ("com 2 opções sem sorte", duas, regras.DuasOpcoes) })
        {
            var esperado = Abertas * chance / 100;
            Confere(Math.Abs(vieram - esperado) <= 5 * Math.Sqrt(esperado), $"Kundun +5: {vieram} {nome} em {Abertas}, esperava {esperado:0}");
        }

        Console.WriteLine($"   só excelente em {string.Join(", ", deEquipamento)}");
        // Anéis e pendentes: o OpenMU dá +0, e o plugin sorteia o nível. As outras peças da caixa não mudam.
        var (niveis, joias13) = (new ConfiguracaoDoNivel(), config.Items.Where(i => i.Group == 13 && i.IsActive && i.PossibleItemOptions.Any(o => o.PossibleOptions.Any(p => p.OptionType == ItemOptionTypes.Excellent))).ToList());
        var porNivel = new int[5];
        for (var i = 0; i < Abertas; i++)
        {
            var item = SorteioDaCaixa.Sortear(gerador.Original, joias13, regras)!;
            Confere(item.Level == 0, $"{item.Definition!.Name.ValueInNeutralLanguage} excelente já saía +{item.Level} do OpenMU");
            var antes = item.ItemOptions.ToList();
            NivelDoAnel.Sortear(item, niveis);
            Confere(item.Level <= item.Definition!.MaximumItemLevel && item.ItemOptions.SequenceEqual(antes), $"{item.Definition.Name.ValueInNeutralLanguage} passou do máximo ou mudou de opções");
            porNivel[item.Level]++;
            var outro = SorteioDaCaixa.Sortear(gerador.Original, possiveis, regras)!;
            NivelDoAnel.Sortear(outro, niveis);
            Confere(outro.Level == 0, $"{outro.Definition!.Name.ValueInNeutralLanguage} ganhou nível");
        }

        double[] chances = [100 - niveis.Mais1 - niveis.Mais2 - niveis.Mais3 - niveis.Mais4, niveis.Mais1, niveis.Mais2, niveis.Mais3, niveis.Mais4];
        foreach (var (nivel, chance) in chances.Index())
        {
            var esperado = Abertas * chance / 100;
            Confere(Math.Abs(porNivel[nivel] - esperado) <= 5 * Math.Sqrt(esperado), $"anéis e pendentes +{nivel}: {porNivel[nivel]} em {Abertas}, esperava {esperado:0}");
        }

        Console.WriteLine($"   {joias13.Count} anéis e pendentes excelentes: {string.Join(", ", porNivel.Select((n, i) => $"+{i} {100.0 * n / Abertas:0.0}%"))}");
        var naCaixa = Enumerable.Range(8, 5).Select(n => $"+{n - 7} {SorteioDaCaixa.Possiveis(kundun, (byte)n).Count(d => d.Group == 13)} de {SorteioDaCaixa.Possiveis(kundun, (byte)n).Count}");
        Console.WriteLine($"   anéis e pendentes entre os itens de cada Kundun: {string.Join(", ", naCaixa)}");
        var semRegra = config.Items.Where(i => i.Group == 13 && i.IsActive && !joias13.Contains(i)).Select(i => i.Name.ValueInNeutralLanguage);
        Console.WriteLine($"   máximo deles: {string.Join(", ", joias13.Select(i => $"{i.Name.ValueInNeutralLanguage} +{i.MaximumItemLevel}"))}; sem excelente: {string.Join(", ", semRegra)}");
        MedirCaixas(config, gerador.Original);
        Console.WriteLine($"   Kundun +5: {100.0 * full / Abertas:0.00}% full e {100.0 * duas / Abertas:0.00}% com 2 opções sem sorte, em {Abertas} abertas");
    }

    // Prêmios de evento (Chaos Castle, Blood Castle e os outros).
    var premios = config.MiniGameDefinitions.SelectMany(m => m.Rewards.Where(r => r.ItemReward is not null).Select(r => (Nome: $"{m.Name}", r.ItemReward))).ToList();
    foreach (var (nome, grupo) in premios)
    {
        for (var i = 0; i < sorteios; i++)
        {
            var item = gerador.Original.GenerateItemDrop(grupo!);
            Confere(item is not null, $"fase {fase}: prêmio de {nome} ficou vazio");
            if (item is not null)
            {
                Examinar(item, $"prêmio de {nome}");
            }
        }
    }

    // O que não é sorteado: resultado das receitas, lojas e missões.
    var receitas = config.Monsters.SelectMany(m => m.ItemCraftings.Select(c => (Npc: m, Receita: c))).ToList();
    foreach (var (npc, receita) in receitas)
    {
        var resultados = receita.SimpleCraftingSettings?.ResultItems.Where(r => r.ItemDefinition is not null).ToList() ?? [];
        foreach (var r in resultados)
        {
            Confere(Liberado(r.ItemDefinition!), $"fase {fase}: a receita {receita.Name} faz {r.ItemDefinition!.Name.ValueInNeutralLanguage}");
        }
    }

    var ofertas = config.Monsters.Where(m => m.MerchantStore is not null).SelectMany(m => m.MerchantStore!.GetOfferedItems().Select(i => (Npc: m, Item: i))).ToList();
    foreach (var (npc, item) in ofertas)
    {
        Confere(Liberado(item.Definition!), $"fase {fase}: {npc.Designation.ValueInNeutralLanguage} vende {item.Definition!.Name.ValueInNeutralLanguage}");
    }

    var missoes = config.Monsters.SelectMany(m => m.Quests).SelectMany(q => q.Rewards).Where(r => r.ItemReward?.Definition is not null).ToList();
    foreach (var premio in missoes)
    {
        var item = premio.ItemReward!;
        Confere(Liberado(item.Definition!), $"fase {fase}: missão dá {item.Definition!.Name.ValueInNeutralLanguage}");
        Confere(!item.HasSkill || item.Definition!.Skill is not null, $"fase {fase}: missão dá {item.Definition!.Name.ValueInNeutralLanguage} com habilidade que ele não tem");
        Confere(item.ItemOptions.All(o => item.Definition!.PossibleItemOptions.Any(p => p.PossibleOptions.Contains(o.ItemOption!))), $"fase {fase}: missão dá {item.Definition!.Name.ValueInNeutralLanguage} com opção que ele não tem");
    }

    // Toda classe tem um set completo que cai no jogo. O Gladiador não usa elmo e o Lutador não usa luva de set.
    var melhores = new List<string>();
    foreach (var (classe, numero, pecas) in new (string, int, int[])[]
        { ("Mago", 0, [7, 8, 9, 10, 11]), ("Cavaleiro", 4, [7, 8, 9, 10, 11]), ("Elfa", 8, [7, 8, 9, 10, 11]), ("Gladiador", 12, [8, 9, 10, 11]),
          ("Lorde", 16, [7, 8, 9, 10, 11]), ("Invocadora", 20, [7, 8, 9, 10, 11]), ("Lutador", 24, [7, 8, 9, 11]) })
    {
        var completos = vistos.Where(d => d.Group is >= 7 and <= 11 && d.DropsFromMonsters && d.QualifiedCharacters.Any(c => c.Number == numero))
            .GroupBy(d => d.Number).Where(s => pecas.All(p => s.Any(d => d.Group == p))).OrderByDescending(s => s.Max(d => d.DropLevel)).ToList();
        Confere(completos.Count > 0, $"fase {fase}: {classe} não tem nenhum set completo");
        melhores.Add($"{classe} {completos.Count} (melhor: {completos.FirstOrDefault()?.First(d => d.Group == 8).Name.ValueInNeutralLanguage})");
    }

    // Os itens da loja do jogo não seguem as fases: ficam fora da lista, desde que só se consigam lá.
    Confere(await Sql("""select count(*) from config."ItemDefinition" d where not exists (select from fases.item i where i.grupo = d."Group" and i.numero = d."Number") and (d."DropsFromMonsters" or not exists (select from config."CashShopProduct" p where p."ItemDefinitionId" = d."Id"))""") == "0", "há item do banco que não está em nenhuma categoria do fases.json");

    // O limite: ninguém passou dele (acima), e com a chance alta os dois foram alcançados.
    Confere(maiorComum == limiteComum && maiorJoia == limiteJoia, $"fase {fase}: o máximo de opções visto foi {maiorComum} em itens e {maiorJoia} em anéis e pendentes");
    Confere(comAncient ? ancients > 0 : ancients == 0, $"fase {fase}: {ancients} ancients");
    Confere(faseDaCategoria["sockets"] <= fase || sockets == 0, $"fase {fase}: {sockets} itens com socket");
    foreach (var d in config.Items)
    {
        Confere(d.IsActive == Liberado(d), $"fase {fase}: {d.Name.ValueInNeutralLanguage} devia estar {(Liberado(d) ? "liberado" : "bloqueado")}");
    }

    Console.WriteLine($"   sets completos: {string.Join(", ", melhores)}");
    Console.WriteLine($"{(falhas.Count == 0 ? "ok" : "com falhas,")} fase {fase}: {gerados} itens de {monstros.Count} monstros, {caixas} caixas e {premios.Count} prêmios ({vistos.Count} itens diferentes, {ancients} ancients, "
        + $"{sockets} com socket); máximo de {maiorComum} e {maiorJoia} excelentes; {receitas.Count} receitas, {ofertas.Count} ofertas em lojas, {missoes.Count} prêmios de missão");
}

/// <summary>O gerador do OpenMU. O sorteio ao matar um monstro pede um jogador em jogo; aqui se chamam os mesmos passos internos sem ele.</summary>
// O que sai de cada caixa com lista nossa: só o combinado, com as chances combinadas. Os números daqui são os aprovados, escritos de novo de propósito.
void MedirCaixas(GameConfiguration config, IDropGenerator sorteador)
{
    const int Abertas = 40_000;
    void Perto(string oque, int vieram, double porCento)
    {
        var esperado = Abertas * porCento / 100;
        Confere(Math.Abs(vieram - esperado) <= 5 * Math.Sqrt(esperado), $"{oque}: {vieram} em {Abertas}, esperava {esperado:0}");
    }

    foreach (var (grupo, numero) in new (byte, short)[] { (14, 11), (14, 32), (14, 33), (14, 34), (12, 32), (12, 33), (12, 34) })
    {
        var caixa = config.Items.Single(i => i.Group == grupo && i.Number == numero);
        var nome = caixa.Name.ValueInNeutralLanguage;
        var abertas = Enumerable.Range(0, Abertas).Select(_ => ConteudoDasCaixas.Sortear(caixa, config, sorteador, new())).ToList();
        var itens = abertas.SelectMany(a => a).ToList();
        var porTipo = abertas.GroupBy(a => a[0].Definition!).ToDictionary(g => $"{g.Key.Group}-{g.Key.Number}", g => g.ToList());
        if (numero is 11 || (grupo, numero) is (14, 32))
        {
            (string Joia, double Chance, int De, int Ate)[] certo = numero == 11
                ? [("12-15", 40, 1, 3), ("14-13", 28, 1, 2), ("14-14", 22, 1, 2), ("14-16", 5, 1, 1), ("14-22", 3, 1, 1), ("14-42", 1, 1, 1), ("14-31", 1, 1, 1)]
                : [("12-15", 15, 3, 5), ("14-13", 25, 2, 4), ("14-14", 25, 2, 4), ("14-16", 15, 1, 3), ("14-22", 10, 1, 2), ("14-42", 7, 1, 2), ("14-31", 3, 1, 1)];
            Confere(porTipo.Keys.Order().SequenceEqual(certo.Select(c => c.Joia).Order()) && abertas.All(a => a.Select(i => i.Definition).Distinct().Count() == 1), $"{nome} deu {string.Join(", ", porTipo.Keys)}");
            foreach (var (joia, chance, de, ate) in certo)
            {
                var quantas = porTipo.GetValueOrDefault(joia, []).Select(a => a.Count).ToList();
                Perto($"{nome}, {joia}", quantas.Count, chance);
                Confere(quantas.Count > 0 && quantas.Min() == de && quantas.Max() == ate, $"{nome}: {joia} fora de {de} a {ate}");
            }

            Console.WriteLine($"   {nome}: {1.0 * itens.Count / Abertas:0.00} joias por caixa; {string.Join(", ", porTipo.OrderByDescending(p => p.Value.Count).Select(p => $"{p.Key} {100.0 * p.Value.Count / Abertas:0.0}%"))}");
            continue;
        }

        Confere(abertas.All(a => a.Count == 1) && itens.All(i => i.Level == 0 && i.ItemOptions.Any(o => o.ItemOption?.OptionType == ItemOptionTypes.Excellent)), $"{nome}: item normal, com nível ou mais de um");
        var definicoes = itens.Select(i => i.Definition!).Distinct().ToList();
        Confere(!definicoes.Any(d => d.Group == 12), $"{nome} deu asa");
        Confere(definicoes.All(d => (numero == 33 && grupo == 14) ? d.Group == 13 : d.Group <= 11), $"{nome} deu item de outro tipo");
        if ((grupo, numero) is (14, 33))
        {
            Confere(porTipo.Count == 12, $"{nome}: {porTipo.Count} anéis e pendentes, esperava 12");
            porTipo.ToList().ForEach(p => Perto($"{nome}, {p.Key}", p.Value.Count, 100.0 / 12));
        }
        else if ((grupo, numero) is (14, 34))
        {
            // Pelas armaduras, calças e o resto de cada faixa, somados às armas dela.
            short[] segunda = [17, 20, 61], terceira = [21, 22, 23, 24, 28, 43];
            int Faixa(ItemDefinition d) => d.Group >= 7 ? (terceira.Contains(d.Number) ? 3 : segunda.Contains(d.Number) ? 2 : 1) : d.DropLevel >= 111 ? 3 : d.DropLevel >= 100 ? 2 : 1;
            foreach (var (faixa, chance) in new[] { (1, 60), (2, 25), (3, 15) })
            {
                Perto($"{nome}, faixa {faixa}", itens.Count(i => Faixa(i.Definition!) == faixa), chance);
            }
        }

        var classes = config.CharacterClasses.Where(c => c.CanGetCreated).ToList();
        var semNada = grupo == 14 && numero == 33 ? [] : classes.Where(c => !definicoes.Any(d => d.Group is 8 or 9 && d.QualifiedCharacters.Contains(c))).Select(c => c.Name.ValueInNeutralLanguage).ToList();
        Confere(semNada.Count == 0, $"{nome}: nenhum set para {string.Join(", ", semNada)}");
        Console.WriteLine($"   {nome}: {definicoes.Count} itens, nível médio {itens.Average(i => i.Definition!.DropLevel):0}, {100.0 * itens.Count(i => i.Definition!.Group <= 6) / Abertas:0}% armas e escudos");
    }

    var cores = Enumerable.Range(0, Abertas).Select(_ => Fitas.SortearCor()).CountBy(c => c).ToDictionary();
    Perto("fita vermelha", cores[32], 50);
    Perto("fita verde", cores[33], 35);
    Perto("fita azul", cores[34], 15);
}

internal class Gerador
{
    private const BindingFlags Interno = BindingFlags.Instance | BindingFlags.NonPublic;
    private static readonly MethodInfo Repartir = typeof(DefaultDropGenerator).GetMethod("PartitionDropGroups", Interno)!;
    private static readonly MethodInfo Gerar = typeof(DefaultDropGenerator).GetMethod("GenerateDrops", Interno)!;
    private static readonly MethodInfo DoGrupo = typeof(DefaultDropGenerator).GetMethod("GenerateItemDropOrMoney", Interno)!;
    private readonly List<DropItemGroup> _certos;
    private readonly List<DropItemGroup> _porChance;

    public Gerador(GameConfiguration config)
    {
        this.Original = new DefaultDropGenerator(config, Rand.GetRandomizer());
        this._certos = this.Lista("_guaranteedDropGroups");
        this._porChance = this.Lista("_chanceDropGroups");
    }

    public DefaultDropGenerator Original { get; }

    public IEnumerable<DropItemGroup> GruposDe(MonsterDefinition monstro, GameMapDefinition mapa)
    {
        this.Preparar(monstro, mapa);
        return [.. this._certos, .. this._porChance];
    }

    public IEnumerable<Item> Matar(MonsterDefinition monstro, GameMapDefinition mapa)
    {
        this.Preparar(monstro, mapa);
        var (itens, _) = ((IList<Item>?, uint))Gerar.Invoke(this.Original, [monstro, 0])!;
        return itens ?? [];
    }

    public Item? Sortear(MonsterDefinition monstro, DropItemGroup grupo) => (Item?)DoGrupo.Invoke(this.Original, [monstro, grupo, 0, null]);

    private List<DropItemGroup> Lista(string campo) => (List<DropItemGroup>)typeof(DefaultDropGenerator).GetField(campo, Interno)!.GetValue(this.Original)!;

    private void Preparar(MonsterDefinition monstro, GameMapDefinition mapa)
    {
        this._certos.Clear();
        this._porChance.Clear();
        Repartir.Invoke(this.Original, [monstro.DropItemGroups, null]);
        if (monstro.ObjectKind != NpcObjectKind.Destructible)
        {
            Repartir.Invoke(this.Original, [mapa.DropItemGroups, monstro]);
        }
    }
}

/// <summary>O teste usa o usuário administrador do banco para tudo.</summary>
internal class Conexao(string texto) : IDatabaseConnectionSettingProvider
{
    public Task? Initialization => null;

    public Task InitializeAsync(CancellationToken cancellationToken)
    {
        ConnectionConfigurator.Initialize(this);
        return Task.CompletedTask;
    }

    public ConnectionSetting GetConnectionSetting<TContextType>()
        where TContextType : DbContext => this.GetConnectionSetting(typeof(TContextType));

    public ConnectionSetting GetConnectionSetting(Type contextType)
        => new() { ContextTypeName = contextType.FullName, ConnectionString = texto, DatabaseEngine = DatabaseEngine.Npgsql };
}
