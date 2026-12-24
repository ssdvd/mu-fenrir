// O Mestre das Arenas fica na ponte sul de Lorencia, entre as duas arenas. O primeiro clique explica as duas; o segundo, em até um
// minuto, põe o jogador na fila ou, se já houver alguém nela, começa o duelo dos dois. Sem janela: o cliente só mostra a fala em cima dele.
// O NPC entra pelo arenas.sql, e a aparência vem do NPCS_NOVOS, no launcher/gerar-pacote.py.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.NPC;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.PlugIns;

[PlugIn]
[Display(Name = "Mestre das Arenas", Description = "NPC da ponte sul de Lorencia: explica as arenas e junta quem quer um x1.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-583141524538")]
public class MestreDasArenas : IPlayerTalkToNpcPlugIn
{
    private const short Numero = 378;
    private static readonly TimeSpan Validade = TimeSpan.FromMinutes(1);
    private static readonly TimeSpan Espera = TimeSpan.FromMinutes(10);
    private static readonly TimeSpan EntreAvisos = TimeSpan.FromMinutes(2);

    private static readonly ConditionalWeakTable<Player, Marca> Explicados = new();
    private static readonly ConditionalWeakTable<Player, Marca> Anunciados = new();

    // Uma fila por servidor (Odin e Thor), porque as arenas também são uma de cada.
    private static readonly ConditionalWeakTable<IGameContext, Fila> Filas = new();

    public async ValueTask PlayerTalksToNpcAsync(Player player, NonPlayerCharacter npc, NpcTalkEventArgs eventArgs)
    {
        if (npc.Definition.Number != Numero)
        {
            return;
        }

        eventArgs.HasBeenHandled = true;
        var fila = Filas.GetOrCreateValue(player.GameContext);
        if (fila.Tirar(player))
        {
            await PerguntasDeReset.FalarAsync(player, npc, "Tirei você da fila do x1.").ConfigureAwait(false);
            return;
        }

        var regras = player.GameContext.Configuration.DuelConfiguration;
        var zen = (regras?.EntranceFee ?? 0).ToString("N0", Reset.Brasil);
        Explicados.TryGetValue(player, out var explicado);
        Explicados.Remove(player);
        if (explicado is null || DateTime.UtcNow - explicado.Quando > Validade)
        {
            Explicados.Add(player, new(DateTime.UtcNow));
            await player.ShowBlueMessageAsync($"Arena Azul: x1. Vence quem fizer {regras?.MaximumScore} mortes. Nível {regras?.MinimumCharacterLevel} e {zen} de Zen de cada um.").ConfigureAwait(false);
            await player.ShowBlueMessageAsync("Para chamar alguém: tecla D, Duelo e botão direito na pessoa.").ConfigureAwait(false);
            await player.ShowBlueMessageAsync("Arena Dourada: livre para entrar. O portão fica na muralha, dentro da cidade, em 153, 134. PvP sem PK.").ConfigureAwait(false);
            await PerguntasDeReset.FalarAsync(player, npc, fila.Quantos(this.Vale) > 0
                ? "Tem gente esperando um x1. Clique de novo para lutar."
                : "Quer um x1? Clique de novo para entrar na fila.").ConfigureAwait(false);
            return;
        }

        if (player.Level < regras?.MinimumCharacterLevel || player.Money < regras?.EntranceFee)
        {
            await PerguntasDeReset.FalarAsync(player, npc, $"O x1 pede nível {regras.MinimumCharacterLevel} e {zen} de Zen.").ConfigureAwait(false);
            return;
        }

        // A conversa com o NPC só termina depois desta chamada, e ninguém duela com conversa aberta.
        _ = Task.Run(async () =>
        {
            try
            {
                await Task.Delay(300).ConfigureAwait(false);
                await this.EntrarAsync(player, npc, fila).ConfigureAwait(false);
            }
            catch (Exception ex)
            {
                player.Logger.LogError(ex, "Mestre das Arenas: a fila do x1 falhou para {player}.", player);
            }
        });
    }

    private async ValueTask EntrarAsync(Player player, NonPlayerCharacter npc, Fila fila)
    {
        await fila.Vez.WaitAsync().ConfigureAwait(false);
        try
        {
            if (!this.Vale(new(player, DateTime.UtcNow)) || fila.Tem(player))
            {
                return;
            }

            foreach (var outro in fila.Esperando(this.Vale).Where(o => o != player))
            {
                // Quem está com uma janela aberta, em outro mapa ou sem Zen fica para o próximo.
                if (outro.CurrentMap != player.CurrentMap || outro.OpenedNpc is not null || outro.PlayerState.CurrentState != PlayerState.EnteredWorld
                    || !await Duelos.PodemAsync(player, outro).ConfigureAwait(false))
                {
                    continue;
                }

                if (await player.GameContext.DuelRoomManager.GetFreeDuelRoomAsync(outro, player).ConfigureAwait(false) is not { } sala)
                {
                    await PerguntasDeReset.FalarAsync(player, npc, "Todas as arenas estão ocupadas. Tente daqui a pouco.").ConfigureAwait(false);
                    return;
                }

                sala.State = DuelState.DuelRequested;
                outro.DuelRoom = sala;
                player.DuelRoom = sala;
                fila.Tirar(outro);
                if (sala.Area is not { FirstPlayerGate: { } primeira, SecondPlayerGate: { } segunda })
                {
                    await sala.ResetAndDisposeAsync(MUnique.OpenMU.GameLogic.Views.Duel.DuelStartResult.FailedByError).ConfigureAwait(false);
                    return;
                }

                await outro.ShowBlueMessageAsync($"Seu x1 vai começar, contra {player.Name}.").ConfigureAwait(false);
                await player.ShowBlueMessageAsync($"Seu x1 vai começar, contra {outro.Name}.").ConfigureAwait(false);
                await Duelos.ComecarAsync(sala, outro, player, primeira, segunda).ConfigureAwait(false);
                return;
            }

            fila.Por(new(player, DateTime.UtcNow));
            await PerguntasDeReset.FalarAsync(player, npc, "Você está na fila. Fique em Lorencia. Clique de novo para sair.").ConfigureAwait(false);
        }
        finally
        {
            fila.Vez.Release();
        }

        if (Anunciados.TryGetValue(player, out var ultimo) && DateTime.UtcNow - ultimo.Quando < EntreAvisos)
        {
            return;
        }

        Anunciados.AddOrUpdate(player, new(DateTime.UtcNow));
        await player.GameContext.ForEachPlayerAsync(async p =>
        {
            if (p != player && p.CurrentMap == player.CurrentMap)
            {
                await p.ShowBlueMessageAsync($"{player.Name} procura um x1. Fale com o Mestre das Arenas, na ponte sul.").ConfigureAwait(false);
            }
        }).ConfigureAwait(false);
    }

    private bool Vale(Lugar l) => DateTime.UtcNow - l.Desde < Espera && l.Player.DuelRoom is null && l.Player.IsAlive
        && l.Player.CurrentMap?.Definition.Number == ArenasDeX1.Mapa && !l.Player.PlayerState.CurrentState.IsDisconnectedOrFinished();

    private sealed record Marca(DateTime Quando);

    private sealed record Lugar(Player Player, DateTime Desde);

    private sealed class Fila
    {
        private readonly List<Lugar> _lugares = [];

        public SemaphoreSlim Vez { get; } = new(1, 1);

        public bool Tirar(Player player)
        {
            lock (this._lugares)
            {
                return this._lugares.RemoveAll(l => l.Player == player) > 0;
            }
        }

        public bool Tem(Player player)
        {
            lock (this._lugares)
            {
                return this._lugares.Any(l => l.Player == player);
            }
        }

        public void Por(Lugar lugar)
        {
            lock (this._lugares)
            {
                this._lugares.Add(lugar);
            }
        }

        public int Quantos(Func<Lugar, bool> vale) => this.Esperando(vale).Count;

        /// <summary>Quem ainda espera, por ordem de chegada. Quem saiu do jogo, do mapa ou esperou demais sai da fila aqui.</summary>
        public List<Player> Esperando(Func<Lugar, bool> vale)
        {
            lock (this._lugares)
            {
                this._lugares.RemoveAll(l => !vale(l));
                return this._lugares.Select(l => l.Player).ToList();
            }
        }
    }
}
