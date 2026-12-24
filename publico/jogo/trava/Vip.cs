// VIP da conta: 30 dias por item da loja. Quem guarda é o próprio OpenMU, em AccountAttributeGrant (atributo "Is VIP" com validade), na
// mesma gravação em que o item da loja some. O bônus da máquina do caos é outra concessão igual, que o OpenMU soma sozinho na chance.
// O que muda para o VIP: reset (Reset.cs), horas de MU Helper (HorasDoHelper.cs), baús (Baus.cs e baus.sql) e os comandos daqui.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Reflection;
using System.Runtime.InteropServices;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.AttributeSystem;
using MUnique.OpenMU.DataModel.Configuration.ItemCrafting;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.Attributes;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands.Arguments;
using MUnique.OpenMU.GameLogic.Resets;
using MUnique.OpenMU.GameLogic.Views.NPC;
using MUnique.OpenMU.GameServer;
using MUnique.OpenMU.GameServer.RemoteView;
using MUnique.OpenMU.GameServer.RemoteView.NPC;
using MUnique.OpenMU.Network.PlugIns;
using MUnique.OpenMU.PlugIns;
using CharacterStatus = MUnique.OpenMU.DataModel.Entities.CharacterStatus;

internal static class Vip
{
    /// <summary>Pontos a mais na chance da máquina do caos. A chance do jogador normal fica no banco (preparo.sql).</summary>
    public const int PontosDeCriacao = 15;

    public const string Convite = "O VIP de 30 dias está na loja do jogo (tecla X).";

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
        Conceder(player, Stats.CraftingBonusPercentage, PontosDeCriacao, fim);

        // O OpenMU só aplica as concessões ao entrar no jogo. Sem isto, a chance maior valeria a partir da próxima entrada.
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
public class ResetStatsDoVip() : ComandoDeVip(new ResetStatsChatCommandPlugIn(), "A loja do jogo tem as frutas que devolvem pontos.");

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
[Display(Name = "Comandos do Fenrir", Description = "Troca os comandos do OpenMU pelos nossos de mesmo nome.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-564950000005")]
public class ComandosDoFenrir : IPeriodicTaskPlugIn
{
    private static readonly Lock Vez = new();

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
        }

        return ValueTask.CompletedTask;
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

/// <summary>
/// A janela da máquina do caos calcula a chance no cliente, sem o VIP. Aqui a chance que vale, a do servidor, vai também no chat, quando muda.
/// </summary>
[PlugIn]
[Display(Name = "Chance da máquina do caos", Description = "Diz no chat a chance real da combinação, com o bônus do VIP.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-564950000007")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class ChanceDaMaquina(RemotePlayer player) : IShowItemCraftingPreviewPlugIn
{
    private readonly ShowItemCraftingPreviewExtendedPlugIn _original = new(player);

    private (int Combinacao, byte Chance) _ultima;

    public async ValueTask ShowCraftingPreviewAsync(ItemCrafting? crafting, byte successRate, int price)
    {
        await this._original.ShowCraftingPreviewAsync(crafting, successRate, price).ConfigureAwait(false);
        var agora = (crafting?.Number ?? 0, successRate);
        if (agora == this._ultima)
        {
            return;
        }

        this._ultima = agora;
        if (crafting is not null && successRate is > 0 and < 100 && Vip.Ativo(player))
        {
            await player.ShowBlueMessageAsync($"Chance com o VIP: {successRate}%.").ConfigureAwait(false);
        }
    }
}
