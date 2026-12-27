// Janela que o servidor manda pronta, em RML, para o painel da tecla J do cliente: a dos eventos (Eventos.cs) e a dos atributos
// (Atributos.cs). Vai pela mesma mensagem da lista de comandos: uma lista marcada com "@eventos", em que as descrições emendadas são a
// tela. O cliente a mostra dentro do chat_command.rml (launcher/codigo/eventos.c), e o visual fica no chat_command.rcss do tema. Logo
// depois vai a lista de comandos verdadeira, para a tecla J continuar certa.
namespace Fenrir.Trava;

using System.Runtime.CompilerServices;
using System.Text;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands;
using MUnique.OpenMU.GameLogic.Views;
using MUnique.OpenMU.GameServer.RemoteView;

internal static class JanelaPronta
{
    private const int BytesPorParte = 250; // o campo da mensagem tem 256
    private static readonly TimeSpan Intervalo = TimeSpan.FromMilliseconds(400);
    private static readonly ConditionalWeakTable<Player, StrongBox<DateTime>> Ultimos = new();

    /// <param name="titulo">O nome da janela, na moldura.</param>
    /// <param name="notas">As duas linhas do rodapé, ao lado do botão de sair.</param>
    /// <param name="miolo">Só é montado se a janela for mesmo aberta.</param>
    public static async ValueTask MostrarAsync(Player player, string titulo, (string Primeira, string Segunda) notas, Func<string> miolo)
    {
        if (player is not RemotePlayer remoto)
        {
            return;
        }

        // Segurar a tecla não pode virar uma enxurrada de mensagens.
        var ultimo = Ultimos.GetValue(player, _ => new StrongBox<DateTime>());
        var agora = DateTime.UtcNow;
        if (agora - ultimo.Value < Intervalo)
        {
            return;
        }

        ultimo.Value = agora;
        var tela = $"<div class=\"titulo-pronta\"><span class=\"sharp-text sharp-centre t-titulo\">{titulo}</span></div>{miolo()}"
            + $"<div class=\"nota\"><span class=\"sharp-text sharp-centre t-dica\">{notas.Primeira}</span></div><div class=\"nota nota2\"><span class=\"sharp-text sharp-centre t-dica\">{notas.Segunda}</span></div>";
        var lista = Repartir(tela).Select((p, i) => new ChatCommandInfo(i == 0 ? "@eventos" : "@", titulo, p, CharacterStatus.Normal, string.Empty, [])).ToList();
        await new ChatCommandListViewPlugIn(remoto).ShowChatCommandListAsync(lista).ConfigureAwait(false);
        var comandos = player.GetAvailableChatCommandInfos().ToList();
        await player.InvokeViewPlugInAsync<IChatCommandListViewPlugIn>(p => p.ShowChatCommandListAsync(comandos)).ConfigureAwait(false);
    }

    /// <summary>A ficha que aparece à esquerda com o mouse em cima da linha.</summary>
    /// <param name="paraCima">Na metade de baixo da janela a ficha cresce para cima, para não sair da tela.</param>
    public static void Ficha(StringBuilder tela, string nome, bool paraCima, params (string Titulo, string Texto)[] partes)
    {
        tela.Append("<div class=\"ficha").Append(paraCima ? " cima" : string.Empty).Append("\"><div class=\"nome\"><span class=\"sharp-text t-titulo-ficha\">").Append(nome).Append("</span></div><div class=\"corpo\">");
        foreach (var (titulo, texto) in partes)
        {
            // A altura do texto não conta para a caixa em volta, porque ele é desenhado em pixels da tela; por isso cada linha é medida aqui.
            tela.Append("<div class=\"lr\"><span class=\"sharp-text t-rotulo-ficha\">").Append(titulo).Append("</span></div>");
            foreach (var linha in Quebrar(texto, 36))
            {
                tela.Append("<div class=\"lt\"><span class=\"sharp-text t-ficha\">").Append(linha).Append("</span></div>");
            }
        }

        tela.Append("</div></div>");
    }

    /// <summary>O nome de um grupo de linhas, entre dois fios dourados.</summary>
    public static void Assunto(StringBuilder tela, string titulo)
        => tela.Append("<div class=\"assunto\"><div class=\"fio fio-e\"></div><span class=\"sharp-text sharp-centre t-assunto\">").Append(titulo).Append("</span><div class=\"fio fio-d\"></div></div>");

    /// <summary>Corta em partes que cabem no campo da mensagem, sem dividir uma letra acentuada.</summary>
    private static IEnumerable<string> Repartir(string texto)
    {
        var (inicio, bytes) = (0, 0);
        for (var i = 0; i < texto.Length; i++)
        {
            var custo = texto[i] < 0x80 ? 1 : texto[i] < 0x800 ? 2 : 3;
            if (bytes + custo > BytesPorParte)
            {
                yield return texto[inicio..i];
                (inicio, bytes) = (i, 0);
            }

            bytes += custo;
        }

        yield return texto[inicio..];
    }

    private static IEnumerable<string> Quebrar(string texto, int letras)
    {
        var linha = new StringBuilder();
        foreach (var palavra in texto.Split(' '))
        {
            if (linha.Length > 0 && linha.Length + 1 + palavra.Length > letras)
            {
                yield return linha.ToString();
                linha.Clear();
            }

            linha.Append(linha.Length > 0 ? " " : string.Empty).Append(palavra);
        }

        yield return linha.ToString();
    }
}
