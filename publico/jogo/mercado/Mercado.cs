// Lado do jogo do mercado do site. As regras e os saldos ficam no banco (publico/backup/mercado.sql); aqui só entra o que depende
// de o servidor estar vivo: garantir que a conta está fora do jogo enquanto o baú é mexido, e os comandos da equipe para as Fenrir Coins.
using Fenrir.Mercado;
using Microsoft.AspNetCore.Hosting;

[assembly: HostingStartup(typeof(Entrada))]

namespace Fenrir.Mercado;

using System.ComponentModel.DataAnnotations;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.RegularExpressions;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands.Arguments;
using MUnique.OpenMU.Interfaces;
using MUnique.OpenMU.PlugIns;
using Npgsql;
using NpgsqlTypes;

/// <summary>Acrescenta o endereço do mercado à API do OpenMU e as Fenrir Coins ao painel (ASPNETCORE_HOSTINGSTARTUPASSEMBLIES no Dockerfile).</summary>
public class Entrada : IHostingStartup
{
    public void Configure(IWebHostBuilder builder)
        => builder.ConfigureServices(s => s.AddHostedService<Reinicio>().AddScoped<Microsoft.AspNetCore.Components.IComponentActivator, TrocaDeTelas>()
            .AddControllers().AddApplicationPart(typeof(Entrada).Assembly));
}

/// <summary>Uma regra do mercado recusou o pedido. A mensagem já está pronta para o jogador.</summary>
public class Recusa(string mensagem) : Exception(mensagem);

internal static class Banco
{
    private static readonly Lazy<NpgsqlDataSource> Fonte = new(() => NpgsqlDataSource.Create(new NpgsqlConnectionStringBuilder
    {
        Host = Environment.GetEnvironmentVariable("DB_HOST"),
        Database = "openmu",
        Username = Environment.GetEnvironmentVariable("DB_ADMIN_USER"),
        Password = Environment.GetEnvironmentVariable("DB_ADMIN_PW"),
        MaxPoolSize = 5,
        CommandTimeout = 10,
        ApplicationName = "mercado",
    }));

    public static NpgsqlCommand Comando(string sql, params NpgsqlParameter[] valores)
    {
        var comando = Fonte.Value.CreateCommand(sql);
        comando.Parameters.AddRange(valores);
        return comando;
    }

    public static async Task<string> PedirAsync(string sql, params NpgsqlParameter[] valores)
    {
        await using var comando = Comando(sql, valores);
        try
        {
            return (string)(await comando.ExecuteScalarAsync().ConfigureAwait(false))!;
        }
        catch (PostgresException e) when (e.SqlState == "P0001")
        {
            throw new Recusa(e.MessageText);
        }
    }
}

/// <summary>Operações do site que mexem no baú do jogo. Mesma chave de API e mesmo papel que o site já usa para trocar senhas.</summary>
[ApiController]
[Route("api/mercado")]
[Authorize(AuthenticationSchemes = "OpenMU.ApiKey", Policy = "Admin.AuthenticatedOperator")]
public class MercadoController(ILoginServer logins, IServerProvider servidores, ILogger<MercadoController> logger) : ControllerBase
{
    private static readonly HashSet<string> Operacoes = ["guardar", "vender", "sacar_item", "sacar_joias"];

    [HttpPost("{conta}/{operacao}")]
    public async Task<IActionResult> MoverAsync(string conta, string operacao, [FromBody] JsonElement dados)
    {
        if (!Operacoes.Contains(operacao))
        {
            return this.NotFound();
        }

        // Com a reserva ninguém entra no jogo com a conta. O jogo só solta o login depois de salvar, então o banco já está em dia.
        var reserva = RandomNumberGenerator.GetInt32(byte.MaxValue + 1, int.MaxValue);
        if (!await logins.TryReserveAccountAsync(conta, reserva).ConfigureAwait(false))
        {
            return this.Conflict(new { erro = "Saia do jogo antes. Se acabou de sair, espere alguns segundos." });
        }

        try
        {
            if (await this.AindaNoJogoAsync(conta).ConfigureAwait(false))
            {
                return this.Conflict(new { erro = "Seu personagem ainda está no jogo, talvez treinando sozinho. Entre, encerre o treino e saia." });
            }

            var resultado = await Banco.PedirAsync(
                "select mercado.mover($1, $2, $3)::text",
                new NpgsqlParameter { Value = operacao },
                new NpgsqlParameter { Value = conta },
                new NpgsqlParameter { Value = dados.GetRawText(), NpgsqlDbType = NpgsqlDbType.Jsonb }).ConfigureAwait(false);
            logger.LogInformation("Mercado: {Operacao} da conta {Conta}: {Resultado}", operacao, conta, resultado);
            return this.Content(resultado, "application/json");
        }
        catch (Recusa e)
        {
            return this.Conflict(new { erro = e.Message });
        }
        finally
        {
            await logins.ReleaseAccountReservationAsync(conta, reserva).ConfigureAwait(false);
        }
    }

    // O treino offline e uma conta derrubada pelo painel ficam fora do servidor de login enquanto o personagem ainda está na memória.
    private async Task<bool> AindaNoJogoAsync(string conta)
    {
        foreach (var contexto in servidores.Servers.OfType<IGameServerContextProvider>().Select(s => s.Context))
        {
            var jogadores = await contexto.GetPlayersAsync().ConfigureAwait(false);
            if (contexto.OfflinePlayerManager.IsActive(conta)
                || jogadores.Any(j => string.Equals(j.Account?.LoginName, conta, StringComparison.OrdinalIgnoreCase)))
            {
                return true;
            }
        }

        return false;
    }
}

public class CoinsArgs : ArgumentsBase
{
    [Argument("pers")]
    [ValueReference(ChatCommandValueReference.CharacterName)]
    public string? Personagem { get; set; }

    [Argument("qtd")]
    public int Quantidade { get; set; }

    [Argument("motivo")]
    public string? Motivo { get; set; }
}

public class CoinsMapaArgs : ArgumentsBase
{
    [Argument("qtd")]
    public int Quantidade { get; set; }

    [Argument("motivo")]
    public string? Motivo { get; set; }
}

public class CoinsRegistroArgs : ArgumentsBase
{
    [Argument("pers", false)]
    [ValueReference(ChatCommandValueReference.CharacterName)]
    public string? Personagem { get; set; }
}

public class DarVipArgs : ArgumentsBase
{
    [Argument("pers")]
    [ValueReference(ChatCommandValueReference.CharacterName)]
    public string? Personagem { get; set; }

    [Argument("dias")]
    public int Dias { get; set; }

    [Argument("motivo")]
    public string? Motivo { get; set; }
}

public class DoacaoArgs : ArgumentsBase
{
    [Argument("num")]
    public int Numero { get; set; }

    [Argument("aceita")]
    [ValidValues("sim", "nao")]
    public string? Aceita { get; set; }
}

/// <summary>Base dos comandos de Fenrir Coins: separa os campos (o motivo pode ter espaços) e mostra as recusas a quem digitou.</summary>
public abstract partial class ComandoDeCoins : IChatCommandPlugIn
{
    public abstract string Key { get; }

    public CharacterStatus MinCharacterStatusRequirement => CharacterStatus.GameMaster;

    public async ValueTask HandleCommandAsync(Player player, string command)
    {
        try
        {
            // O painel da tecla J pode mandar os campos com o nome curto na frente (qtd=10); digitado, vêm só na ordem.
            var campos = Nomes().Replace(command.Trim(), " ").Split(' ', StringSplitOptions.RemoveEmptyEntries)[1..];
            await this.ExecutarAsync(player, campos).ConfigureAwait(false);
        }
        catch (Recusa e)
        {
            await player.ShowBlueMessageAsync(e.Message).ConfigureAwait(false);
        }
        catch (Exception e)
        {
            player.Logger.LogError(e, "Falha no comando {Comando}.", this.Key);
            await player.ShowBlueMessageAsync($"Não deu para confirmar a entrega. Confira com {this.Registro} antes de repetir.").ConfigureAwait(false);
        }
    }

    protected virtual string Registro => "/coinsregistro";

    protected abstract ValueTask ExecutarAsync(Player player, string[] campos);

    protected static int Quantidade(string texto)
        => int.TryParse(texto, out var n) ? n : throw new Recusa("A quantidade precisa ser um número inteiro.");

    protected static async Task<string> DarAsync(Player equipe, string personagem, int quantidade, string motivo)
    {
        var nome = await Banco.PedirAsync(
            "select mercado.entregar($1, $2, $3, $4)",
            new NpgsqlParameter { Value = equipe.Name },
            new NpgsqlParameter { Value = personagem },
            new NpgsqlParameter { Value = quantidade },
            new NpgsqlParameter { Value = motivo }).ConfigureAwait(false);
        equipe.Logger.LogInformation("Fenrir Coins: {Equipe} entregou {Quantidade} a {Personagem}: {Motivo}", equipe.Name, quantidade, nome, motivo);
        return nome;
    }

    internal static ValueTask AvisarAsync(Player jogador, int quantidade)
        => quantidade > 0 ? jogador.ShowBlueMessageAsync($"Você ganhou {quantidade} Fenrir Coins! Use na loja do jogo (tecla X) ou no mercado do site.") : ValueTask.CompletedTask;

    [GeneratedRegex(@" (pers|qtd|dias|motivo|num|aceita)=")]
    private static partial Regex Nomes();
}

[PlugIn]
[Display(Name = "Comando /coins", Description = "Entrega Fenrir Coins a um personagem, mesmo fora do jogo. Quantidade negativa corrige um engano.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414C60")]
[ChatCommandHelp("/coins", typeof(CoinsArgs), CharacterStatus.GameMaster)]
public class CoinsPlugIn : ComandoDeCoins
{
    public override string Key => "/coins";

    protected override async ValueTask ExecutarAsync(Player player, string[] campos)
    {
        if (campos.Length < 3)
        {
            throw new Recusa("Use: /coins personagem quantidade motivo");
        }

        var quantidade = Quantidade(campos[1]);
        var nome = await DarAsync(player, campos[0], quantidade, string.Join(' ', campos[2..])).ConfigureAwait(false);
        await player.ShowBlueMessageAsync($"{nome}: {quantidade:+0;-0} Fenrir Coins.").ConfigureAwait(false);
        if (player.GameContext.GetPlayerByCharacterName(nome) is { } premiado)
        {
            await AvisarAsync(premiado, quantidade).ConfigureAwait(false);
        }
    }
}

[PlugIn]
[Display(Name = "Comando /coinsmapa", Description = "Entrega Fenrir Coins a todos os jogadores que estão no mesmo mapa que você, menos a equipe.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414C61")]
[ChatCommandHelp("/coinsmapa", typeof(CoinsMapaArgs), CharacterStatus.GameMaster)]
public class CoinsMapaPlugIn : ComandoDeCoins
{
    public override string Key => "/coinsmapa";

    protected override async ValueTask ExecutarAsync(Player player, string[] campos)
    {
        if (campos.Length < 2 || Quantidade(campos[0]) is not (> 0 and var quantidade))
        {
            throw new Recusa("Use: /coinsmapa quantidade motivo");
        }

        var presentes = (await player.GameContext.GetPlayersAsync().ConfigureAwait(false))
            .Where(j => j.CurrentMap is { } mapa && mapa == player.CurrentMap && j.Account?.State == AccountState.Normal && j.SelectedCharacter is not null)
            .ToList();
        var premiados = 0;
        foreach (var jogador in presentes)
        {
            try
            {
                await DarAsync(player, jogador.Name, quantidade, string.Join(' ', campos[1..])).ConfigureAwait(false);
                await AvisarAsync(jogador, quantidade).ConfigureAwait(false);
                premiados++;
            }
            catch (Recusa e)
            {
                await player.ShowBlueMessageAsync($"{jogador.Name}: {e.Message}").ConfigureAwait(false);
            }
        }

        await player.ShowBlueMessageAsync($"{quantidade} Fenrir Coins para {premiados} de {presentes.Count} jogadores do mapa.").ConfigureAwait(false);
    }
}

[PlugIn]
[Display(Name = "Comando /coinsregistro", Description = "Mostra as 10 últimas entregas de Fenrir Coins, de todos ou de um personagem.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414C62")]
[ChatCommandHelp("/coinsregistro", typeof(CoinsRegistroArgs), CharacterStatus.GameMaster)]
public class CoinsRegistroPlugIn : ComandoDeCoins
{
    public override string Key => "/coinsregistro";

    protected override async ValueTask ExecutarAsync(Player player, string[] campos)
    {
        var linhas = await Banco.PedirAsync("select mercado.registro($1)", new NpgsqlParameter { Value = campos.FirstOrDefault() ?? string.Empty }).ConfigureAwait(false);
        foreach (var linha in linhas.Split('\n'))
        {
            await player.ShowBlueMessageAsync(linha).ConfigureAwait(false);
        }
    }
}

[PlugIn]
[Display(Name = "Comando /darvip", Description = "Dá dias de VIP à conta de um personagem, mesmo fora do jogo. Dias negativos tiram.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4C4F4A410013")]
[ChatCommandHelp("/darvip", typeof(DarVipArgs), CharacterStatus.GameMaster)]
public class DarVipPlugIn : ComandoDeCoins
{
    public override string Key => "/darvip";

    protected override string Registro => "/vipregistro";

    protected override async ValueTask ExecutarAsync(Player player, string[] campos)
    {
        if (campos.Length < 3 || !int.TryParse(campos[1], out var dias))
        {
            throw new Recusa("Use: /darvip personagem dias motivo");
        }

        // Quem está no jogo recebe o prazo e o aviso pelo VipDoSite (publico/jogo/trava/Vip.cs), em até 5 segundos.
        var motivo = string.Join(' ', campos[2..]);
        var resposta = await Banco.PedirAsync(
            "select vip.dar_personagem($1, $2, $3, $4)",
            new NpgsqlParameter { Value = player.Name },
            new NpgsqlParameter { Value = campos[0] },
            new NpgsqlParameter { Value = dias },
            new NpgsqlParameter { Value = motivo }).ConfigureAwait(false);
        player.Logger.LogInformation("VIP: {Equipe} deu {Dias} dias a {Personagem}: {Motivo}", player.Name, dias, campos[0], motivo);
        await player.ShowBlueMessageAsync(resposta).ConfigureAwait(false);
    }
}

[PlugIn]
[Display(Name = "Comando /vipregistro", Description = "Mostra os 10 últimos VIPs dados pela equipe, de todos ou de um personagem.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4C4F4A410014")]
[ChatCommandHelp("/vipregistro", typeof(CoinsRegistroArgs), CharacterStatus.GameMaster)]
public class VipRegistroPlugIn : ComandoDeCoins
{
    public override string Key => "/vipregistro";

    protected override string Registro => this.Key;

    protected override async ValueTask ExecutarAsync(Player player, string[] campos)
    {
        var linhas = await Banco.PedirAsync("select vip.registro($1)", new NpgsqlParameter { Value = campos.FirstOrDefault() ?? string.Empty }).ConfigureAwait(false);
        foreach (var linha in linhas.Split('\n'))
        {
            await player.ShowBlueMessageAsync(linha).ConfigureAwait(false);
        }
    }
}

[PlugIn]
[Display(Name = "Comando /doacoes", Description = "Mostra as doações e as compras de VIP avisadas no site que esperam a equipe conferir.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4C4F4A410011")]
[ChatCommandHelp("/doacoes", CharacterStatus.GameMaster)]
public class DoacoesPlugIn : ComandoDeCoins
{
    public override string Key => "/doacoes";

    protected override async ValueTask ExecutarAsync(Player player, string[] campos)
    {
        foreach (var linha in (await Banco.PedirAsync("select loja.doacoes_abertas()").ConfigureAwait(false)).Split('\n'))
        {
            await player.ShowBlueMessageAsync(linha).ConfigureAwait(false);
        }
    }
}

[PlugIn]
[Display(Name = "Comando /doacao", Description = "Confirma (sim) um Pix recebido, e as Fenrir Coins ou o VIP entram na hora, ou recusa (nao).")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4C4F4A410012")]
[ChatCommandHelp("/doacao", typeof(DoacaoArgs), CharacterStatus.GameMaster)]
public class DoacaoPlugIn : ComandoDeCoins
{
    public override string Key => "/doacao";

    protected override async ValueTask ExecutarAsync(Player player, string[] campos)
    {
        var resposta = campos.ElementAtOrDefault(1)?.ToLowerInvariant();
        if (!long.TryParse(campos.FirstOrDefault(), out var numero) || resposta is not ("sim" or "nao" or "não"))
        {
            throw new Recusa("Use: /doacao numero sim, ou /doacao numero nao");
        }

        var partes = (await Banco.PedirAsync(
            "select loja.doacao_fechar($1, $2, $3)",
            new NpgsqlParameter { Value = numero },
            new NpgsqlParameter { Value = resposta == "sim" },
            new NpgsqlParameter { Value = player.Name }).ConfigureAwait(false)).Split('|');
        var (coins, dias) = (int.Parse(partes[1]), int.Parse(partes[2]));
        player.Logger.LogInformation("Doação {Numero}: {Equipe} respondeu {Resposta}, {Coins} Fenrir Coins e {Dias} dias de VIP para {Personagem}", numero, player.Name, resposta, coins, dias, partes[0]);
        await player.ShowBlueMessageAsync(dias > 0 ? $"{partes[0]}: +{dias} dias de VIP." : resposta == "sim" ? $"{partes[0]}: +{coins} Fenrir Coins." : $"Doação nº {numero} recusada.").ConfigureAwait(false);
        if (coins > 0 && player.GameContext.GetPlayerByCharacterName(partes[0]) is { } doador)
        {
            await doador.ShowBlueMessageAsync($"Obrigado pela doação! Você recebeu {coins} Fenrir Coins.").ConfigureAwait(false);
        }
    }
}
