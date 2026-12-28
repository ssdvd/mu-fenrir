// Só para o ensaio: o comando /espia mostra no chat os atributos do personagem e os efeitos ligados, como o servidor os vê.
// "/espia gastar <por cento>" deixa a vida e a mana nessa parte do máximo (na entrada no jogo o servidor enche a mana).
// "/espia drop <monstro> <vezes>" repete o sorteio de itens daquele monstro e conta em quantos caiu algum item.
// "/espia evento <tipo> <nível>" entra no evento sem ingresso, com os tempos no mínimo (30 s de entrada, 30 s de contagem e 30 s de jogo).
// "/espia morrer" mata o próprio personagem na hora.
// "/espia grupo <personagem>" põe os dois no mesmo grupo, e "/espia arcanjo" espera o Blood Castle começar e devolve a arma.
namespace Fenrir.Espia;

using System.ComponentModel.DataAnnotations;
using System.Globalization;
using System.Runtime.InteropServices;
using MUnique.OpenMU.AttributeSystem;
using MUnique.OpenMU.DataModel.Configuration;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.Attributes;
using MUnique.OpenMU.GameLogic.MiniGames;
using MUnique.OpenMU.GameLogic.PlayerActions.MiniGames;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands;
using MUnique.OpenMU.PlugIns;

[PlugIn]
[Display(Name = "Espia do ensaio", Description = "Só existe no servidor de teste.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-455350494131")]
public class Espia : IChatCommandPlugIn
{
    private static readonly Dictionary<string, AttributeDefinition> Atributos = new()
    {
        ["xp"] = Stats.ExperienceRate, ["mestre"] = Stats.MasterExperienceRate, ["amais"] = Stats.BonusExperienceRate,
        ["nivel"] = Stats.Level, ["nivelmestre"] = Stats.MasterLevel, ["total"] = Stats.TotalLevel,
        ["vida"] = Stats.CurrentHealth, ["vidamax"] = Stats.MaximumHealth, ["recvida"] = Stats.HealthRecoveryMultiplier,
        ["mana"] = Stats.CurrentMana, ["manamax"] = Stats.MaximumMana, ["recmana"] = Stats.ManaRecoveryMultiplier,
        ["segura"] = Stats.IsInSafezone, ["ag"] = Stats.MaximumAbility, ["sd"] = Stats.MaximumShield,
        ["ataque"] = Stats.AttackSpeed, ["magico"] = Stats.MagicSpeed, ["defesa"] = Stats.DefenseBase, ["defesafinal"] = Stats.DefenseFinal,
        ["fismin"] = Stats.MinimumPhysBaseDmg, ["fismax"] = Stats.MaximumPhysBaseDmg,
        ["magmin"] = Stats.MinimumWizBaseDmg, ["magmax"] = Stats.MaximumWizBaseDmg,
        ["critico"] = Stats.CriticalDamageChance, ["excelente"] = Stats.ExcellentDamageChance,
    };

    private static readonly SemaphoreSlim Vez = new(1, 1);

    public string Key => "/espia";

    public CharacterStatus MinCharacterStatusRequirement => CharacterStatus.Normal;

    public async ValueTask HandleCommandAsync(Player player, string command)
    {
        var partes = command.Split(' ', StringSplitOptions.RemoveEmptyEntries);
        if (partes is [_, "drop", var numero, var vezes])
        {
            var monstro = player.GameContext.Configuration.Monsters.First(m => m.Number == short.Parse(numero));
            var com = 0;
            for (var i = 0; i < int.Parse(vezes); i++)
            {
                var (itens, _) = await player.GameContext.DropGenerator.GenerateItemDropsAsync(monstro, 0, player).ConfigureAwait(false);
                com += itens.Any() ? 1 : 0;
            }

            await player.ShowBlueMessageAsync($"espia drop {numero} {com} de {vezes}").ConfigureAwait(false);
            return;
        }

        if (partes is [_, "gastar", var porCento])
        {
            player.Attributes![Stats.CurrentHealth] = player.Attributes[Stats.MaximumHealth] * int.Parse(porCento) / 100;
            player.Attributes[Stats.CurrentMana] = player.Attributes[Stats.MaximumMana] * int.Parse(porCento) / 100;
            return;
        }

        if (partes is [_, "morrer"])
        {
            await player.KillInstantlyAsync().ConfigureAwait(false);
            return;
        }

        if (partes is [_, "evento", var tipo, var nivel])
        {
            var definicao = player.GameContext.Configuration.MiniGameDefinitions.First(d => d.Type == Enum.Parse<MiniGameType>(tipo) && d.GameLevel == int.Parse(nivel));
            MiniGameContext jogo;
            await Vez.WaitAsync().ConfigureAwait(false);
            try
            {
                // Na hora da agenda já há um evento aberto, com os tempos normais: ele sai, senão o teste cairia nele.
                if (definicao.EnterDuration != TimeSpan.Zero && player.GameContext.MiniGames.TryGetRunningMiniGame(definicao, null) is { } daAgenda)
                {
                    await daAgenda.DisposeAsync().ConfigureAwait(false);
                }

                definicao.EnterDuration = definicao.GameDuration = TimeSpan.Zero;
                jogo = await player.GameContext.MiniGames.GetOrCreateAsync(definicao, player).ConfigureAwait(false);
            }
            finally
            {
                Vez.Release();
            }

            var resultado = await jogo.TryEnterAsync(player).ConfigureAwait(false);
            if (resultado == EnterResult.Success)
            {
                await player.WarpToAsync(definicao.Entrance!).ConfigureAwait(false);
            }

            await player.ShowBlueMessageAsync($"espia evento {resultado}").ConfigureAwait(false);
            return;
        }

        if (partes is [_, "grupo", var nome])
        {
            var outro = player.GameContext.GetPlayerByCharacterName(nome)!;
            var grupo = player.GameContext.PartyManager.CreateParty();
            await grupo.AddAsync(player).ConfigureAwait(false);
            await grupo.AddAsync(outro).ConfigureAwait(false);
            return;
        }

        if (partes is [_, "arcanjo"] && player.CurrentMiniGame is BloodCastleContext castelo)
        {
            for (var i = 0; i < 90 && !castelo.IsEventRunning; i++)
            {
                await Task.Delay(1000).ConfigureAwait(false);
            }

            await player.ShowBlueMessageAsync($"espia arcanjo {castelo.State}").ConfigureAwait(false);
            var arma = player.PersistenceContext.CreateNew<Item>();
            arma.Definition = player.GameContext.Configuration.Items.First(i => i is { Group: 13, Number: 19 });
            arma.Durability = 1;
            await player.Inventory!.AddItemAsync(arma).ConfigureAwait(false);
            await castelo.TalkToNpcArchangelAsync(player).ConfigureAwait(false);
            return;
        }

        // Em pedaços, porque a mensagem do chat tem tamanho máximo.
        foreach (var grupo in Atributos.Select(a => $"{a.Key}={player.Attributes![a.Value].ToString("0.####", CultureInfo.InvariantCulture)}").Chunk(6))
        {
            await player.ShowBlueMessageAsync("espia " + string.Join(' ', grupo)).ConfigureAwait(false);
        }

        await player.ShowBlueMessageAsync("espia efeitos=" + string.Join(',', player.MagicEffectList.GetActiveEffectsSnapshot().Select(e => e.Id))).ConfigureAwait(false);
    }
}
