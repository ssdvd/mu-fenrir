// Põe as Fenrir Coins e o VIP na tela "Moedas" do painel do OpenMU (Contas, botão Moedas). O painel não tem como receber um campo de fora, então
// a tela inteira é trocada pela MoedasDaConta.razor na hora em que ele vai criá-la.
namespace Fenrir.Mercado;

using Microsoft.AspNetCore.Components;
using Microsoft.AspNetCore.Components.Routing;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.Interfaces;
using MUnique.OpenMU.Web.AdminPanel.Pages;
using Npgsql;

/// <summary>Uma linha da lista de concessões, de qualquer moeda.</summary>
public record Concessao(DateTime Quando, string Moeda, int Valor, string? Motivo, string? Autor, DateTime? Aplicada);

/// <summary>Cria os componentes do painel como o ASP.NET faria, menos a tela de moedas e os links do menu.</summary>
public class TrocaDeTelas(IServiceProvider servicos) : IComponentActivator
{
    public IComponent CreateInstance(Type componentType)
        => (IComponent)ActivatorUtilities.CreateInstance(servicos, componentType == typeof(CashShopCoins) ? typeof(MoedasDaConta)
            : componentType == typeof(NavLink) ? typeof(LinkDoMenu) : componentType);
}

internal static class MoedasNoPainel
{
    public static async Task<(int Coins, string Vip, List<Concessao> Entregas)> LerAsync(string conta)
    {
        var coins = int.Parse(await Banco.PedirAsync(
            """select coalesce((select m.coins from mercado.contas m join data."Account" a on a."Id" = m.conta where a."LoginName" = $1), 0)::text""",
            new NpgsqlParameter { Value = conta }).ConfigureAwait(false));
        var vip = await Banco.PedirAsync(
            """
            select coalesce((select case when bool_or(g."ValidUntil" is null) then 'Sem prazo' else 'Até ' || to_char(max(g."ValidUntil") at time zone 'America/Sao_Paulo', 'DD/MM/YYYY HH24:MI') end
              from data."AccountAttributeGrant" g join data."Account" a on a."Id" = g."AccountId" where a."LoginName" = $1 and vip.ativo(a."Id")
              and g."AttributeId" = '195474d6-59a2-4033-9c30-8628ecc0097e' and g."Value" >= 1 having count(*) > 0), 'Não é VIP')
            """,
            new NpgsqlParameter { Value = conta }).ConfigureAwait(false);
        await using var comando = Banco.Comando(
            """
            select e.quando, 'Fenrir Coins', e.coins, e.detalhe, e.autor from mercado.extrato e join data."Account" a on a."Id" = e.conta
            where a."LoginName" = $1 and e.tipo = 'premio'
            union all
            select e.quando, 'VIP (dias)', e.dias, e.motivo, e.autor from vip.entregas e join data."Account" a on a."Id" = e.conta where a."LoginName" = $1
            order by 1 desc limit 50
            """,
            new NpgsqlParameter { Value = conta });
        await using var linhas = await comando.ExecuteReaderAsync().ConfigureAwait(false);
        var entregas = new List<Concessao>();
        while (await linhas.ReadAsync().ConfigureAwait(false))
        {
            var quando = linhas.GetDateTime(0);
            entregas.Add(new(quando, linhas.GetString(1), linhas.GetInt32(2), linhas.GetValue(3) as string, linhas.GetValue(4) as string, quando));
        }

        return (coins, vip, entregas);
    }

    public static Task<string> EntregarAsync(string autor, string conta, int quantidade, string? motivo)
        => Banco.PedirAsync(
            "select mercado.entregar_conta($1, $2, $3, $4)::text",
            new NpgsqlParameter { Value = autor },
            new NpgsqlParameter { Value = conta },
            new NpgsqlParameter { Value = quantidade },
            new NpgsqlParameter { Value = motivo ?? string.Empty });

    /// <summary>Quem está no jogo recebe o prazo e o aviso pelo VipDoSite (publico/jogo/trava/Vip.cs).</summary>
    public static Task<string> DarVipAsync(string autor, string conta, int dias, string? motivo)
        => Banco.PedirAsync(
            "select vip.dar_conta($1, $2, $3, $4)",
            new NpgsqlParameter { Value = autor },
            new NpgsqlParameter { Value = conta },
            new NpgsqlParameter { Value = dias },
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
