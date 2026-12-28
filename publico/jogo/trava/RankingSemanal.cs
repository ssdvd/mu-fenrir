// Rankings da semana: resets, PK, Herói e monstros de evento, com prêmio para os 3 primeiros de cada um. Pedido do David em 2026-12-28.
// Aqui fica o que conta ponto, a entrega e a janela /ranking. A ordem, o fechamento da semana e os valores que o site mostra estão em
// publico/backup/ranking.sql. O que vale:
//   - reset: cada um feito com o Leo ou com /reset (Reset.cs). Os do bônus inicial e os dados pela equipe não contam;
//   - PK: a morte que dá PK pelas regras do OpenMU. Duelo, arena, evento, guerra de guildas e legítima defesa ficam de fora;
//   - Herói: matar quem está PK (o OpenMU não dá o título de Herói por isso; aqui é só o ranking);
//   - evento: monstro morto dentro de uma arena de evento, de uma invasão ou da batalha de Crywolf. Conta para quem deu o último golpe.
namespace Fenrir.Trava;

using System.Collections.Concurrent;
using System.ComponentModel.DataAnnotations;
using System.Net;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Text;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.DataModel.Configuration;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.Attributes;
using MUnique.OpenMU.GameLogic.NPC;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands.Arguments;
using MUnique.OpenMU.GameServer.RemoteView;
using MUnique.OpenMU.Persistence;
using MUnique.OpenMU.PlugIns;
using Npgsql;

/// <summary>Os prêmios. O site e o fechamento da semana leem estes mesmos campos direto do banco (ranking.tabela_de_premios).</summary>
public class ConfiguracaoDoRanking
{
    [Display(Name = "1º lugar: Pontos Goblin", Description = "Vale para cada um dos quatro rankings.")]
    [Range(0, 1000000)]
    public int Goblin1 { get; set; } = 5000;

    [Display(Name = "2º lugar: Pontos Goblin")]
    [Range(0, 1000000)]
    public int Goblin2 { get; set; } = 3000;

    [Display(Name = "3º lugar: Pontos Goblin")]
    [Range(0, 1000000)]
    public int Goblin3 { get; set; } = 1500;

    [Display(Name = "1º lugar: Fenrir Coins")]
    [Range(0, 10000)]
    public int Coins1 { get; set; }

    [Display(Name = "2º lugar: Fenrir Coins")]
    [Range(0, 10000)]
    public int Coins2 { get; set; }

    [Display(Name = "3º lugar: Fenrir Coins")]
    [Range(0, 10000)]
    public int Coins3 { get; set; }
}

[PlugIn]
[Display(Name = "Rankings da semana", Description = "Conta resets, PK, Herói e monstros de evento da semana e entrega os prêmios. Os valores valem para a semana que está correndo.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-52414E4B0001")]
public class RankingSemanal : IAttackableGotKilledPlugIn, IPeriodicTaskPlugIn, ISupportCustomConfiguration<ConfiguracaoDoRanking>, ISupportDefaultCustomConfiguration
{
    public const string DeReset = "reset", DePk = "pk", DeHeroi = "heroi", DeEvento = "evento";

    private static readonly TimeSpan Intervalo = TimeSpan.FromSeconds(10);

    // O que ainda não foi para o banco. Vale para os dois servidores: quem passar primeiro grava.
    private static readonly ConcurrentDictionary<(string Tipo, Guid Personagem), int> Juntados = new();

    // Uma semana fechada é anunciada no Odin e no Thor, mas só um deles recebe a lista do banco.
    private static readonly ConcurrentQueue<(DateTime Quando, string Texto)> Anuncios = new();

    private readonly ConditionalWeakTable<GameContext, Volta> _voltas = new();

    public ConfiguracaoDoRanking? Configuration { get; set; } = new();

    public object CreateDefaultConfig() => new ConfiguracaoDoRanking();

    public static void Somar(string tipo, Character personagem) => Juntados.AddOrUpdate((tipo, personagem.GetId()), 1, (_, n) => n + 1);

    public static string Titulo(string tipo) => tipo switch { DeReset => "Resets", DePk => "PK", DeHeroi => "Herói", _ => "Monstros de eventos" };

    public void ForceStart()
    {
        // Não há o que adiantar.
    }

    public async ValueTask AttackableGotKilledAsync(IAttackable killed, IAttacker? killer)
    {
        if (killed is Monster { SummonedBy: null } monstro)
        {
            // Invasão e Crywolf nascem por gatilho; os monstros de todo dia, sozinhos.
            if ((killer as Player ?? (killer as IPlayerSurrogate)?.Owner) is RemotePlayer { SelectedCharacter: { } dele } quem
                && (quem.CurrentMiniGame is not null || monstro.SpawnArea.SpawnTrigger != SpawnTrigger.Automatic))
            {
                Somar(DeEvento, dele);
            }

            return;
        }

        if (killed is RemotePlayer { SelectedCharacter: { } caido, Account: { } contaDele } vitima
            && killer is RemotePlayer { SelectedCharacter: { } personagem, Account: { } conta } matador
            && TipoDaMorte(matador, vitima, caido) is { } tipo && Vale(matador, vitima))
        {
            try
            {
                await BancoDaLoja.LerAsync("select ranking.abate($1, $2, $3, $4)", tipo, personagem.GetId(), conta.GetId(), contaDele.GetId()).ConfigureAwait(false);
            }
            catch (Exception e)
            {
                matador.Logger.LogError(e, "Ranking: a morte de {Vitima} por {Matador} não foi contada.", vitima.Name, matador.Name);
            }
        }
    }

    public async ValueTask ExecuteTaskAsync(GameContext gameContext)
    {
        // O OpenMU chama a cada segundo, uma vez por servidor.
        var volta = this._voltas.GetValue(gameContext, _ => new());
        var agora = DateTime.UtcNow;
        if (agora < volta.Proxima)
        {
            return;
        }

        volta.Proxima = agora + Intervalo;
        try
        {
            await GravarAsync().ConfigureAwait(false);
            await FecharAsync(gameContext).ConfigureAwait(false);
            await EntregarAsync(gameContext).ConfigureAwait(false);
        }
        catch (NpgsqlException e)
        {
            // O banco voltando de um reinício: o que não foi gravado continua guardado, e a próxima volta tenta de novo.
            gameContext.LoggerFactory.CreateLogger<RankingSemanal>().LogWarning(e, "Ranking: o banco não respondeu.");
        }

        foreach (var (quando, texto) in Anuncios.Where(a => a.Quando > volta.Anunciado).ToList())
        {
            volta.Anunciado = quando;
            await gameContext.SendGlobalMessageAsync(texto, MUnique.OpenMU.Interfaces.MessageType.BlueNormal).ConfigureAwait(false);
        }
    }

    /// <summary>Em qual ranking esta morte entra, ou nulo. São as contas do AfterKilledPlayerAsync do OpenMU 0.10.1, que não avisa o resultado.</summary>
    private static string? TipoDaMorte(Player matador, Player vitima, Character caido)
    {
        // Pela sala, e não pelo estado dela: o ponto que acaba o duelo é contado neste mesmo aviso, e a ordem não é garantida.
        if (matador.DuelRoom?.IsDuelist(matador) is true || vitima.CurrentMiniGame?.AllowPlayerKilling is true
            || (matador.GuildWarContext is { } guerra && guerra.Score == vitima.GuildWarContext?.Score) || matador.IsExemptedFromPlayerKillPenalty(vitima))
        {
            return null;
        }

        if (caido.State >= HeroState.PlayerKiller1stStage)
        {
            return DeHeroi;
        }

        var rivais = matador.GuildStatus is { } dele && vitima.GuildStatus is { } dela && matador.GameContext is IGameServerContext servidor && servidor.AreGuildsRival(dele.GuildId, dela.GuildId);
        return rivais || matador.IsSelfDefenseActive(vitima) ? null : DePk;
    }

    /// <summary>Contra combinar morte com amigo, com a segunda conta ou caçar novato. A outra trava, uma vítima por dia, está no banco.</summary>
    private static bool Vale(RemotePlayer matador, RemotePlayer vitima)
        => matador.IpAddress != vitima.IpAddress
            && (matador.Party is null || matador.Party != vitima.Party)
            && (matador.GuildStatus is not { } guilda || guilda.GuildId != vitima.GuildStatus?.GuildId)
            && vitima.Attributes?[Stats.Resets] * 2 >= matador.Attributes?[Stats.Resets];

    private static async Task GravarAsync()
    {
        var lote = new List<((string Tipo, Guid Personagem) Quem, int Quantos)>();
        foreach (var quem in Juntados.Keys)
        {
            if (Juntados.TryRemove(quem, out var quantos))
            {
                lote.Add((quem, quantos));
            }
        }

        if (lote.Count == 0)
        {
            return;
        }

        try
        {
            await BancoDaLoja.LerAsync("select ranking.somar($1, $2, $3)",
                lote.Select(l => l.Quem.Tipo).ToArray(), lote.Select(l => l.Quem.Personagem).ToArray(), lote.Select(l => l.Quantos).ToArray()).ConfigureAwait(false);
        }
        catch
        {
            lote.ForEach(l => Juntados.AddOrUpdate(l.Quem, l.Quantos, (_, n) => n + l.Quantos));
            throw;
        }
    }

    private static async Task FecharAsync(GameContext jogo)
    {
        var premios = await LerPremiosAsync("ranking.fechar()").ConfigureAwait(false);
        foreach (var grupo in premios.GroupBy(p => p.Tipo))
        {
            var texto = $"Ranking da semana, {Titulo(grupo.Key)}: " + string.Join(", ", grupo.OrderBy(p => p.Lugar).Select(p => $"{p.Lugar}º {p.Nome}"));
            Anuncios.Enqueue((DateTime.UtcNow, texto));
            jogo.LoggerFactory.CreateLogger<RankingSemanal>().LogInformation("{Texto}", texto);
        }
    }

    private static async Task EntregarAsync(GameContext jogo)
    {
        var contas = await BancoDaLoja.LinhasAsync("select distinct conta from ranking.premios where recebido is null", l => l.GetGuid(0)).ConfigureAwait(false);
        if (contas.Count == 0)
        {
            return;
        }

        foreach (var player in await jogo.GetPlayersAsync().ConfigureAwait(false))
        {
            // No /offlevel ninguém está olhando: o prêmio espera o jogador entrar.
            if (player is not RemotePlayer || player.Account is not { } conta || player.PlayerState.CurrentState != PlayerState.EnteredWorld || !contas.Contains(conta.GetId()))
            {
                continue;
            }

            var premios = await LerPremiosAsync("ranking.receber($1)", conta.GetId()).ConfigureAwait(false);
            try
            {
                var pontos = premios.Sum(p => p.Goblin);
                await player.RunPersistenceExclusiveAsync(() =>
                {
                    conta.GoblinPoints = (int)Math.Min((long)conta.GoblinPoints + pontos, int.MaxValue);
                    return ValueTask.CompletedTask;
                }).ConfigureAwait(false);
                if (!await player.SaveProgressAsync().ConfigureAwait(false))
                {
                    player.Logger.LogWarning("Ranking: os {Pontos} Pontos Goblin de {Conta} ainda não foram gravados. O jogo grava de novo ao sair.", pontos, conta.LoginName);
                }

                foreach (var p in premios)
                {
                    player.Logger.LogInformation("Ranking: {Personagem} recebeu {Goblin} Pontos Goblin e {Coins} Fenrir Coins pelo {Lugar}º em {Tipo}.", p.Nome, p.Goblin, p.Coins, p.Lugar, p.Tipo);
                    await player.ShowBlueMessageAsync($"{p.Nome} ficou em {p.Lugar}º no ranking da semana ({Titulo(p.Tipo)}).{(Escrever(p.Goblin, p.Coins) is { } ganho ? $" Prêmio: {ganho}." : string.Empty)}").ConfigureAwait(false);
                }
            }
            catch (Exception e)
            {
                player.Logger.LogError(e, "Ranking: falha ao entregar o prêmio de {Conta}. Confira ranking.premios.", conta.LoginName);
            }
        }
    }

    private static Task<List<Premiado>> LerPremiosAsync(string funcao, params object[] valores)
        => BancoDaLoja.LinhasAsync($"select tipo, lugar, nome, goblin, coins from {funcao}", l => new Premiado(l.GetString(0), l.GetInt32(1), l.GetString(2), l.GetInt32(3), l.GetInt32(4)), valores);

    public static string? Escrever(int goblin, int coins)
    {
        var partes = new List<string>();
        if (goblin > 0)
        {
            partes.Add($"{goblin.ToString("N0", Reset.Brasil)} Pontos Goblin");
        }

        if (coins > 0)
        {
            partes.Add(coins == 1 ? "1 Fenrir Coin" : $"{coins.ToString("N0", Reset.Brasil)} Fenrir Coins");
        }

        return partes.Count > 0 ? string.Join(" e ", partes) : null;
    }

    private sealed class Volta
    {
        public DateTime Proxima { get; set; }

        public DateTime Anunciado { get; set; } = DateTime.UtcNow;
    }
}

public class RankingArgs : ArgumentsBase;

[PlugIn]
[Display(Name = "Janela dos rankings", Description = "Mostra os primeiros de cada ranking da semana, a sua posição e os prêmios.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-52414E4B0002")]
[ChatCommandHelp("/ranking", typeof(RankingArgs), CharacterStatus.Normal)]
public class ComandoRanking : IChatCommandPlugIn
{
    private const int Mostrados = 3;
    private static readonly TimeSpan Validade = TimeSpan.FromSeconds(10);
    private static readonly SemaphoreSlim Vez = new(1, 1);

    // Um placar só para todos: abrir a janela muitas vezes não vira uma consulta por clique.
    private static (DateTime Ate, List<Colocado> Lugares, List<Valor> Valores) placar = (DateTime.MinValue, [], []);

    private static readonly (string Tipo, string Como)[] Rankings =
    [
        (RankingSemanal.DeReset, "Cada reset feito na semana, com o Leo ou com /reset. Os do bônus inicial não contam."),
        (RankingSemanal.DePk, "Mortes que dão PK. A mesma vítima vale uma vez por dia, e ela precisa ter pelo menos metade dos seus resets."),
        (RankingSemanal.DeHeroi, "Matar quem está PK. A mesma vítima vale uma vez por dia, e ela precisa ter pelo menos metade dos seus resets."),
        (RankingSemanal.DeEvento, "Monstros mortos nas arenas de evento, nas invasões e em Crywolf. Vale para quem dá o último golpe."),
    ];

    public string Key => "/ranking";

    public CharacterStatus MinCharacterStatusRequirement => CharacterStatus.Normal;

    public async ValueTask HandleCommandAsync(Player player, string command)
    {
        if (player.Account is not { } conta)
        {
            return;
        }

        List<Colocado> lugares;
        List<Valor> valores;
        try
        {
            (lugares, valores) = await LerAsync().ConfigureAwait(false);
        }
        catch (Exception e)
        {
            player.Logger.LogError(e, "Ranking: a janela não abriu.");
            await player.ShowBlueMessageAsync("O ranking não respondeu agora. Tente de novo em instantes.").ConfigureAwait(false);
            return;
        }

        await JanelaPronta.MostrarAsync(player, "Rankings", ("Passe o mouse para ver as regras", "Os 50 primeiros estão no site"), () => Tela(lugares, valores, conta.GetId(), DateTime.UtcNow)).ConfigureAwait(false);
    }

    private static async Task<(List<Colocado> Lugares, List<Valor> Valores)> LerAsync()
    {
        await Vez.WaitAsync().ConfigureAwait(false);
        try
        {
            if (DateTime.UtcNow >= placar.Ate)
            {
                var lugares = await BancoDaLoja.LinhasAsync(
                    "select tipo, lugar, conta, nome, pontos from ranking.placar where semana = ranking.semana(now()) order by tipo, lugar",
                    l => new Colocado(l.GetString(0), l.GetInt32(1), l.GetGuid(2), l.GetString(3), l.GetInt32(4))).ConfigureAwait(false);
                var valores = await BancoDaLoja.LinhasAsync(
                    "select lugar, goblin, coins, fim from site.semana_premios order by lugar",
                    l => new Valor(l.GetInt32(0), l.GetInt32(1), l.GetInt32(2), l.GetDateTime(3).ToUniversalTime())).ConfigureAwait(false);
                placar = (DateTime.UtcNow + Validade, lugares, valores);
            }

            return (placar.Lugares, placar.Valores);
        }
        finally
        {
            Vez.Release();
        }
    }

    private static string Tela(List<Colocado> lugares, List<Valor> valores, Guid conta, DateTime agora)
    {
        var tela = new StringBuilder();
        tela.Append("<div class=\"destaque\"><div class=\"d1\"><span class=\"sharp-text sharp-centre t-proximo\">A semana termina em</span></div><div class=\"d2\"><span class=\"sharp-text sharp-centre t-evento\">")
            .Append(valores.Count > 0 ? Falta(valores[0].Fim - agora) : "...").Append("</span></div><div class=\"d3\"><span class=\"sharp-text sharp-centre t-quando\">domingo, 23:59, em Brasília</span></div></div>");
        var premios = valores.Where(v => RankingSemanal.Escrever(v.Goblin, v.Coins) is not null).Select(v => ($"{v.Lugar}º lugar", RankingSemanal.Escrever(v.Goblin, v.Coins)!)).ToArray();
        for (var i = 0; i < Rankings.Length; i++)
        {
            var (tipo, como) = Rankings[i];
            var deste = lugares.Where(l => l.Tipo == tipo).ToList();
            var meu = deste.FirstOrDefault(l => l.Conta == conta);
            JanelaPronta.Assunto(tela, RankingSemanal.Titulo(tipo));
            for (var lugar = 1; lugar <= Mostrados; lugar++)
            {
                var quem = deste.ElementAtOrDefault(lugar - 1);
                Linha(quem is null ? $"{lugar}º&nbsp; Vago" : $"{lugar}º&nbsp; {WebUtility.HtmlEncode(quem.Nome)}", quem?.Pontos, quem is not null && quem == meu);
            }

            Linha(meu is null ? "Você ainda não pontuou" : meu.Lugar <= Mostrados ? "Você está no pódio" : $"Você: {meu.Lugar}º", meu?.Lugar > Mostrados ? meu.Pontos : null, meu is not null);

            void Linha(string nome, int? pontos, bool minha)
            {
                tela.Append("<div class=\"li").Append(minha ? " sobe" : string.Empty).Append("\"><div class=\"marca\"></div><span class=\"sharp-text t-li\">").Append(nome).Append("</span>");
                if (pontos is { } n)
                {
                    tela.Append("<span class=\"sharp-text sharp-right t-valor-li\">").Append(n.ToString("N0", Reset.Brasil)).Append("</span>");
                }

                JanelaPronta.Ficha(tela, RankingSemanal.Titulo(tipo), i >= Rankings.Length / 2, [("O que conta", como), .. premios]);
                tela.Append("</div>");
            }
        }

        return tela.ToString();
    }

    private static string Falta(TimeSpan tempo)
        => tempo.TotalDays >= 1 ? $"{(int)tempo.TotalDays} d {tempo.Hours} h" : tempo.TotalHours >= 1 ? $"{(int)tempo.TotalHours} h {tempo.Minutes:00} min" : $"{Math.Max(tempo.Minutes, 1)} min";
}

internal sealed record Premiado(string Tipo, int Lugar, string Nome, int Goblin, int Coins);

internal sealed record Colocado(string Tipo, int Lugar, Guid Conta, string Nome, int Pontos);

/// <param name="Fim">Quando a semana acaba, em UTC.</param>
internal sealed record Valor(int Lugar, int Goblin, int Coins, DateTime Fim);
