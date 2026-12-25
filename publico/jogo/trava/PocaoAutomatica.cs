// Poção automática do VIP: bebe sozinho quando a vida ou a mana cai abaixo do limite, jogando à mão, no MU Helper ou no /offlevel. O MU
// Helper já fazia isso para todos, só com a vida e só com ele ligado. Bebe das poções comuns da mochila, da maior para a menor; as de elite,
// da loja, ficam para o jogador. O botão no inventário (NaTela.cs) ou o /pocao mudam o limite, guardado por conta em vip.pocao (vip.sql).
namespace Fenrir.Trava;

using System.Collections.Concurrent;
using System.ComponentModel.DataAnnotations;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.AttributeSystem;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.Attributes;
using MUnique.OpenMU.GameLogic.PlayerActions.ItemConsumeActions;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands.Arguments;
using MUnique.OpenMU.Persistence;
using MUnique.OpenMU.PlugIns;

[PlugIn]
[Display(Name = "Poção automática", Description = "O VIP bebe poção sozinho quando a vida ou a mana cai abaixo do limite.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-564950000015")]
public class PocaoAutomatica : IPeriodicTaskPlugIn, IAttackableGotHitPlugIn
{
    public const int Padrao = 50;

    // Um pouco mais que a espera do próprio jogo entre duas poções, que é de meio segundo.
    private static readonly TimeSpan Intervalo = TimeSpan.FromMilliseconds(600);

    // Números do grupo 14.
    private static readonly short[] DeVida = [3, 2, 1, 0];
    private static readonly short[] DeMana = [6, 5, 4];

    private static readonly ItemConsumeAction Consumo = new();
    private static readonly ConcurrentDictionary<Guid, int> Limites = new();
    private static readonly ConditionalWeakTable<Player, Vez> Vezes = new();

    public static async ValueTask<int> LimiteAsync(Player player)
    {
        var conta = player.Account!.GetId();
        if (!Limites.TryGetValue(conta, out var limite))
        {
            limite = await BancoDaLoja.LerAsync("select limite from vip.pocao where conta = $1", conta).ConfigureAwait(false) as int? ?? Padrao;
            Limites[conta] = limite;
        }

        return limite;
    }

    public static async ValueTask MudarAsync(Player player, int limite)
    {
        var conta = player.Account!.GetId();
        await BancoDaLoja.LerAsync("insert into vip.pocao values ($1, $2) on conflict (conta) do update set limite = excluded.limite", conta, limite).ConfigureAwait(false);
        Limites[conta] = limite;
    }

    /// <summary>Na hora do golpe, para não esperar o próximo segundo.</summary>
    public void AttackableGotHit(IAttackable attackable, IAttacker attacker, HitInfo hitInfo)
    {
        if (attackable is Player player && Vip.Ativo(player))
        {
            _ = TentarAsync(player);
        }
    }

    /// <summary>O OpenMU chama a cada segundo, uma vez por servidor. Cobre a mana e a vida que cai sem golpe, como no veneno.</summary>
    public async ValueTask ExecuteTaskAsync(GameContext gameContext)
    {
        foreach (var player in await gameContext.GetPlayersAsync().ConfigureAwait(false))
        {
            if (Vip.Ativo(player))
            {
                await TentarAsync(player).ConfigureAwait(false);
            }
        }
    }

    public void ForceStart()
    {
        // Roda sozinho.
    }

    private static async Task TentarAsync(Player player)
    {
        try
        {
            // No duelo os dois jogam com as mesmas armas.
            if (player.PlayerState.CurrentState != PlayerState.EnteredWorld || !player.IsAlive || player.DuelRoom is not null
                || player.Attributes is not { } atributos || player.Inventory is not { } mochila)
            {
                return;
            }

            var limite = await LimiteAsync(player).ConfigureAwait(false);
            var pocoes = Abaixo(atributos, Stats.CurrentHealth, Stats.MaximumHealth, limite) ? DeVida
                : Abaixo(atributos, Stats.CurrentMana, Stats.MaximumMana, limite) ? DeMana : null;
            if (pocoes is null
                || mochila.Items.Where(i => i.Definition?.Group == 14 && pocoes.Contains(i.Definition.Number)).MinBy(i => Array.IndexOf(pocoes, i.Definition!.Number)) is not { } pocao
                || !Vezes.GetOrCreateValue(player).Pegar(Intervalo))
            {
                return;
            }

            ValueTask gole;
            lock (Organizacao.Trava(player))
            {
                // O /organizar pode ter mudado a poção de lugar: o lugar é lido e usado de uma vez.
                gole = Consumo.HandleConsumeRequestAsync(player, pocao.ItemSlot, pocao.ItemSlot, FruitUsage.Undefined);
            }

            await gole.ConfigureAwait(false);
        }
        catch (Exception e)
        {
            // Um jogador saindo no meio não pode parar os outros.
            player.Logger.LogWarning(e, "Poção automática: não deu para beber.");
        }
    }

    private static bool Abaixo(IAttributeSystem atributos, AttributeDefinition atual, AttributeDefinition maximo, int limite)
        => atributos[maximo] is > 0 and var total && atributos[atual] * 100 / total < limite;

    private sealed class Vez
    {
        private long _proxima;

        /// <summary>Só um consegue por intervalo, mesmo com vários golpes no mesmo instante.</summary>
        public bool Pegar(TimeSpan intervalo)
        {
            var (agora, proxima) = (Environment.TickCount64, Interlocked.Read(ref this._proxima));
            return agora >= proxima && Interlocked.CompareExchange(ref this._proxima, agora + (long)intervalo.TotalMilliseconds, proxima) == proxima;
        }
    }
}

public class PocaoArgs : ArgumentsBase
{
    [Argument("limite")]
    public int Limite { get; set; }
}

[PlugIn]
[Display(Name = "Comando /pocao", Description = "Só VIP: bebe poção sozinho quando a vida ou a mana cai abaixo desta porcentagem. Use 0 para desligar.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-564950000016")]
[ChatCommandHelp("/pocao", typeof(PocaoArgs), CharacterStatus.Normal)]
public class ComandoPocao : IChatCommandPlugIn
{
    public string Key => "/pocao";

    public CharacterStatus MinCharacterStatusRequirement => CharacterStatus.Normal;

    public async ValueTask HandleCommandAsync(Player player, string command)
    {
        if (!Vip.Ativo(player))
        {
            await player.ShowBlueMessageAsync($"A poção automática é só para VIP. {Vip.Convite}").ConfigureAwait(false);
            return;
        }

        var pedido = command.Split(' ', StringSplitOptions.RemoveEmptyEntries).ElementAtOrDefault(1)?.Replace("limite=", string.Empty).TrimEnd('%');
        if (int.TryParse(pedido, out var limite) && limite is >= 0 and <= 90)
        {
            await PocaoAutomatica.MudarAsync(player, limite).ConfigureAwait(false);
            await NaTela.MandarAsync(player).ConfigureAwait(false);
        }
        else
        {
            limite = await PocaoAutomatica.LimiteAsync(player).ConfigureAwait(false);
            await player.ShowBlueMessageAsync("Use /pocao e um número de 0 a 90, por exemplo /pocao 50.").ConfigureAwait(false);
        }

        await player.ShowBlueMessageAsync(limite == 0 ? "Poção automática desligada." : $"Poção automática: bebe com menos de {limite}% de vida ou de mana.").ConfigureAwait(false);
    }
}
