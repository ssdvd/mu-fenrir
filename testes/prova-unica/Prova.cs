// Só para a prova no jogo: dá vários efeitos ao personagem Efeito. Compilado junto da trava por prova-unica.sh, nunca vai na imagem.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Runtime.InteropServices;
using MUnique.OpenMU.DataModel.Attributes;
using MUnique.OpenMU.DataModel.Configuration;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.PlugIns;

[PlugIn]
[Display(Name = "Prova do contador", Description = "Dá efeitos de várias durações a quem entra.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D55524150F1")]
public class Prova : IPlayerStateChangedPlugIn
{
    // Número do efeito e segundos: três de mais de 1 hora, um de dias, as viradas de hora e de minuto, os curtos e um sem tempo.
    private static readonly (short Efeito, double Segundos)[] Efeitos =
        [(29, 3930), (30, 86399), (40, 7859), (4, 2_000_000), (9, 3605), (2, 760), (1, 187), (8, 64), (18, 25 * 86400 - 20000), (55, 20)];

    public async ValueTask PlayerStateChangedAsync(Player player, State previousState, State currentState)
    {
        if (currentState != PlayerState.EnteredWorld || previousState == PlayerState.TradeOpened || player.SelectedCharacter?.Name != "Efeito")
        {
            return;
        }

        await Task.Yield();
        _ = Task.Run(async () =>
        {
            await Task.Delay(3000).ConfigureAwait(false);
            foreach (var (efeito, segundos) in Efeitos)
            {
                await DarAsync(player, efeito, segundos).ConfigureAwait(false);
            }

            // O gelo vai e volta, para ver o ícone sumir e reaparecer, e o veneno é renovado antes de acabar.
            for (var i = 0; i < 60 && player.PlayerState.CurrentState == PlayerState.EnteredWorld; i++)
            {
                await DarAsync(player, 56, 10).ConfigureAwait(false);
                await DarAsync(player, 55, 20).ConfigureAwait(false);
                await Task.Delay(15000).ConfigureAwait(false);
            }
        });
    }

    private static ValueTask DarAsync(Player player, short efeito, double segundos)
        => player.MagicEffectList.AddEffectAsync(new MagicEffect(TimeSpan.FromSeconds(segundos), new Definicao(efeito)));

    private sealed class Definicao : MagicEffectDefinition
    {
        public Definicao(short numero)
        {
            this.Number = numero;
            this.Name = "prova";
            this.PowerUpDefinitions = new List<PowerUpDefinition>(); // o servidor percorre a lista ao avisar o cliente
        }
    }
}
