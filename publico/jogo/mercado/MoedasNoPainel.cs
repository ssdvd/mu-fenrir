// Põe as Fenrir Coins na tela "Moedas" do painel do OpenMU (Contas, botão Moedas). O painel não tem como receber um campo de fora, então
// a tela inteira é trocada pela MoedasDaConta.razor na hora em que ele vai criá-la.
namespace Fenrir.Mercado;

using Microsoft.AspNetCore.Components;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.Interfaces;
using MUnique.OpenMU.Web.AdminPanel.Pages;
using Npgsql;

/// <summary>Uma linha da lista de concessões, de qualquer moeda.</summary>
public record Concessao(DateTime Quando, string Moeda, int Valor, string? Motivo, string? Autor, DateTime? Aplicada);

/// <summary>Cria os componentes do painel como o ASP.NET faria, menos a tela de moedas.</summary>
public class TrocaDeTelas(IServiceProvider servicos) : IComponentActivator
{
    public IComponent CreateInstance(Type componentType)
        => (IComponent)ActivatorUtilities.CreateInstance(servicos, componentType == typeof(CashShopCoins) ? typeof(MoedasDaConta) : componentType);
}

internal static class MoedasNoPainel
{
    public static async Task<(int Coins, List<Concessao> Entregas)> LerAsync(string conta)
    {
        var coins = int.Parse(await Banco.PedirAsync(
            """select coalesce((select m.coins from mercado.contas m join data."Account" a on a."Id" = m.conta where a."LoginName" = $1), 0)::text""",
            new NpgsqlParameter { Value = conta }).ConfigureAwait(false));
        await using var comando = Banco.Comando(
            """
            select e.quando, e.coins, e.detalhe, e.autor from mercado.extrato e join data."Account" a on a."Id" = e.conta
            where a."LoginName" = $1 and e.tipo = 'premio' order by e.id desc limit 50
            """,
            new NpgsqlParameter { Value = conta });
        await using var linhas = await comando.ExecuteReaderAsync().ConfigureAwait(false);
        var entregas = new List<Concessao>();
        while (await linhas.ReadAsync().ConfigureAwait(false))
        {
            var quando = linhas.GetDateTime(0);
            entregas.Add(new(quando, "Fenrir Coins", linhas.GetInt32(1), linhas.GetValue(2) as string, linhas.GetValue(3) as string, quando));
        }

        return (coins, entregas);
    }

    public static Task<string> EntregarAsync(string autor, string conta, int quantidade, string? motivo)
        => Banco.PedirAsync(
            "select mercado.entregar_conta($1, $2, $3, $4)::text",
            new NpgsqlParameter { Value = autor },
            new NpgsqlParameter { Value = conta },
            new NpgsqlParameter { Value = quantidade },
            new NpgsqlParameter { Value = motivo ?? string.Empty });

    /// <summary>Avisa quem está no jogo, como o /coins. As moedas já entraram: se o aviso falhar, só ele se perde.</summary>
    public static async Task AvisarAsync(IServerProvider servidores, string conta, int quantidade, ILogger logger)
    {
        try
        {
            foreach (var contexto in servidores.Servers.OfType<IGameServerContextProvider>().Select(s => s.Context))
            {
                foreach (var jogador in (await contexto.GetPlayersAsync().ConfigureAwait(false)).Where(j => j.Account?.LoginName == conta))
                {
                    await ComandoDeCoins.AvisarAsync(jogador, quantidade).ConfigureAwait(false);
                }
            }
        }
        catch (Exception e)
        {
            logger.LogWarning(e, "Painel: as moedas entraram, mas o aviso à conta {Conta} falhou.", conta);
        }
    }
}
