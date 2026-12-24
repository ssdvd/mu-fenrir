// Muda os itens de lugar dentro do mesmo depósito do OpenMU, sem tirar nenhum dele. Só troca o ItemSlot de cada item: nada é criado, apagado,
// juntado ou passado para outro dono, então para o banco é a mesma linha com outro lugar.
namespace Fenrir.Trava;

using System.Runtime.CompilerServices;
using MUnique.OpenMU.DataModel;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;

public static class Deposito
{
    /// <summary>As grades da mochila: a principal e cada extensão. Os 12 primeiros lugares são o corpo, e a loja pessoal é outro depósito.</summary>
    public static List<Grade> GradesDaMochila(IStorage mochila)
        => [new(InventoryConstants.EquippableSlotsCount, InventoryConstants.InventoryRows),
            .. mochila.Extensions.Select((_, i) => new Grade(InventoryConstants.FirstExtensionItemSlotIndex + (i * InventoryConstants.RowsOfOneExtension * InventoryConstants.RowSize), InventoryConstants.RowsOfOneExtension))];

    /// <summary>As grades do baú: a de cima e, no expandido, a de baixo. Para o servidor é uma só; para o cliente são duas janelas.</summary>
    public static List<Grade> GradesDoBau(IStorage bau)
        => bau.ContainsSlot(InventoryConstants.WarehouseSize)
            ? [new(0, InventoryConstants.WarehouseRows), new(InventoryConstants.WarehouseSize, InventoryConstants.WarehouseRows)]
            : [new(0, InventoryConstants.WarehouseRows)];

    /// <summary>O que muda de lugar para onde. Vazio se já está organizado, nulo se não cabe.</summary>
    public static List<(Item Item, byte De, byte Para)>? Planejar(IStorage deposito, List<Grade> grades)
    {
        var itens = deposito.Items.Where(i => i.ItemSlot >= grades[0].Inicio).ToList();
        return Arrumacao.Planejar(itens.ConvertAll(Ver), grades) is { } lugares
            ? itens.Select((item, i) => (item, item.ItemSlot, (byte)lugares[i])).Where(m => m.ItemSlot != m.Item3).ToList()
            : null;
    }

    /// <summary>Aplica o plano de uma vez. Se algo mudou desde o plano ou não encaixar, tudo fica como estava e devolve falso.</summary>
    public static bool Aplicar(IStorage deposito, List<(Item Item, byte De, byte Para)> plano)
    {
        // Pega tudo antes de mexer: se uma versão nova do OpenMU mudar isto por dentro, falha aqui, com os itens no lugar.
        var partes = deposito.Extensions.Prepend(deposito).Cast<Storage>()
            .Select(p => (Parte: p, Itens: Itens(p), Usadas: Usadas(p), Corpo: Corpo(p), Inicio: Inicio(p))).ToList();
        if (plano.Any(m => m.Item.ItemSlot != m.De || deposito.GetItem(m.De) != m.Item))
        {
            return false;
        }

        var antes = partes.ConvertAll(p => ((Item?[])p.Itens.Clone(), (bool[,])p.Usadas.Clone()));
        var mudam = new Dictionary<object, byte>(plano.Select(m => KeyValuePair.Create<object, byte>(m.Item, m.Para)), ReferenceEqualityComparer.Instance);
        var todos = partes.SelectMany(p => p.Itens.Skip(p.Corpo)).OfType<Item>().ToList();
        foreach (var (_, itens, usadas, corpo, _) in partes)
        {
            Array.Clear(itens, corpo, itens.Length - corpo);
            Array.Clear(usadas);
        }

        foreach (var item in todos)
        {
            var lugar = mudam.GetValueOrDefault(item, item.ItemSlot);
            var parte = partes.Find(p => p.Parte.ContainsSlot(lugar));
            if (parte.Parte is null || lugar - parte.Inicio < parte.Corpo || !Por(parte.Parte, (byte)(lugar - parte.Inicio), item))
            {
                for (var i = 0; i < partes.Count; i++)
                {
                    antes[i].Item1.CopyTo(partes[i].Itens, 0);
                    Array.Copy(antes[i].Item2, partes[i].Usadas, antes[i].Item2.Length);
                }

                return false;
            }
        }

        // Só agora, com tudo encaixado, os itens ganham o lugar novo.
        plano.ForEach(m => m.Item.ItemSlot = m.Para);
        return true;
    }

    private static Peca Ver(Item item)
    {
        var definicao = item.Definition!;
        var vestir = definicao.ItemSlot?.ItemSlots.DefaultIfEmpty(-1).Min() ?? -1;
        return new(item.ItemSlot, definicao.Group, definicao.Number, item.Level, definicao.Width, definicao.Height, vestir, vestir < 0 ? item.Durability : 0);
    }

    [UnsafeAccessor(UnsafeAccessorKind.Method, Name = "get_ItemArray")]
    private static extern Item?[] Itens(Storage parte);

    [UnsafeAccessor(UnsafeAccessorKind.Field, Name = "_usedSlots")]
    private static extern ref bool[,] Usadas(Storage parte);

    [UnsafeAccessor(UnsafeAccessorKind.Field, Name = "_boxOffset")]
    private static extern ref int Corpo(Storage parte);

    [UnsafeAccessor(UnsafeAccessorKind.Field, Name = "_slotOffset")]
    private static extern ref int Inicio(Storage parte);

    [UnsafeAccessor(UnsafeAccessorKind.Method, Name = "AddItemInternal")]
    private static extern bool Por(Storage parte, byte lugar, Item item);
}
