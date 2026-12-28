// Janela com todos os atributos do personagem: o comando /atributos e o botão "Ver tudo" da janela C. Os números são os que o servidor usa nos
// golpes, com itens, árvore master e efeitos já somados; o cliente só mostra a tela pronta (JanelaPronta.cs). De onde sai cada conta está em
// docs/design/atributos/PLANO.md.
// O botão da janela C não tem mensagem própria: ele manda "/add str 65535", que a tela de somar pontos nunca manda, porque ela para em 32.767
// (launcher/gerar-pacote.py). Por isso o /add do OpenMU dá lugar ao daqui, que repassa todo o resto ao original.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Text;
using MUnique.OpenMU.AttributeSystem;
using MUnique.OpenMU.DataModel.Configuration;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.Attributes;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands.Arguments;
using MUnique.OpenMU.PlugIns;
using CharacterStatus = MUnique.OpenMU.DataModel.Entities.CharacterStatus;

public class AtributosArgs : ArgumentsBase;

[PlugIn]
[Display(Name = "Janela de atributos", Description = "Mostra todos os atributos do personagem: ataque, defesa, chances, resistências e ganhos.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-415452494201")]
[ChatCommandHelp("/atributos", typeof(AtributosArgs), CharacterStatus.Normal)]
public class ComandoAtributos : IChatCommandPlugIn
{
    public string Key => "/atributos";

    public CharacterStatus MinCharacterStatusRequirement => CharacterStatus.Normal;

    public ValueTask HandleCommandAsync(Player player, string command) => Atributos.MostrarAsync(player);
}

[PlugIn]
[Display(Name = "Somar pontos", Description = "Coloca pontos em um atributo. O botão da janela de atributos também passa por aqui.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-415452494202")]
[ChatCommandHelp("/add", typeof(AddStatChatCommandPlugIn.Arguments), CharacterStatus.Normal)]
public class SomarPontos : IChatCommandPlugIn, IComandoNoLugar
{
    private const string PedidoDoBotao = "/add str 65535";
    private readonly AddStatChatCommandPlugIn _original = new();

    public string Key => this._original.Key;

    public Type Original => typeof(AddStatChatCommandPlugIn);

    public CharacterStatus MinCharacterStatusRequirement => CharacterStatus.Normal;

    public ValueTask HandleCommandAsync(Player player, string command)
        => command == PedidoDoBotao ? Atributos.MostrarAsync(player) : this._original.HandleCommandAsync(player, command);
}

internal static class Atributos
{
    private const int Teto = 32767; // a trava por atributo do servidor

    // De cada 100 mortes, 30 deixam item (preparo.sql); o VIP faz mais um sorteio em cada três, e os selos somam por fora (ItemAMais, no Loja.cs).
    private const double DropNormal = 30;

    private static readonly CultureInfo Brasil = CultureInfo.GetCultureInfo("pt-BR");

    // Escrito aqui, e não tirado do pt-BR: sem a tabela de idiomas na imagem, o ponto e a vírgula sairiam trocados.
    private static readonly NumberFormatInfo Numeros = new() { NumberGroupSeparator = ".", NumberDecimalSeparator = "," };

    private static readonly (string Nome, string Curto, AttributeDefinition Seu, AttributeDefinition Total)[] Base =
    [
        ("Força", "Força", Stats.BaseStrength, Stats.TotalStrength), ("Agilidade", "Agil.", Stats.BaseAgility, Stats.TotalAgility),
        ("Vitalidade", "Vital.", Stats.BaseVitality, Stats.TotalVitality), ("Energia", "Ener.", Stats.BaseEnergy, Stats.TotalEnergy),
        ("Comando", "Com.", Stats.BaseLeadership, Stats.TotalLeadership),
    ];

    private static readonly (string Nome, AttributeDefinition Atributo)[] Elementos =
    [
        ("Gelo", Stats.IceResistance), ("Fogo", Stats.FireResistance), ("Água", Stats.WaterResistance), ("Terra", Stats.EarthResistance),
        ("Vento", Stats.WindResistance), ("Veneno", Stats.PoisonResistance), ("Raio", Stats.LightningResistance),
    ];

    public static ValueTask MostrarAsync(Player player)
        => player.SelectedCharacter is null || player.Attributes is null ? ValueTask.CompletedTask
            : JanelaPronta.MostrarAsync(player, "Atributos", ("Barra cheia: 32.767, o máximo", "<span class=\"azul\">Azul</span>: com efeito ativo"), () => Tela(player));

    private static string Tela(Player player)
    {
        var a = player.Attributes!;
        var classe = player.SelectedCharacter!.CharacterClass!;
        var mexidos = MexidosPorEfeito(player, classe);
        bool Azul(params AttributeDefinition[] alvos) => alvos.Any(alvo => mexidos.Contains(alvo.Id));

        // As famílias do OpenMU: 0 a 3 magos, 12 e 13 gladiadores, 20 a 23 invocadoras.
        var (mago, gladiador, invocadora) = (classe.Number <= 3, classe.Number is 12 or 13, classe.Number is >= 20 and <= 23);
        var ataque = new List<Linha>();
        if (!mago && !invocadora)
        {
            var vezes = a[Stats.HasDoubleWield] > 0 ? 2 : 1;
            float Fisico(AttributeDefinition arma, AttributeDefinition furia) => ((a[arma] + a[furia]) * vezes) + a[Stats.GreaterDamageBonus];
            ataque.Add(new("Dano físico", Faixa(Fisico(Stats.MinimumPhysBaseDmg, Stats.BerserkerMinPhysDmgBonus), Fisico(Stats.MaximumPhysBaseDmg, Stats.BerserkerMaxPhysDmgBonus)), Azul(Stats.MinimumPhysBaseDmg, Stats.MaximumPhysBaseDmg, Stats.BerserkerMinPhysDmgBonus, Stats.BerserkerMaxPhysDmgBonus, Stats.GreaterDamageBonus),
                "O menor e o maior dano de um golpe comum, antes da defesa do alvo. As habilidades somam o dano delas.", "Força, agilidade, arma, opções dos itens e efeitos ativos."));
        }

        if (mago || invocadora || gladiador)
        {
            float Magico(AttributeDefinition dano) => (a[dano] * a[Stats.WizardryAttackDamageIncrease]) + a[Stats.GreaterDamageBonus];
            ataque.Add(new("Dano mágico", Faixa(Magico(Stats.MinimumWizBaseDmg), Magico(Stats.MaximumWizBaseDmg)), Azul(Stats.MinimumWizBaseDmg, Stats.MaximumWizBaseDmg, Stats.WizardryAttackDamageIncrease, Stats.GreaterDamageBonus),
                "O menor e o maior dano das magias, antes da defesa do alvo. Cada magia soma o dano dela.", "Energia, cajado, opções dos itens e efeitos ativos."));
        }

        if (invocadora)
        {
            float Maldito(AttributeDefinition dano) => (a[dano] * a[Stats.CurseAttackDamageIncrease]) + a[Stats.GreaterDamageBonus];
            ataque.Add(new("Dano de maldição", Faixa(Maldito(Stats.MinimumCurseBaseDmg), Maldito(Stats.MaximumCurseBaseDmg)), Azul(Stats.MinimumCurseBaseDmg, Stats.MaximumCurseBaseDmg, Stats.CurseAttackDamageIncrease, Stats.GreaterDamageBonus),
                "O menor e o maior dano das maldições, antes da defesa do alvo.", "Energia, livro, opções dos itens e efeitos ativos."));
        }

        var velocidade = mago || invocadora ? Stats.MagicSpeed : Stats.AttackSpeed;
        ataque.AddRange(
        [
            new("Acerto em monstros", Numero(a[Stats.AttackRatePvm]), Azul(Stats.AttackRatePvm), "Quanto maior que a esquiva do monstro, menos golpes erram.", "Nível, agilidade, força e opções dos itens."),
            new("Acerto em jogadores", Numero(a[Stats.AttackRatePvp]), Azul(Stats.AttackRatePvp), "O mesmo, contra outros jogadores.", "Nível, agilidade e opções dos itens."),
            new("Velocidade de ataque", velocidade.MaximumValue is { } maximo ? $"{Numero(a[velocidade])} de {Numero(maximo)}" : Numero(a[velocidade]), Azul(velocidade),
                "Quantos golpes cabem no mesmo tempo. Passar do máximo não acelera mais.", "Agilidade, arma, luvas, anéis e efeitos ativos."),
            new("Chance de crítico", Chance(a[Stats.CriticalDamageChance]), Azul(Stats.CriticalDamageChance), "Chance de o golpe sair com o dano máximo.", "Sorte nos itens, harmonia, árvore master e efeitos ativos."),
            new("Chance de excelente", Chance(a[Stats.ExcellentDamageChance]), Azul(Stats.ExcellentDamageChance), "Chance de o golpe sair com o dano máximo e mais 20%.", "Arma e pendente excelentes, árvore master e efeitos ativos."),
            new("Chance de dano dobrado", Chance(a[Stats.DoubleDamageChance]), Azul(Stats.DoubleDamageChance), "Chance de o dano final dobrar.", "Opções de conjunto antigo, soquetes e árvore master."),
            new("Chance de ignorar defesa", Chance(a[Stats.DefenseIgnoreChance]), Azul(Stats.DefenseIgnoreChance), "Chance de o golpe não perder nada para a defesa do alvo.", "Asas de nível 3, harmonia e opções de conjunto."),
        ]);
        if (a[Stats.IsSkillComboAvailable] > 0)
        {
            ataque.Add(new("Bônus do combo", $"+{Numero(a[Stats.ComboBonus])}", Azul(Stats.ComboBonus), "Dano somado quando três habilidades seguidas fecham um combo.", "Força, agilidade e energia."));
        }

        Linha[] defesa =
        [
            new("Defesa", Numero(Math.Max(0, (a[Stats.DefensePvm] + a[Stats.GreaterDefenseBonus]) * a[Stats.DefenseDecrement])),
                Azul(Stats.DefensePvm, Stats.GreaterDefenseBonus, Stats.DefenseDecrement), "Quanto é tirado de cada golpe que você recebe. A janela C mostra o dobro, e o jogo usa a metade.", "Agilidade, set, escudo, asas e efeitos ativos."),
            new("Esquiva de monstros", Numero(a[Stats.DefenseRatePvm]), Azul(Stats.DefenseRatePvm), "Quanto maior que o acerto do monstro, mais golpes dele erram.", "Agilidade, escudo e opções dos itens."),
            new("Esquiva de jogadores", Numero(a[Stats.DefenseRatePvp]), Azul(Stats.DefenseRatePvp), "O mesmo, contra outros jogadores.", "Nível, agilidade e opções dos itens."),
            new("Redução de dano", Porcento(100 * (1 - ((1 - a[Stats.ArmorDamageDecrease]) * a[Stats.DamageReceiveDecrement]))), Azul(Stats.ArmorDamageDecrease, Stats.DamageReceiveDecrement),
                "Quanto do dano recebido é cortado depois da sua defesa.", "Asas, opção excelente do set, mascote e efeitos ativos."),
            new("Reflexão de dano", Porcento(100 * a[Stats.DamageReflection]), Azul(Stats.DamageReflection), "Quanto do dano recebido volta para quem bateu.", "Opção excelente do set, asas e efeitos ativos."),
        ];

        Linha[] recuperacao = [Recuperar("Vida", Stats.HealthRegeneration), Recuperar("Mana", Stats.ManaRegeneration)];
        var mestre = classe.IsMasterClass && a[Stats.Level] >= player.GameContext.Configuration.MaximumLevel;
        var experiencia = mestre ? Stats.MasterExperienceRate : Stats.ExperienceRate;
        var novato = player.GameContext.PlugInManager.GetActivePlugInsOf<IExperienceCalculationPlugIn>().OfType<BonusDeNovato>().FirstOrDefault()?.VezesAgora(player) ?? 1;
        var (vip, selo) = (Vip.Ativo(player), EfeitosDaLoja.ItemAMais(player));
        Linha[] ganhos =
        [
            new("Experiência", Numero((mestre ? player.GameContext.MasterExperienceRate : player.GameContext.ExperienceRate) * (a[experiencia] + a[Stats.BonusExperienceRate]) * novato) + "x",
                vip || novato > 1 || Azul(experiencia, Stats.BonusExperienceRate), "Por quanto a experiência de cada monstro é multiplicada.", "Taxa do servidor, VIP, selos, mascotes, eventos e bônus de novato."),
            new("Drop de itens", Porcento(DropNormal * (1 + (vip ? 1 / 3d : 0) + (selo / 100d))), vip || selo > 0, "Em quantas de cada 100 mortes, em média, cai um item.", "VIP e selos da loja."),
            new("Zen", $"+{Porcento(Math.Max(0, 100 * (a[Stats.MoneyAmountRate] - 1)))}", Azul(Stats.MoneyAmountRate), "Quanto Zen a mais você recebe dos monstros.", "Opção excelente do set e dos anéis, e mascotes."),
        ];

        Linha Recuperar(string nome, Stats.Regeneration r)
            => new(nome, Math.Max(0, (a[r.MaximumAttribute] * a[r.RegenerationMultiplier]) + a[r.AbsoluteAttribute]) is >= 1 and var volta ? $"+{Numero(volta)} a cada {r.Interval.TotalSeconds:0} s" : "0", Azul(r.MaximumAttribute, r.RegenerationMultiplier, r.AbsoluteAttribute),
                $"Quanto de {nome.ToLowerInvariant()} volta sozinho, sem poção.", "Set, asas, árvore master, selos e descansar sentado.");

        var resets = (int)a[Stats.Resets];
        var tela = new StringBuilder();
        tela.Append("<div class=\"quem\"><span class=\"sharp-text sharp-centre t-quem\">").Append(classe.Name.GetTranslation(Brasil)).Append(", nível ").Append(Numero(a[Stats.TotalLevel]))
            .Append(resets == 0 ? string.Empty : resets == 1 ? ", 1 reset" : $", {resets} resets").Append("</span></div>");
        EscreverBase(tela, a, classe);

        // Na metade de baixo a ficha cresce para cima, para não sair da tela: as cinco primeiras linhas descem.
        Grupo(tela, "Ataque", ataque, 5);
        Grupo(tela, "Defesa", defesa);
        EscreverResistencias(tela, a, Azul);
        Grupo(tela, "Recuperação", recuperacao);
        Grupo(tela, "Ganhos", ganhos);
        return tela.ToString();
    }

    /// <summary>
    /// Os atributos em que algum efeito ativo mexe. O efeito quase sempre soma em um atributo intermediário (Expandir Vida, por exemplo, tem um
    /// só dela), então segue as contas do próprio OpenMU até onde elas chegam.
    /// </summary>
    private static HashSet<Guid> MexidosPorEfeito(Player player, CharacterClass classe)
    {
        var mexidos = player.MagicEffectList.GetActiveEffectsSnapshot().SelectMany(e => e.PowerUpElements).Select(p => p.Target.Id).ToHashSet();
        if (mexidos.Count == 0)
        {
            return mexidos;
        }

        var contas = classe.AttributeCombinations.Concat(player.GameContext.Configuration.GlobalAttributeCombinations).ToList();
        bool Mexido(AttributeDefinition? atributo) => atributo is not null && mexidos.Contains(atributo.Id);
        while (contas.Where(c => c.TargetAttribute is not null && !Mexido(c.TargetAttribute) && (Mexido(c.InputAttribute) || Mexido(c.OperandAttribute))).Select(c => c.TargetAttribute!.Id).ToList() is { Count: > 0 } novos)
        {
            mexidos.UnionWith(novos);
        }

        return mexidos;
    }

    private static void EscreverBase(StringBuilder tela, IAttributeSystem a, CharacterClass classe)
    {
        // Comando só existe no Lorde das Trevas.
        var dele = Base.Where(b => classe.StatAttributes.Any(s => s.Attribute == b.Seu)).ToList();
        tela.Append("<div class=\"base\">");
        foreach (var par in dele.Chunk(2))
        {
            tela.Append("<div class=\"par\">");
            foreach (var (nome, curto, seu, total) in par)
            {
                var (pontos, mais) = ((int)a[seu], (int)a[total] - (int)a[seu]); // com o bônus ao lado, o nome inteiro não cabe
                tela.Append("<div class=\"at\"><span class=\"sharp-text t-at\">").Append(mais > 0 ? curto : nome).Append("</span><span class=\"sharp-text sharp-right t-pontos\">").Append(Numero(pontos));
                if (mais > 0)
                {
                    tela.Append("&nbsp;<span class=\"azul\">+").Append(Numero(mais)).Append("</span>");
                }

                tela.Append("</span><div class=\"barra\"><div style=\"width: ").Append(Math.Clamp(100d * pontos / Teto, 0, 100).ToString("0.#", CultureInfo.InvariantCulture)).Append("%;\"></div></div></div>");
            }

            tela.Append("</div>");
        }

        tela.Append("</div>");
    }

    private static void EscreverResistencias(StringBuilder tela, IAttributeSystem a, Func<AttributeDefinition[], bool> azul)
    {
        JanelaPronta.Assunto(tela, "Resistências");
        tela.Append("<div class=\"res\">");
        foreach (var (nome, atributo) in Elementos)
        {
            // O efeito pega com chance de 1 em r + 1, e 255 é imune (AttackableExtensions e SkillExtensions, no OpenMU).
            var r = Math.Max(0, a[atributo]);
            var valor = r >= 255 ? 100 : (int)(100 * r / (r + 1));
            tela.Append("<div class=\"el").Append(valor == 0 ? " zero" : azul([atributo]) ? " sobe" : string.Empty).Append("\"><span class=\"sharp-text sharp-centre t-el\">").Append(nome)
                .Append("</span><span class=\"sharp-text sharp-centre t-ev\">").Append(valor).Append("%</span></div>");
        }

        JanelaPronta.Ficha(tela, "Resistências", true, ("O que é", "Chance de o golpe não deixar o efeito do elemento em você, como o gelo que prende e o veneno. O dano não muda."), ("De onde vem", "Anéis e pendentes de cada elemento."));
        tela.Append("</div>");
    }

    private static void Grupo(StringBuilder tela, string titulo, IEnumerable<Linha> linhas, int paraBaixo = 0)
    {
        JanelaPronta.Assunto(tela, titulo);
        // Zero nunca fica azul: quem não recupera vida, por exemplo, segue em 0 com um efeito que aumenta a vida máxima.
        foreach (var (l, i) in linhas.Select((l, i) => (l, i)))
        {
            tela.Append("<div class=\"li").Append(l.Azul && l.Valor is not ("0" or "0%" or "+0%") ? " sobe" : string.Empty).Append("\"><div class=\"marca\"></div><span class=\"sharp-text t-li\">").Append(l.Nome)
                .Append("</span><span class=\"sharp-text sharp-right t-valor-li\">").Append(l.Valor).Append("</span>");
            JanelaPronta.Ficha(tela, l.Nome, i >= paraBaixo, ("O que é", l.OQueE), ("De onde vem", l.DeOnde));
            tela.Append("</div>");
        }
    }

    private static string Numero(double n) => Math.Floor(n + 0.001).ToString("N0", Numeros);

    private static string Faixa(double menor, double maior) => $"{Numero(menor)} a {Numero(Math.Max(menor, maior))}";

    private static string Porcento(double n) => $"{Math.Round(n, 1).ToString("0.#", Numeros)}%";

    /// <summary>Acima de 100% não muda mais nada.</summary>
    private static string Chance(double n) => Porcento(Math.Clamp(100 * n, 0, 100));

    private sealed record Linha(string Nome, string Valor, bool Azul, string OQueE, string DeOnde);
}
