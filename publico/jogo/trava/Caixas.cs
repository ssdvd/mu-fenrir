// Caixas de item: a que dá equipamento passa a dar sempre um item excelente, nunca zen. O Anel do Mago e as que não têm equipamento
// (joias, fogos, festa) seguem como no OpenMU. As fitas, os chocolates e a Caixa da Sorte têm lista nossa (ConteudoDasCaixas.cs). Nas outras o item sai da lista de excelentes da própria caixa ou, se ela não tem uma, do que ela já
// dava; as fases de itens e o limite de opções (fases.json) continuam valendo. As chances mudam no painel.
// A abertura original (ItemBoxDroppedPlugIn) fica desligada no preparo.sql.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Runtime.InteropServices;
using MUnique.OpenMU.DataModel.Configuration;
using MUnique.OpenMU.DataModel.Configuration.Items;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.PlayerActions.Items;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.Pathfinding;
using MUnique.OpenMU.PlugIns;
using static MUnique.OpenMU.GameLogic.PlugIns.IItemDropPlugIn;

public class ConfiguracaoDasCaixas
{
    [Display(Name = "Item full (%)", Description = "Chance de vir com sorte e 2 opções excelentes.")]
    public double Full { get; set; } = 2;

    [Display(Name = "Duas opções sem sorte (%)", Description = "Chance de vir com 2 opções excelentes, mas sem sorte. As outras vêm com uma opção.")]
    public double DuasOpcoes { get; set; } = 5;
}

/// <summary>O sorteio, sem jogador nem mapa, para o testes/fases usar o mesmo código.</summary>
public static class SorteioDaCaixa
{
    /// <summary>O que a caixa pode dar, ou vazio se ela não é de equipamento e segue o caminho do OpenMU.</summary>
    public static List<ItemDefinition> Possiveis(ItemDefinition caixa, byte nivel)
    {
        if (caixa.Group == 13 || (caixa is { Group: 14, Number: 11 } && nivel == 0))
        {
            return []; // o Anel do Mago, que não é caixa, e a Caixa da Sorte, que só dá joias
        }

        var grupos = caixa.DropItems.Where(g => g.SourceItemLevel == nivel).ToList();
        var deExcelentes = grupos.Where(g => g.ItemType == SpecialItemType.Excellent).ToList();
        return (deExcelentes.Count > 0 ? deExcelentes : grupos).SelectMany(g => g.PossibleItems)
            .Where(PodeSerExcelente).Distinct().ToList();
    }

    public static bool PodeSerExcelente(ItemDefinition d) => d.IsActive && d.MaximumSockets == 0 && Opcoes(d, ItemOptionTypes.Excellent) is not null;

    public static Item? Sortear(IDropGenerator gerador, ICollection<ItemDefinition> possiveis, ConfiguracaoDasCaixas regras)
    {
        if (gerador.GenerateItemDrop(new Grupo(possiveis)) is not { } item)
        {
            return null;
        }

        Acertar(item, regras);
        return item;
    }

    /// <summary>Sorteia quantas opções um item excelente leva e se ele é full. Também serve ao que cai dos monstros (ExcelenteDaCaca.cs).</summary>
    public static void Acertar(Item item, ConfiguracaoDasCaixas regras)
    {
        var definicao = item.Definition!;
        var sorte = Rand.NextInt(0, 10_000) / 100.0;
        var full = sorte < regras.Full;
        var opcoes = full || sorte < regras.Full + regras.DuasOpcoes ? 2 : 1;

        var excelentes = Opcoes(definicao, ItemOptionTypes.Excellent)!;
        opcoes = Math.Min(opcoes, excelentes.MaximumOptionsPerItem);
        var postas = Postas(item, ItemOptionTypes.Excellent);
        foreach (var sobra in postas.Skip(opcoes))
        {
            item.ItemOptions.Remove(sobra);
        }

        for (var i = postas.Count; i < opcoes; i++)
        {
            Por(item, excelentes.PossibleOptions.Where(o => item.ItemOptions.All(p => p.ItemOption != o)).SelectRandom());
        }

        // A sorte, fora do full, segue a chance normal do jogo, mas só em item de uma opção.
        var comSorte = Postas(item, ItemOptionTypes.Luck);
        if (full && comSorte.Count == 0)
        {
            Por(item, Opcoes(definicao, ItemOptionTypes.Luck)?.PossibleOptions.FirstOrDefault());
        }
        else if (!full && opcoes > 1)
        {
            comSorte.ForEach(s => item.ItemOptions.Remove(s));
        }
    }

    private static List<ItemOptionLink> Postas(Item item, ItemOptionType tipo)
        => item.ItemOptions.Where(o => object.Equals(o.ItemOption?.OptionType, tipo)).ToList();

    private static ItemOptionDefinition? Opcoes(ItemDefinition item, ItemOptionType tipo)
        => item.PossibleItemOptions.FirstOrDefault(d => d.PossibleOptions.Any(o => object.Equals(o.OptionType, tipo)));

    private static void Por(Item item, IncreasableItemOption? opcao)
    {
        if (opcao is not null)
        {
            item.ItemOptions.Add(new ItemOptionLink { ItemOption = opcao });
        }
    }

    // As coleções só nascem nas classes do banco; aqui é só uma ficha na memória.
    private sealed class Grupo : DropItemGroup
    {
        public Grupo(ICollection<ItemDefinition> possiveis)
        {
            this.Chance = 1;
            this.ItemType = SpecialItemType.Excellent;
            this.PossibleItems = possiveis;
        }
    }
}

[PlugIn]
[Display(Name = "Caixas de item excelente", Description = "Caixa de equipamento dá sempre um item excelente. As fitas, os chocolates e a Caixa da Sorte têm lista própria.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552435831")]
public class Caixas : IItemDropPlugIn, ISupportCustomConfiguration<ConfiguracaoDasCaixas>, ISupportDefaultCustomConfiguration
{
    private readonly ItemBoxDroppedPlugIn _original = new();

    public ConfiguracaoDasCaixas? Configuration { get; set; } = new();

    public object CreateDefaultConfig() => new ConfiguracaoDasCaixas();

    public async ValueTask HandleItemDropAsync(Player player, Item item, Point target, ItemDropArguments dropArgs)
    {
        if (item.Definition is not { DropItems.Count: > 0 } caixa)
        {
            return;
        }

        if (ConteudoDasCaixas.Tem(caixa, item.Level))
        {
            dropArgs.WasHandled = true;
            if (player.CurrentMap is { } aqui)
            {
                var premios = ConteudoDasCaixas.Sortear(caixa, player.GameContext.Configuration, player.GameContext.DropGenerator, this.Configuration ?? new());
                dropArgs.Success = premios.Count > 0;
                foreach (var (i, sorteado) in premios.Index())
                {
                    NivelDoAnel.Sortear(player.GameContext, sorteado);
                    var lugar = i == 0 ? player.Position : aqui.Terrain.GetRandomCoordinate(player.Position, 2);
                    await aqui.AddAsync(new DroppedItem(sorteado, lugar, aqui, player)).ConfigureAwait(false);
                }
            }

            return;
        }

        // Caixa com nível mínimo que o jogador não tem: o original recusa e explica.
        var possiveis = SorteioDaCaixa.Possiveis(caixa, item.Level);
        if (possiveis.Count == 0 || caixa.DropItems.Any(g => g.SourceItemLevel == item.Level && g.RequiredCharacterLevel > player.Level))
        {
            await this._original.HandleItemDropAsync(player, item, target, dropArgs).ConfigureAwait(false);
            return;
        }

        dropArgs.WasHandled = true;
        if (player.CurrentMap is { } mapa
            && SorteioDaCaixa.Sortear(player.GameContext.DropGenerator, possiveis, this.Configuration ?? new()) is { } premio)
        {
            dropArgs.Success = true;
            NivelDoAnel.Sortear(player.GameContext, premio);
            await mapa.AddAsync(new DroppedItem(premio, player.Position, mapa, player)).ConfigureAwait(false);
        }
    }
}
