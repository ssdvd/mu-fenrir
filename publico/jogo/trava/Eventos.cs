// Janela de eventos (tecla H no cliente). O H manda /eventos, e a resposta vai pela mesma mensagem da lista de comandos (tecla J):
// uma lista marcada com "@eventos", em que as descrições emendadas são a tela pronta em RML. O cliente a mostra dentro do
// chat_command.rml (launcher/codigo/eventos.c), e o visual fica no chat_command.rcss do tema. Logo depois vai a lista de comandos
// verdadeira, para a tecla J continuar certa. Os horários saem da configuração viva de cada evento: mudou no painel, muda aqui.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Globalization;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Text;
using MUnique.OpenMU.DataModel.Configuration;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.Crywolf;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands;
using MUnique.OpenMU.GameLogic.PlugIns.InvasionEvents;
using MUnique.OpenMU.GameLogic.PlugIns.PeriodicTasks;
using MUnique.OpenMU.GameLogic.Views;
using MUnique.OpenMU.GameServer.RemoteView;
using MUnique.OpenMU.PlugIns;

// Sem ChatCommandHelp de propósito: assim o comando não aparece na lista da tecla J.
[PlugIn]
[Display(Name = "Janela de eventos", Description = "Responde à tecla H com os horários, o local e a descrição dos eventos.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552455654")]
public class Eventos : IChatCommandPlugIn
{
    private const int BytesPorParte = 250; // o campo da mensagem tem 256
    private static readonly TimeSpan Intervalo = TimeSpan.FromMilliseconds(400);
    private static readonly CultureInfo Brasil = CultureInfo.GetCultureInfo("pt-BR");

    // O Brasil não tem horário de verão desde 2019, e a imagem do servidor pode não ter a tabela de fusos.
    private static readonly TimeZoneInfo Brasilia = TimeZoneInfo.CreateCustomTimeZone("Brasília", TimeSpan.FromHours(-3), "Brasília", "Brasília");
    private static readonly ConditionalWeakTable<Player, StrongBox<DateTime>> Ultimos = new();

    private static readonly (string Titulo, Ficha[] Eventos)[] Grupos =
    [
        ("Arenas",
        [
            new(typeof(DevilSquareStartPlugIn), "Devil Square", "Noria, com o Charon", "Ondas de monstros por {jogo} minutos. Quem faz mais pontos leva mais experiência e Zen.", "Convite do Diabo do seu nível, a partir do nível 15."),
            new(typeof(BloodCastleStartPlugIn), "Blood Castle", "Devias, Mensageiro do Arcanjo", "Quebre o portão, derrube a estátua e devolva a arma ao Arcanjo em até {jogo} minutos. Rende experiência, Zen e um item.", "Capa da Invisibilidade do seu nível, a partir do nível 15."),
            new(typeof(ChaosCastleStartPlugIn), "Chaos Castle", "Qualquer mapa, usando a armadura", "Todos contra todos por até {jogo} minutos, com o chão caindo. O último de pé ganha um item.", "Clique com o botão direito na Armadura do Guarda. Custa Zen e vale a partir do nível 15."),
            new(typeof(KanturuStartPlugIn), "Torre de Kanturu", "Kanturu Relics", "Batalha em grupo contra as mãos de Maya e o Pesadelo. A vitória abre a Refinery Tower.", "Pingente da Pedra da Lua equipado e nível 350. Entre pela Máquina do Portal. Até 15 jogadores."),
        ]),
        ("Invasões",
        [
            new(typeof(GoldenInvasionPlugIn), "Invasão Dourada", "{todos}", "Monstros dourados surgem nos mapas por {duracao} minutos. Os mais fortes deixam a Caixa de Kundun.", null),
            new(typeof(RedDragonInvasionPlugIn), "Dragão Vermelho", "{um}", "Dragões vermelhos atacam um dos mapas por {duracao} minutos. Deixam Joia da Bênção, da Alma ou do Caos.", null),
            new(typeof(WhiteWizardInvasionPlugIn), "Mago Branco", "{um}", "O Mago Branco e sua tropa de ogros invadem um dos mapas por {duracao} minutos. Ele deixa Joia da Bênção; os ogros, o Anel do Mago.", null),
            new(typeof(CrywolfPlugIn), "Crywolf", "Fortaleza de Crywolf", "Defesa da estátua contra o exército de Balgass. No horário começam os avisos; a batalha vem {avisos} minutos depois. As elfas protegem a estátua nos altares.", null),
        ]),
        ("Bônus",
        [
            new(typeof(HappyHourPlugIn), "Hora Feliz", "todos os mapas", "Por {duracao} minutos, a experiência vale {vezes} vezes mais em todos os mapas.", null),
        ]),
    ];

    public string Key => "/eventos";

    public CharacterStatus MinCharacterStatusRequirement => CharacterStatus.Normal;

    public async ValueTask HandleCommandAsync(Player player, string command)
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
        var partes = Repartir(Tela(player.GameContext, agora)).ToList();
        var lista = partes.Select((p, i) => new ChatCommandInfo(i == 0 ? "@eventos" : "@", "Eventos", p, CharacterStatus.Normal, string.Empty, [])).ToList();
        await new ChatCommandListViewPlugIn(remoto).ShowChatCommandListAsync(lista).ConfigureAwait(false);
        var comandos = player.GetAvailableChatCommandInfos().ToList();
        await player.InvokeViewPlugInAsync<IChatCommandListViewPlugIn>(p => p.ShowChatCommandListAsync(comandos)).ConfigureAwait(false);
    }

    /// <summary>Corta em partes que cabem no campo da mensagem, sem dividir uma letra acentuada.</summary>
    public static IEnumerable<string> Repartir(string texto)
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

    public static string Tela(IGameContext jogo, DateTime agora)
    {
        var ligados = jogo.PlugInManager.GetActivePlugInsOf<IPeriodicTaskPlugIn>().ToList();
        var grupos = Grupos.Select(g => (g.Titulo, Linhas: g.Eventos.Select(f => Linha.Criar(f, ligados, jogo, agora)).OfType<Linha>().ToList())).Where(g => g.Linhas.Count > 0).ToList();
        if (grupos.Count == 0)
        {
            return "<div class=\"destaque\"><span class=\"sharp-text sharp-centre t-proximo\">Nenhum evento marcado</span></div>";
        }

        // O que está acontecendo não é o próximo: o destaque é sempre de quem ainda vai começar.
        var proximo = grupos.SelectMany(g => g.Linhas).MinBy(l => l.Proximo)!;
        var tela = new StringBuilder();
        tela.Append("<div class=\"destaque\"><div class=\"d1\"><span class=\"sharp-text sharp-centre t-proximo\">Próximo evento</span></div><div class=\"d2\"><span class=\"sharp-text sharp-centre t-evento\">")
            .Append(proximo.Ficha.Nome).Append("</span></div><div class=\"d3\"><span class=\"sharp-text sharp-centre t-quando\">").Append(Relogio(proximo.Proximo)).Append(", ").Append(Falta(proximo.Proximo - agora)).Append("</span></div></div>");
        var (feitas, total) = (0, grupos.Sum(g => g.Linhas.Count));
        foreach (var (titulo, linhas) in grupos)
        {
            tela.Append("<div class=\"assunto\"><div class=\"fio fio-e\"></div><span class=\"sharp-text sharp-centre t-assunto\">").Append(titulo).Append("</span><div class=\"fio fio-d\"></div></div>");
            foreach (var l in linhas)
            {
                // Na metade de baixo a ficha cresce para cima, para não sair da tela.
                l.Escrever(tela, agora, ++feitas > total / 2);
            }
        }

        return tela.ToString();
    }

    private static string Relogio(DateTime utc) => TimeZoneInfo.ConvertTimeFromUtc(utc, Brasilia).ToString("HH:mm", CultureInfo.InvariantCulture);

    private static string Falta(TimeSpan tempo)
    {
        var minutos = (int)Math.Ceiling(tempo.TotalMinutes);
        return minutos >= 1440 ? $"em {minutos / 1440} d {minutos % 1440 / 60} h" : minutos >= 60 ? $"em {minutos / 60} h {minutos % 60:00} min" : $"em {minutos} min";
    }

    /// <summary>O que é fixo de cada evento. Entre chaves, o que sai da configuração.</summary>
    private sealed record Ficha(Type Plugin, string Nome, string Local, string Texto, string? Entrada);

    /// <param name="Horas">Horários do dia, já em Brasília e em ordem.</param>
    private sealed record Linha(Ficha Ficha, string Local, string Texto, List<string> Horas, string? Nota, DateTime Proximo, bool Agora, string Aviso, bool Curta)
    {
        public static Linha? Criar(Ficha ficha, List<IPeriodicTaskPlugIn> ligados, IGameContext jogo, DateTime agora)
        {
            var fuso = jogo.ServerTimeZone; // sem fuso no painel, o OpenMU usa UTC
            var servidor = (jogo as IGameServerContext)?.Id;
            var plugin = ligados.FirstOrDefault(p => ficha.Plugin.IsInstanceOfType(p));
            if (plugin is CrywolfPlugIn { Configuration: { } crywolf })
            {
                var datas = Enumerable.Range(-1, 9).Select(d => DateOnly.FromDateTime(TimeZoneInfo.ConvertTimeFromUtc(agora, fuso)).AddDays(d)).Where(d => crywolf.StartDays.Contains(d.DayOfWeek))
                    .SelectMany(d => crywolf.StartTimes.Select(h => TimeZoneInfo.ConvertTimeToUtc(d.ToDateTime(h, DateTimeKind.Unspecified), fuso))).Order().ToList();
                if (datas.All(d => d <= agora))
                {
                    return null;
                }

                var total = crywolf.Notify1Duration + crywolf.Notify2Duration + crywolf.ReadyDuration + crywolf.BattleDuration;
                // O dia também muda de fuso: 01:00 de quinta no servidor é quarta em Brasília.
                var dias = datas.Select(d => TimeZoneInfo.ConvertTimeFromUtc(d, Brasilia).DayOfWeek).Distinct().OrderBy(d => ((int)d + 6) % 7).Select(d => Brasil.DateTimeFormat.GetDayName(d).Replace("-feira", string.Empty)).ToList();
                var onde = crywolf.GameServerId switch { 0 => "Odin", 20 => "Thor", var n => $"servidor {n}" };
                var avisos = Math.Round((crywolf.Notify1Duration + crywolf.Notify2Duration + crywolf.ReadyDuration).TotalMinutes);
                return new Linha(ficha, ficha.Local, ficha.Texto.Replace("{avisos}", $"{avisos:0}"), EmBrasilia(datas), $"{Juntar(dias, " e ")}, só no {onde}", datas.First(d => d > agora), servidor == crywolf.GameServerId && datas.Any(d => d <= agora && agora < d + total), "acontecendo", true);
            }

            if (plugin?.GetType().GetProperty("Configuration")?.GetValue(plugin) is not PeriodicTaskConfiguration ajuste || ajuste.GetNextStartUtc(agora, fuso) is not { } proximo
                || (servidor is { } s && !ajuste.IsEnabledOnServer(s)))
            {
                return null;
            }

            var hoje = DateOnly.FromDateTime(TimeZoneInfo.ConvertTimeFromUtc(agora, fuso));
            var inicios = new[] { hoje.AddDays(-1), hoje }.SelectMany(d => ajuste.Timetable.Select(h => TimeZoneInfo.ConvertTimeToUtc(d.ToDateTime(h, DateTimeKind.Unspecified), fuso))).Order().ToList();
            var jogos = plugin is IPeriodicMiniGameStartPlugIn mini ? jogo.Configuration.MiniGameDefinitions.Where(m => m.Type == mini.Key).ToList() : [];
            var aberto = jogos.Count > 0 ? jogos.Max(m => m.EnterDuration) : ajuste.TaskDuration; // nas arenas, só enquanto dá para entrar
            var mapas = (ajuste as PeriodicInvasionConfiguration)?.Mobs.SelectMany(m => m.MapIds).Distinct()
                .Select(n => jogo.Configuration.Maps.FirstOrDefault(m => m.Number == n)?.Name.GetTranslation(Brasil)).OfType<string>().ToList() ?? [];
            string Trocar(string t) => t.Replace("{jogo}", jogos.Count > 0 ? $"{jogos.Max(m => m.GameDuration).TotalMinutes:0}" : string.Empty)
                .Replace("{duracao}", $"{ajuste.TaskDuration.TotalMinutes:0}").Replace("{vezes}", ((ajuste as HappyHourConfiguration)?.ExperienceMultiplier ?? 1).ToString("0.##", Brasil))
                .Replace("{todos}", Juntar(mapas, " e ")).Replace("{um}", Juntar(mapas, " ou "));
            var horas = EmBrasilia(inicios);
            return new Linha(ficha, Trocar(ficha.Local), Trocar(ficha.Texto), horas, null, proximo, inicios.Any(i => i <= agora && agora < i + aberto), jogos.Count > 0 ? "aberto agora" : "acontecendo", horas.Count <= 4);
        }

        public void Escrever(StringBuilder tela, DateTime agora, bool paraCima)
        {
            var classe = "ev" + (this.Curta ? " curta" : string.Empty) + (this.Agora ? " agora" : this.Proximo - agora <= TimeSpan.FromMinutes(30) ? " perto" : string.Empty);
            tela.Append("<div class=\"").Append(classe).Append("\"><div class=\"marca\"></div><span class=\"sharp-text t-nome\">").Append(this.Ficha.Nome)
                .Append("</span><span class=\"sharp-text sharp-right t-falta\">").Append(this.Agora ? this.Aviso : Falta(this.Proximo - agora)).Append("</span>");
            if (!this.Curta)
            {
                tela.Append("<span class=\"sharp-text t-local\">").Append(this.Local).Append("</span>");
            }

            // Com poucos horários, o local vai na mesma linha.
            var proxima = Relogio(this.Proximo);
            tela.Append("<span class=\"sharp-text t-horas\">").AppendJoin("&nbsp; ", this.Horas.Select(h => h == proxima ? $"<span class=\"p\">{h}</span>" : h));
            if (this.Curta)
            {
                tela.Append("&nbsp; <span class=\"l\">").Append(this.Nota ?? this.Local).Append("</span>");
            }

            tela.Append("</span><div class=\"ficha").Append(paraCima ? " cima" : string.Empty).Append("\"><div class=\"nome\"><span class=\"sharp-text t-titulo-ficha\">").Append(this.Ficha.Nome).Append("</span></div><div class=\"corpo\">");
            Paragrafo(tela, "Onde", this.Local);
            Paragrafo(tela, "O que é", this.Texto);
            if (this.Ficha.Entrada is { } entrada)
            {
                Paragrafo(tela, "Para entrar", entrada);
            }

            tela.Append("</div></div></div>");
        }

        // A altura do texto não conta para a caixa em volta, porque ele é desenhado em pixels da tela; por isso cada linha é medida aqui.
        private static void Paragrafo(StringBuilder tela, string titulo, string texto)
        {
            tela.Append("<div class=\"lr\"><span class=\"sharp-text t-rotulo-ficha\">").Append(titulo).Append("</span></div>");
            foreach (var linha in Quebrar(texto, 36))
            {
                tela.Append("<div class=\"lt\"><span class=\"sharp-text t-ficha\">").Append(linha).Append("</span></div>");
            }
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

        private static List<string> EmBrasilia(IEnumerable<DateTime> inicios) => inicios.Select(Relogio).Distinct().Order().ToList();

        private static string Juntar(List<string> nomes, string ultimo)
            => nomes.Count < 2 ? string.Concat(nomes) : string.Join(", ", nomes.SkipLast(1)) + ultimo + nomes[^1];
    }
}
