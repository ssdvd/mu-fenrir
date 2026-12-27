// Tira do jogo quem ficou parado, pedido do David em 2026-12-26. Parado é não mandar nada ao servidor: andar, bater, falar, mexer em item ou janela, tudo
// conta como jogar. Fica de fora quem está no MU Helper, no /offlevel, com a loja pessoal aberta, em evento ou em duelo, e a equipe.
// O jogador volta para a tela de login. Derrubar a conexão não serve: o cliente (MuMain) reconecta sozinho e ele voltaria ao mesmo lugar.
namespace Fenrir.Trava;

using System.Buffers;
using System.ComponentModel.DataAnnotations;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.Attributes;
using MUnique.OpenMU.GameLogic.PlayerActions;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.GameLogic.Views.Login;
using MUnique.OpenMU.GameServer.RemoteView;
using MUnique.OpenMU.Network;
using MUnique.OpenMU.PlugIns;

public class ConfiguracaoDaInatividade
{
    [Display(Name = "Minutos parado", Description = "Depois deste tempo sem fazer nada, o jogador volta para a tela de login. Zero desliga.")]
    public double Minutos { get; set; } = 15;

    [Display(Name = "Minutos de aviso", Description = "Quanto tempo antes de sair aparece o aviso.")]
    public double Aviso { get; set; } = 2;
}

[PlugIn]
[Display(Name = "Inatividade", Description = "Tira do jogo quem fica parado, com aviso. MU Helper, offlevel, loja pessoal, eventos, duelos e a equipe ficam de fora.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-494E41544956")]
public class Inatividade : IPeriodicTaskPlugIn, ISupportCustomConfiguration<ConfiguracaoDaInatividade>, ISupportDefaultCustomConfiguration
{
    private static readonly HashSet<byte> Sozinhos = [0x03, 0x0E, 0x71]; // o cliente manda sem ninguém tocar em nada: conferência, relógio e resposta ao ping
    private static readonly ConditionalWeakTable<Player, Sinal> Sinais = new();

    public ConfiguracaoDaInatividade? Configuration { get; set; } = new();

    public object CreateDefaultConfig() => new ConfiguracaoDaInatividade();

    public void ForceStart()
    {
        // Roda sozinho.
    }

    public async ValueTask ExecuteTaskAsync(GameContext gameContext)
    {
        var regras = this.Configuration ?? new();
        foreach (var player in regras.Minutos > 0 ? await gameContext.GetPlayersAsync().ConfigureAwait(false) : [])
        {
            try
            {
                await ConferirAsync(player, regras).ConfigureAwait(false);
            }
            catch (Exception e)
            {
                player.Logger.LogWarning(e, "Inatividade: falha ao conferir um jogador.");
            }
        }
    }

    private static async ValueTask ConferirAsync(Player player, ConfiguracaoDaInatividade regras)
    {
        // O /offlevel não tem conexão: não é RemotePlayer.
        if (player is not RemotePlayer remoto || Pontos.Conexao(remoto) is not { } conexao || player.SelectedCharacter is null)
        {
            return;
        }

        var agora = DateTime.UtcNow;
        if (!Sinais.TryGetValue(player, out var sinal))
        {
            sinal = new Sinal { Ultimo = agora };
            OuvirAntesDoJogo((Connection)conexao, sinal.OuvirAsync);
            Sinais.Add(player, sinal);
        }

        if (Dispensado(player))
        {
            sinal.Ultimo = agora;
        }

        var parado = agora - sinal.Ultimo;
        if (parado >= TimeSpan.FromMinutes(regras.Minutos))
        {
            player.Logger.LogInformation("Inatividade: {Personagem} saiu depois de {Minutos:0} minutos parado.", player.Name, parado.TotalMinutes);
            sinal.Ultimo = agora;
            await new LogoutAction().LogoutAsync(player, LogoutType.BackToServerSelection).ConfigureAwait(false);
            _ = FecharAsync(player);
        }
        else if (parado < TimeSpan.FromMinutes(regras.Minutos - regras.Aviso))
        {
            sinal.Avisado = false;
        }
        else if (!sinal.Avisado)
        {
            sinal.Avisado = true;
            await player.ShowBlueMessageAsync("Você está parado há um tempo e vai sair do jogo em instantes. Ande ou ligue o MU Helper para continuar.").ConfigureAwait(false);
        }
    }

    // O OpenMU só espera o último inscrito do evento. Com "+=", o último seria esta escuta, e o servidor começaria um pedido do jogador antes de acabar o
    // anterior, com os dois lendo a mesma memória. O jogo tem de continuar por último.
    private static void OuvirAntesDoJogo(Connection conexao, AsyncEventHandler<ReadOnlySequence<byte>> escuta)
    {
        ref var inscritos = ref Inscritos(conexao);
        AsyncEventHandler<ReadOnlySequence<byte>>? antes;
        do
        {
            antes = inscritos;
        }
        while (antes is not null && Interlocked.CompareExchange(ref inscritos, (AsyncEventHandler<ReadOnlySequence<byte>>)Delegate.Combine(escuta, antes), antes) != antes);
    }

    [UnsafeAccessor(UnsafeAccessorKind.Field, Name = "PacketReceived")]
    private static extern ref AsyncEventHandler<ReadOnlySequence<byte>>? Inscritos(Connection conexao);

    private static bool Dispensado(Player player)
        => player.Attributes?[Stats.IsMuHelperActive] > 0 || player.ShopStorage?.StoreOpen is true || player.CurrentMiniGame is not null || player.DuelRoom is not null
            || player.SelectedCharacter?.CharacterStatus >= CharacterStatus.GameMaster;

    // O cliente fecha a conexão ao voltar para o login. Se não fechar, fecha o servidor.
    private static async Task FecharAsync(Player player)
    {
        await Task.Delay(TimeSpan.FromSeconds(5)).ConfigureAwait(false);
        await player.DisconnectAsync().ConfigureAwait(false);
    }

    private sealed class Sinal
    {
        public DateTime Ultimo { get; set; }

        public bool Avisado { get; set; }

        public ValueTask OuvirAsync(ReadOnlySequence<byte> pacote)
        {
            // C1 e C3 têm um byte de tamanho; C2 e C4, dois. O código vem depois.
            var casa = pacote.FirstSpan[0] % 2 == 1 ? 2 : 3;
            if (pacote.Length > casa && !Sozinhos.Contains(pacote.Slice(casa, 1).FirstSpan[0]))
            {
                this.Ultimo = DateTime.UtcNow;
            }

            return ValueTask.CompletedTask;
        }
    }
}
