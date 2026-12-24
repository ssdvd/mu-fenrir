// O Odin é só para VIP. Quem recusa a entrada é o próprio OpenMU, depois da senha, pela exigência "Is VIP" do servidor; a equipe entra sempre.
// A exigência só pode existir na memória, posta aqui: gravada no banco (é o que o painel faz), o OpenMU 0.10.1 não sobe mais, porque a lê
// antes de ter a configuração do jogo ("There is no current configuration"). Ao atualizar o OpenMU, veja se já corrigiram. O aviso da tela de login são duas frases do cliente (launcher/textos/jogo.json): uma para quem nunca foi VIP e
// outra para quem deixou de ser. Aqui fica o que falta: tirar de lá quem perde o VIP jogando ou caçando no /offlevel.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.DataModel.Configuration.Items;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.Attributes;
using MUnique.OpenMU.GameLogic.Offline;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.PlugIns;

[PlugIn]
[Display(Name = "Servidor só para VIP", Description = "Tira do servidor VIP, com 5 minutos de aviso, quem deixou de ser VIP.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-564950000017")]
public class SoParaVip : IPeriodicTaskPlugIn
{
    private const byte Odin = 0;

    private static readonly TimeSpan Prazo = TimeSpan.FromMinutes(5);
    private static readonly Lock Vez = new();

    private readonly ConditionalWeakTable<Player, Saida> _saidas = new();

    public async ValueTask ExecuteTaskAsync(GameContext gameContext)
    {
        if (gameContext is not IGameServerContext { Id: Odin })
        {
            return;
        }

        Exigir(gameContext);

        foreach (var player in await gameContext.GetPlayersAsync().ConfigureAwait(false))
        {
            try
            {
                await this.ConferirAsync(player).ConfigureAwait(false);
            }
            catch (Exception e)
            {
                player.Logger.LogWarning(e, "Servidor só para VIP: falha ao conferir um jogador.");
            }
        }
    }

    public void ForceStart()
    {
        // Roda sozinho.
    }

    /// <summary>
    /// Põe a exigência no Odin, se ainda não está. Chamada também antes de cada login (TravaDeVersao.cs), para valer desde o primeiro. Se não
    /// der, lança exceção e o login não segue: ninguém entra no Odin, em vez de entrar qualquer um.
    /// </summary>
    internal static void Exigir(IGameContext jogo)
    {
        if (jogo is not IGameServerContext { Id: Odin } servidor || servidor.JoinRequirements.Any())
        {
            return;
        }

        lock (Vez)
        {
            if (servidor.JoinRequirements.Any())
            {
                return;
            }

            // A lista só aceita a classe do banco, que é interna.
            var tipo = Type.GetType("MUnique.OpenMU.Persistence.EntityFramework.Model.AttributeRequirement, MUnique.OpenMU.Persistence.EntityFramework", true)!;
            var exigencia = (AttributeRequirement)Activator.CreateInstance(tipo, true)!;
            exigencia.Attribute = jogo.Configuration.Attributes.First(a => a == Stats.IsVip);
            exigencia.MinimumValue = 1;
            ((ICollection<AttributeRequirement>)servidor.JoinRequirements).Add(exigencia);
        }
    }

    private async ValueTask ConferirAsync(Player player)
    {
        if (player.Account is not { State: AccountState.Normal } conta || Vip.Ativo(player))
        {
            this._saidas.Remove(player);
            return;
        }

        if (player.GetType() == typeof(OfflinePlayer))
        {
            player.Logger.LogInformation("Servidor só para VIP: o VIP de {Conta} venceu, e o offlevel dela acabou.", conta.LoginName);
            await player.GameContext.OfflinePlayerManager.StopAsync(conta.LoginName).ConfigureAwait(false);
            return;
        }

        var agora = DateTime.UtcNow;
        if (!this._saidas.TryGetValue(player, out var saida))
        {
            this._saidas.Add(player, new Saida { Quando = agora + Prazo });
            await player.ShowBlueMessageAsync("Seu VIP venceu, e este servidor é só para VIP. Você sai em 5 minutos. No Thor, o personagem é o mesmo.").ConfigureAwait(false);
            await player.ShowBlueMessageAsync(Vip.Convite).ConfigureAwait(false);
        }
        else if (agora >= saida.Quando && player.CurrentMiniGame is null)
        {
            // Quem está em um evento termina antes.
            player.Logger.LogInformation("Servidor só para VIP: {Conta} saiu porque o VIP venceu.", conta.LoginName);
            await player.DisconnectAsync().ConfigureAwait(false);
        }
        else if (!saida.Avisou && saida.Quando - agora <= TimeSpan.FromMinutes(1))
        {
            saida.Avisou = true;
            await player.ShowBlueMessageAsync("Você sai deste servidor em 1 minuto. Entre de novo pelo Thor.").ConfigureAwait(false);
        }
    }

    private sealed class Saida
    {
        public DateTime Quando { get; init; }

        public bool Avisou { get; set; }
    }
}
