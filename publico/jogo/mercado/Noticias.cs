// A página Notícias do painel do OpenMU, onde a equipe escreve o que sai em #noticias no site. As regras ficam no banco
// (publico/backup/noticias.sql). O painel não aceita páginas novas no roteador dele, então esta é uma página comum, em /noticias, com o
// login do próprio painel. Os arquivos dela vão dentro da DLL (pasta noticias).
namespace Fenrir.Mercado;

using System.Text.Json;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Components.Rendering;
using Microsoft.AspNetCore.Components.Routing;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using Npgsql;
using NpgsqlTypes;

/// <summary>Só quem entrou no painel e tem o papel de operador. A chave de API do site não serve aqui.</summary>
[Route("noticias")]
[Authorize(AuthenticationSchemes = "Cookies", Policy = "Admin.AuthenticatedOperator")]
public class NoticiasController(ILogger<NoticiasController> logger) : ControllerBase
{
    // Fora desta lista nada é servido.
    private static readonly Dictionary<string, string> Arquivos = new()
    {
        ["pagina.html"] = "text/html; charset=utf-8",
        ["pagina.css"] = "text/css; charset=utf-8",
        ["pagina.js"] = "text/javascript; charset=utf-8",
        ["noticia-texto.js"] = "text/javascript; charset=utf-8",
        ["cena.jpg"] = "image/jpeg",
        ["season6.jpg"] = "image/jpeg",
        ["faixa.jpg"] = "image/jpeg",
    };

    private string Autor => this.User.Identity?.Name ?? "equipe";

    [HttpGet]
    public IActionResult Pagina() => this.Arquivo("pagina.html");

    [HttpGet("arquivo/{nome}")]
    public IActionResult Arquivo(string nome)
    {
        if (!Arquivos.TryGetValue(nome, out var tipo) || typeof(NoticiasController).Assembly.GetManifestResourceStream("noticias." + nome) is not { } conteudo)
        {
            return this.NotFound();
        }

        this.Response.Headers.ContentSecurityPolicy = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'";
        this.Response.Headers.CacheControl = "no-cache";
        this.Response.Headers.XContentTypeOptions = "nosniff";
        return this.File(conteudo, tipo);
    }

    [HttpGet("lista")]
    public Task<IActionResult> ListarAsync() => this.PedirAsync("select noticias.listar()");

    // O corpo só entra como JSON, e o cookie do painel é SameSite: outro site não consegue mandar este pedido.
    [HttpPost("salvar/{id:long?}")]
    public Task<IActionResult> SalvarAsync(long? id, [FromBody] JsonElement dados)
    {
        logger.LogInformation("Notícias: {Autor} salvou {Id}.", this.Autor, id?.ToString() ?? "uma nova");
        return this.PedirAsync(
            "select noticias.salvar($1, $2, $3)",
            new NpgsqlParameter { Value = this.Autor },
            new NpgsqlParameter { Value = (object?)id ?? DBNull.Value, NpgsqlDbType = NpgsqlDbType.Bigint },
            new NpgsqlParameter { Value = dados.GetRawText(), NpgsqlDbType = NpgsqlDbType.Jsonb });
    }

    [HttpPost("apagar")]
    public Task<IActionResult> ApagarAsync([FromBody] long id)
    {
        logger.LogInformation("Notícias: {Autor} apagou {Id}.", this.Autor, id);
        return this.PedirAsync("select noticias.apagar($1)", new NpgsqlParameter { Value = id });
    }

    private async Task<IActionResult> PedirAsync(string sql, params NpgsqlParameter[] valores)
    {
        this.Response.Headers.CacheControl = "no-store";
        try
        {
            return this.Content(await Banco.PedirAsync(sql, valores).ConfigureAwait(false), "application/json");
        }
        catch (Recusa e)
        {
            return this.Conflict(new { erro = e.Message });
        }
        catch (NpgsqlException e)
        {
            logger.LogError(e, "Notícias: o banco recusou o pedido.");
            return this.StatusCode(503, new { erro = "O banco não respondeu. Tente de novo em instantes." });
        }
    }
}

/// <summary>Os links do menu do painel. O menu não aceita entrada de fora, então a de Notícias vai junto da primeira, a de Início.</summary>
public class LinkDoMenu : NavLink
{
    protected override void BuildRenderTree(RenderTreeBuilder builder)
    {
        builder.OpenRegion(0);
        base.BuildRenderTree(builder);
        builder.CloseRegion();
        if (this.AdditionalAttributes is { } dados && dados.TryGetValue("href", out var destino) && destino is "" && dados.TryGetValue("class", out var classe) && classe is "nav-link")
        {
            // b-xppkr9yerf é a marca do estilo do menu original. Se mudar numa versão nova do OpenMU, o link continua valendo, só sem o desenho.
            builder.AddMarkupContent(1, """
                <a class="nav-link mt-2" id="menu-noticias" href="noticias" target="_blank" b-xppkr9yerf><span class="oi oi-bullhorn" aria-hidden="true" b-xppkr9yerf></span> Notícias do site</a>
                """);
        }
    }
}
