// Painel de comandos (tecla J no cliente). O cliente mostra a lista na ordem em que o servidor manda, então é aqui que ela é
// organizada: para a equipe, os comandos de admin vêm primeiro, separados por assunto; o jogador comum só recebe os dele.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Runtime.InteropServices;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands;
using MUnique.OpenMU.GameLogic.Views;
using MUnique.OpenMU.GameServer;
using MUnique.OpenMU.GameServer.RemoteView;
using MUnique.OpenMU.Network.PlugIns;
using MUnique.OpenMU.PlugIns;

[PlugIn]
[Display(Name = "Painel de comandos", Description = "Organiza a lista da tecla J: comandos de admin primeiro, por assunto, e campos em português.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414C4E")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class Painel(RemotePlayer player) : IChatCommandListViewPlugIn
{
    private static readonly (string Titulo, string[] Comandos)[] Grupos =
    [
        ("Avisos", ["/goldnotice", "/slidenotice"]),
        ("Fenrir Coins", ["/coins", "/coinsmapa", "/coinsregistro", "/doacoes", "/doacao"]),
        ("VIP", ["/darvip", "/vipregistro"]),
        ("Jogadores", ["/online", "/charinfo", "/trace", "/track", "/disconnect", "/pk", "/guildmove", "/guilddisconnect"]),
        ("Punições", ["/chatban", "/chatunban", "/banchar", "/unbanchar", "/banacc", "/unbanacc"]),
        ("Itens e pontos", ["/fase", "/item", "/setmoney", "/getmoney", "/setlevel", "/getlevel", "/setmasterlevel", "/getmasterlevel", "/setresets",
            "/getresets", "/set", "/get", "/setleveluppoints", "/getleveluppoints", "/setmasterleveluppoints", "/getmasterleveluppoints"]),
        ("Seu personagem", ["/teleport", "/hide", "/unhide", "/skin", "/fireworks", "/xmasfireworks"]),
        ("Monstros e NPCs", ["/killall", "/createmonster", "/movemonster", "/walkmonster", "/showids", "/removenpc"]),
        ("Eventos", ["/startbc", "/startcc", "/startds", "/startkanturu", "/crywolf", "/skipwait"]),
    ];

    // Estes recebem um texto livre, mas o OpenMU não conta isso ao cliente, que os mandaria vazios.
    private static readonly HashSet<string> ComMensagem = ["/goldnotice", "/slidenotice", "/post", "/world"];

    // Sem campos, o cliente executaria no primeiro clique. Com um campo opcional ele abre antes a explicação e o botão Executar;
    // a tela do tema esconde o campo, e estes comandos ignoram o que vem depois do nome.
    private static readonly HashSet<string> ComConfirmacao =
        ["/killall", "/startbc", "/startcc", "/startds", "/startkanturu", "/crywolf", "/skipwait", "/reset", "/resetstats", "/offlevel"];

    // Limites reais do /item; o OpenMU só informa o tamanho do número.
    private static readonly Dictionary<string, long> MaximosDoItem = new() { ["Level"] = 15, ["ExcellentNumber"] = 63, ["Opt"] = 4 };

    // O nome só aparece na tela: quem identifica o campo na hora de enviar é a ordem ou o nome curto. No máximo 32 bytes.
    private static readonly Dictionary<string, string> Campos = new()
    {
        ["Amount"] = "Quantidade", ["AccountName"] = "Conta", ["CharacterName"] = "Personagem", ["IsoLanguageCode"] = "Idioma",
        ["DurationMinutes"] = "Minutos", ["MonsterNumber"] = "Número do monstro", ["IsIntelligent"] = "Age sozinho",
        ["Action"] = "Ação", ["Type"] = "Tipo", ["GuildName"] = "Guilda", ["MapIdOrName"] = "Mapa", ["Id"] = "Número (/showids)",
        ["Group"] = "Grupo do item", ["Number"] = "Número do item", ["Level"] = "Nível", ["ExcellentNumber"] = "Opções excelentes",
        ["Skill"] = "Com habilidade", ["Luck"] = "Com sorte", ["Opt"] = "Opção adicional", ["Ancient"] = "Conjunto antigo",
        ["AncientBonusLevel"] = "Bônus do conjunto antigo", ["Target"] = "Destino", ["Count"] = "Abates", ["Slot"] = "Espaço",
        ["Currency"] = "Moeda", ["SkinNumber"] = "Número do monstro", ["StatType"] = "Atributo", ["LevelUpPoints"] = "Pontos",
        ["MasterLevel"] = "Nível master", ["MasterLevelUpPoints"] = "Pontos master", ["Resets"] = "Resets", ["CommandName"] = "Comando", ["Dias"] = "Dias (menos para tirar)", ["Limite"] = "Beber abaixo de (%)", ["Numero"] = "Número (/doacoes)", ["Aceita"] = "Recebeu o valor",
    };

    private readonly ChatCommandListViewPlugIn _original = new(player);

    public ValueTask ShowChatCommandListAsync(IReadOnlyCollection<ChatCommandInfo> commands)
        => this._original.ShowChatCommandListAsync(Organizar(commands));

    private static List<ChatCommandInfo> Organizar(IReadOnlyCollection<ChatCommandInfo> comandos)
    {
        // Pela exigência do comando, e não pela do jogador: a lista já chega só com o que ele pode usar.
        var admin = comandos.Where(c => c.MinimumCharacterStatus >= CharacterStatus.GameMaster).ToDictionary(c => c.Command);
        var jogador = comandos.Where(c => c.MinimumCharacterStatus < CharacterStatus.GameMaster).Select(Traduzir).ToList();
        if (admin.Count == 0)
        {
            return jogador;
        }

        var lista = new List<ChatCommandInfo>();
        foreach (var (titulo, nomes) in Grupos)
        {
            Juntar(lista, titulo, nomes.Where(admin.ContainsKey).Select(n => Traduzir(admin[n])));
        }

        // Um comando novo do OpenMU aparece mesmo sem estar nos grupos.
        var agrupados = Grupos.SelectMany(g => g.Comandos).ToHashSet();
        Juntar(lista, "Outros de admin", admin.Values.Where(c => !agrupados.Contains(c.Command)).Select(Traduzir));
        Juntar(lista, "De todo jogador", jogador);
        return lista;
    }

    private static void Juntar(List<ChatCommandInfo> lista, string titulo, IEnumerable<ChatCommandInfo> comandos)
    {
        var itens = comandos.ToList();
        if (itens.Count > 0)
        {
            // O cliente não tem linha de título. A barra no começo faz o clique nela não virar conversa: o servidor ignora.
            lista.Add(new ChatCommandInfo($"/ --- {titulo} ---", titulo, string.Empty, CharacterStatus.GameMaster, string.Empty, []));
            lista.AddRange(itens);
        }
    }

    private static ChatCommandInfo Traduzir(ChatCommandInfo c) => c with
    {
        Description = c.Command == "/showids" ? "Mostra o número de cada monstro e NPC em volta, para usar no /removenpc e no /movemonster." : c.Description,
        Parameters = ComMensagem.Contains(c.Command) && c.Parameters.Count == 0
            ? [new ChatCommandParameterInfo("Mensagem", null, nameof(String), true, [])]
            : ComConfirmacao.Contains(c.Command) && c.Parameters.Count == 0
            ? [new ChatCommandParameterInfo("Confirmar", null, nameof(String), false, [])]
            : c.Parameters.Select(p => p with
            {
                Maximum = c.Command == "/item" && MaximosDoItem.TryGetValue(p.Name, out var maximo) ? maximo : p.Maximum,
                Name = Campos.GetValueOrDefault(p.Name, p.Name),
                ValueReferenceGroupWith = p.ValueReferenceGroupWith is { } g ? Campos.GetValueOrDefault(g, g) : null,
            }).ToList(),
    };
}
