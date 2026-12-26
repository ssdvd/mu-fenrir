// VIP da conta: 30 dias por compra, só por Pix no site. Quem guarda é o próprio OpenMU, em AccountAttributeGrant (atributo "Is VIP" com
// validade); a XP a mais é outra concessão igual, que o OpenMU soma sozinho. O site e a equipe (/darvip e o painel) gravam direto no banco (vip.somar, no preparo.sql), e o
// VipDoSite, aqui, passa o prazo novo para quem está no jogo. O item da loja saiu da venda, mas quem o tem guardado ainda pode usar.
// O que muda para o VIP: reset (Reset.cs), horas de MU Helper (HorasDoHelper.cs), baús (Baus.cs e baus.sql), máquina do caos
// (MaquinaDoCaos.cs), joias (Joias.cs), drop (ItemAMais, no Loja.cs), poção automática (PocaoAutomatica.cs), o Odin (SoParaVip.cs), os
// anúncios no mercado (mercado.sql) e os comandos daqui.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.AttributeSystem;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.Attributes;
using MUnique.OpenMU.GameLogic.PlayerActions.ItemConsumeActions;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands.Arguments;
using MUnique.OpenMU.GameLogic.Resets;
using MUnique.OpenMU.Persistence;
using MUnique.OpenMU.PlugIns;
using Npgsql;
using CharacterStatus = MUnique.OpenMU.DataModel.Entities.CharacterStatus;

internal static class Vip
{
    /// <summary>Soma à taxa do personagem, junto com os selos: 0,25 leva os 400x do servidor a 500x.</summary>
    public const float XpAMais = 0.25f;

    public const string Convite = "O VIP de 30 dias é por Pix, na página VIP do site: mufenrironline.com.br";

    private static readonly TimeSpan Brasilia = TimeSpan.FromHours(-3);

    public static bool Ativo(Player player)
        => player.Account?.GetAccountAttributeValue(Stats.IsVip, DateTime.UtcNow) >= 1;

    /// <summary>A equipe usa tudo o que é do VIP.</summary>
    public static bool PodeUsar(Player player)
        => player.SelectedCharacter?.CharacterStatus >= CharacterStatus.GameMaster || Ativo(player);

    /// <summary>
    /// Quando acaba, ou nulo se não é VIP ou se não tem prazo. O OpenMU lê a data do banco como hora local, e gravar uma assim dá erro no
    /// Postgres e impede salvar a conta inteira: daqui ela sai sempre em UTC.
    /// </summary>
    public static DateTime? Ate(Player player)
        => player.Account?.AttributeGrants.Where(g => g.Attribute == Stats.IsVip && g.IsValidAt(DateTime.UtcNow)).Max(g => g.ValidUntil?.ToUniversalTime());

    public static string Data(DateTime utc) => $"{utc + Brasilia:dd/MM/yyyy 'às' HH:mm}";

    /// <summary>Soma o prazo ao que ainda resta. Só muda a memória: quem chama grava.</summary>
    public static void Estender(Player player, TimeSpan prazo)
    {
        var agora = DateTime.UtcNow;
        var fim = (Ate(player) is { } ate && ate > agora ? ate : agora) + prazo;
        Conceder(player, Stats.IsVip, 1, fim);
        Conceder(player, Stats.BonusExperienceRate, XpAMais, fim);
        Aplicar(player);
    }

    /// <summary>
    /// Traz do banco o prazo que o site mudou com a conta em jogo. Uma concessão nova entra como já gravada (Attach): criada pelo caminho
    /// comum, o OpenMU gravaria outra igual, e a XP a mais valeria em dobro.
    /// </summary>
    public static async ValueTask AtualizarAsync(Player player)
    {
        if (player.Account is not { } conta)
        {
            return;
        }

        var mudou = false;
        foreach (var (id, atributo, valor, fim) in await BancoDaLoja.ConcessoesAsync(conta.GetId(), Stats.IsVip.Id, Stats.BonusExperienceRate.Id).ConfigureAwait(false))
        {
            var concessao = conta.AttributeGrants.FirstOrDefault(g => g.GetId() == id);
            if (concessao is null)
            {
                // A lista da conta só aceita a classe do banco, que é interna.
                var tipo = Type.GetType("MUnique.OpenMU.Persistence.EntityFramework.Model.AccountAttributeGrant, MUnique.OpenMU.Persistence.EntityFramework", true)!;
                concessao = (AccountAttributeGrant)Activator.CreateInstance(tipo, true)!;
                tipo.GetProperty("Id")!.SetValue(concessao, id);
                concessao.Attribute = player.GameContext.Configuration.Attributes.First(a => a.Id == atributo);
                concessao.Value = valor;
                concessao.ValidUntil = fim;
                player.PersistenceContext.Attach(concessao);
                conta.AttributeGrants.Add(concessao);
                mudou = true;
            }
            else if (concessao.ValidUntil?.ToUniversalTime() != fim)
            {
                concessao.Value = valor;
                concessao.ValidUntil = fim;
                mudou = true;
            }
        }

        if (mudou)
        {
            Aplicar(player);
        }
    }

    private static void Aplicar(Player player)
    {
        // O OpenMU só aplica as concessões ao entrar no jogo. Sem isto, a XP maior valeria a partir da próxima entrada.
        var ganhos = typeof(Player).GetField("_accountAttributeGrantPowerUps", BindingFlags.Instance | BindingFlags.NonPublic)?.GetValue(player);
        if (player.Attributes is { } atributos)
        {
            ganhos?.GetType().GetMethod("Apply")?.Invoke(ganhos, [player.Account, atributos]);
        }
    }

    // Uma linha por atributo: a que já existe ganha o prazo novo, vencida ou não. As feitas no painel sem prazo ficam como estão.
    private static void Conceder(Player player, AttributeDefinition atributo, float valor, DateTime fim)
    {
        var conta = player.Account!;
        var concessao = conta.AttributeGrants.FirstOrDefault(g => g.Attribute == atributo && g.ValidUntil is not null);
        if (concessao is null)
        {
            concessao = player.PersistenceContext.CreateNew<AccountAttributeGrant>();
            concessao.Attribute = player.GameContext.Configuration.Attributes.First(a => a == atributo);
            conta.AttributeGrants.Add(concessao);
        }

        concessao.Value = valor;
        concessao.ValidUntil = fim;
    }
}

/// <summary>Um comando do OpenMU que passou a ser só do VIP. O original fica desligado por <see cref="ComandosDoFenrir"/>.</summary>
public abstract class ComandoDeVip(IChatCommandPlugIn original, string saida) : IChatCommandPlugIn, IComandoNoLugar
{
    public string Key => original.Key;

    public Type Original => original.GetType();

    public CharacterStatus MinCharacterStatusRequirement => CharacterStatus.Normal;

    public async ValueTask HandleCommandAsync(Player player, string command)
    {
        if (Vip.PodeUsar(player))
        {
            await original.HandleCommandAsync(player, command).ConfigureAwait(false);
            return;
        }

        await player.ShowBlueMessageAsync($"O {this.Key} é só para VIP. {saida}").ConfigureAwait(false);
    }
}

[PlugIn]
[Display(Name = "Limpar PK", Description = "Só VIP: limpa o seu PK de graça, em qualquer lugar.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-564950000001")]
[ChatCommandHelp("/pkclear", typeof(PkClearChatCommandArgs), CharacterStatus.Normal)]
public class PkClearDoVip() : ComandoDeVip(
    new PkClearChatCommandPlugIn { Configuration = new() { ZenCostPerKill = 0 } }, "Fale com o Confessor, nas cidades, para limpar o PK com Zen.");

[PlugIn]
[Display(Name = "Reset de atributos", Description = "Só VIP: devolve os pontos dos atributos para distribuir de novo.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-564950000002")]
[ChatCommandHelp("/resetstats")]
public class ResetStatsDoVip() : ComandoDeVip(new ResetStatsChatCommandPlugIn(), "A loja do jogo tem o Reset de Pontos, que devolve todos.");

[PlugIn]
[Display(Name = "Mensagem para todos", Description = "Só VIP: fala com todos os jogadores do servidor.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-564950000003")]
[ChatCommandHelp("/post")]
public class PostDoVip() : ComandoDeVip(new PostChatCommandPlugIn(), Vip.Convite);

[PlugIn]
[Display(Name = "Mensagem para os servidores", Description = "Só VIP: fala com quem está no Odin e no Thor.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-564950000004")]
[ChatCommandHelp("/world")]
public class WorldDoVip() : ComandoDeVip(new WorldChatChatCommandPlugIn(), Vip.Convite);

/// <summary>Marca um comando nosso que fica no lugar de um do OpenMU com o mesmo nome.</summary>
public interface IComandoNoLugar
{
    Type Original { get; }
}

/// <summary>
/// O OpenMU guarda um comando por nome, e fica com o primeiro que registra: o dele. Desligar o dele no banco não basta, porque o nosso já
/// ficou de fora. Aqui, com o servidor no ar, o dele sai e o nosso entra de novo. Confere sempre, então vale também depois de mexer no painel.
/// </summary>
[PlugIn]
[Display(Name = "Comandos do Fenrir", Description = "Troca os comandos e as joias do OpenMU pelos nossos.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-564950000005")]
public class ComandosDoFenrir : IPeriodicTaskPlugIn
{
    private static readonly Lock Vez = new();

    // As joias (Joias.cs) têm o mesmo problema, e a interface delas é interna do OpenMU: aqui se olha pelo tipo.
    private static readonly (Type Nossa, Type Original)[] Trocadas =
    [
        (typeof(JoiaDaAlma), typeof(SoulJewelConsumeHandlerPlugIn)), (typeof(JoiaDaVida), typeof(LifeJewelConsumeHandlerPlugIn)),
        (typeof(JoiaDaHarmonia), typeof(HarmonyJewelConsumeHandlerPlugIn)),
    ];

    public ValueTask ExecuteTaskAsync(GameContext gameContext)
    {
        // Os dois servidores chamam juntos e dividem o mesmo registro de plugins.
        lock (Vez)
        {
            var plugins = gameContext.PlugInManager;
            foreach (var nosso in plugins.GetActivePlugInsOf<IChatCommandPlugIn>().OfType<IComandoNoLugar>().ToList())
            {
                if (!ReferenceEquals(plugins.GetStrategy<IChatCommandPlugIn>(((IChatCommandPlugIn)nosso).Key), nosso))
                {
                    plugins.DeactivatePlugIn(nosso.Original);
                    plugins.DeactivatePlugIn(nosso.GetType());
                    plugins.ActivatePlugIn(nosso.GetType());
                }
            }

            foreach (var (nossa, original) in Trocadas)
            {
                if (plugins.IsPlugInActive(nossa) && plugins.IsPlugInActive(original))
                {
                    plugins.DeactivatePlugIn(original);
                    plugins.DeactivatePlugIn(nossa);
                    plugins.ActivatePlugIn(nossa);
                }
            }
        }

        return ValueTask.CompletedTask;
    }

    public void ForceStart()
    {
        // Roda sozinho.
    }
}

/// <summary>O VIP pago no site ou dado pela equipe vale na hora para quem está no jogo, nos dois servidores e no /offlevel, sem sair e entrar de novo.</summary>
[PlugIn]
[Display(Name = "VIP do site", Description = "Aplica o VIP comprado no site, ou dado pela equipe, a quem já está no jogo.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-564950000020")]
public class VipDoSite : IPeriodicTaskPlugIn
{
    private static readonly TimeSpan Intervalo = TimeSpan.FromSeconds(5);
    private readonly ConditionalWeakTable<Player, StrongBox<DateTime>> _vistos = new();
    private readonly ConditionalWeakTable<GameContext, StrongBox<DateTime>> _proximas = new();

    public async ValueTask ExecuteTaskAsync(GameContext gameContext)
    {
        // O OpenMU chama a cada segundo, uma vez por servidor.
        var proxima = this._proximas.GetValue(gameContext, _ => new());
        if (DateTime.UtcNow < proxima.Value)
        {
            return;
        }

        proxima.Value = DateTime.UtcNow + Intervalo;
        Dictionary<Guid, DateTime> mudaram;
        try
        {
            mudaram = await BancoDaLoja.VipsMudadosAsync().ConfigureAwait(false);
        }
        catch (NpgsqlException)
        {
            return; // o banco voltando de um reinício: a próxima volta tenta de novo
        }

        if (mudaram.Count == 0)
        {
            return;
        }

        foreach (var player in await gameContext.GetPlayersAsync().ConfigureAwait(false))
        {
            if (player.Account is not { } conta || !mudaram.TryGetValue(conta.GetId(), out var quando)
                || this._vistos.TryGetValue(player, out var visto) && visto.Value >= quando)
            {
                continue;
            }

            try
            {
                var antes = Vip.Ate(player);
                await Vip.AtualizarAsync(player).ConfigureAwait(false);
                this._vistos.AddOrUpdate(player, new(quando));
                if (Vip.Ate(player) is { } ate && (antes is null || ate > antes))
                {
                    player.Logger.LogInformation("VIP novo: {Conta} é VIP até {Ate:u}.", conta.LoginName, ate);
                    await player.ShowBlueMessageAsync($"VIP ativado! Sua conta é VIP até {Vip.Data(ate)}. Digite /vip para conferir.").ConfigureAwait(false);
                }
            }
            catch (Exception e)
            {
                player.Logger.LogWarning(e, "VIP do site: falha ao atualizar um jogador.");
            }
        }
    }

    public void ForceStart()
    {
        // Roda sozinho.
    }
}

public class VipArgs : ArgumentsBase;

[PlugIn]
[Display(Name = "Comando /vip", Description = "Mostra até quando vai o seu VIP e quanto resta de MU Helper hoje.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-564950000006")]
[ChatCommandHelp("/vip", typeof(VipArgs), CharacterStatus.Normal)]
public class ComandoVip : IChatCommandPlugIn
{
    public string Key => "/vip";

    public CharacterStatus MinCharacterStatusRequirement => CharacterStatus.Normal;

    public async ValueTask HandleCommandAsync(Player player, string command)
    {
        await player.ShowBlueMessageAsync(!Vip.Ativo(player) ? $"Sua conta não é VIP. {Vip.Convite}"
            : Vip.Ate(player) is { } ate ? $"Sua conta é VIP até {Vip.Data(ate)}." : "Sua conta é VIP, sem prazo.").ConfigureAwait(false);
        await player.ShowBlueMessageAsync(await HorasDoHelper.RestaAsync(player).ConfigureAwait(false)).ConfigureAwait(false);
    }
}
