// Loja do jogo (tecla X). O OpenMU só entrega o que cabe no inventário e não tem prazo; aqui entram os selos, pergaminhos, frutas,
// bilhetes, poções de elite, o VIP comprado antes de ir para o site, as Fenrir Coins enviadas e a troca por Pontos Goblin. Nomes, preços e descrições ficam em launcher/textos/loja.json: se um
// efeito mudar aqui, mude o texto lá.
namespace Fenrir.Trava;

using System.Buffers.Binary;
using System.ComponentModel;
using System.ComponentModel.DataAnnotations;
using System.Runtime.InteropServices;
using System.Text;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.AttributeSystem;
using MUnique.OpenMU.DataModel;
using MUnique.OpenMU.DataModel.Configuration;
using MUnique.OpenMU.DataModel.Configuration.Items;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.Attributes;
using MUnique.OpenMU.GameLogic.CashShop;
using MUnique.OpenMU.GameLogic.NPC;
using MUnique.OpenMU.GameLogic.PlayerActions.CashShop;
using MUnique.OpenMU.GameLogic.PlayerActions.ItemConsumeActions;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.GameLogic.Views.CashShop;
using MUnique.OpenMU.GameLogic.Views.Character;
using MUnique.OpenMU.GameLogic.Views.Inventory;
using MUnique.OpenMU.GameServer;
using MUnique.OpenMU.GameServer.MessageHandler;
using MUnique.OpenMU.GameServer.RemoteView;
using MUnique.OpenMU.GameServer.RemoteView.CashShop;
using MUnique.OpenMU.Network;
using MUnique.OpenMU.Network.Packets.ServerToClient;
using MUnique.OpenMU.Network.PlugIns;
using MUnique.OpenMU.Persistence;
using MUnique.OpenMU.PlugIns;
using Npgsql;
using CashShopBuyResult = MUnique.OpenMU.GameLogic.Views.CashShop.CashShopBuyResult;
using CashShopGiftResult = MUnique.OpenMU.GameLogic.Views.CashShop.CashShopGiftResult;
using CashShopStorageItem = MUnique.OpenMU.DataModel.Entities.CashShopStorageItem;

/// <summary>Os efeitos com prazo. Contam em dias corridos e ficam no banco, então sobrevivem a sair do jogo e a reiniciar o servidor.</summary>
internal static class EfeitosDaLoja
{
    // O relógio do OpenMU conta em milissegundos num int, que estoura em 24,8 dias. Quem ficar mais que isto sem sair refaz ao entrar.
    private static readonly TimeSpan MaiorRelogio = TimeSpan.FromDays(20);

    // Ira, Magia, Defesa, Vida e Mana: o valor fixo segura quem está começando, e a parte em porcentagem, quem tem muitos resets. Ela
    // multiplica também o que os outros buffs dão, então fica baixa de propósito: com o Demônio, o ataque vai de 1,40 para 1,44 vez.
    private const float Porcento = 1.03f;

    public sealed record Efeito(byte Numero, int Familia, int ItemAMais, params (AttributeDefinition Atributo, Func<Player, float> Valor, AggregateType Conta)[] Ganhos);

    /// <summary>Por item (grupo, número). O número do efeito é o do ícone no cliente. Dois da mesma família (acima de 0) não somam.</summary>
    public static readonly IReadOnlyDictionary<(byte Grupo, short Item), Efeito> Todos = new Dictionary<(byte, short), Efeito>
    {
        [(13, 43)] = new(40, 1, 0, Fixo(Stats.ExperienceRate, 0.5f)),
        [(13, 44)] = new(41, 1, 50, Fixo(Stats.ExperienceRate, 1f)),
        [(13, 62)] = new(87, 2, 0, Fixo(Stats.ExperienceRate, 0.5f), Fixo(Stats.HealthRecoveryMultiplier, 0.05f)),
        [(13, 63)] = new(88, 2, 50, Fixo(Stats.ManaRecoveryMultiplier, 0.05f)),
        [(13, 93)] = new(101, 3, 0, Fixo(Stats.MasterExperienceRate, 0.5f)),
        [(13, 94)] = new(102, 3, 50, Fixo(Stats.MasterExperienceRate, 1f)),
        [(13, 104)] = new(113, 4, 0, (Stats.MaximumAbility, p => p.Attributes![Stats.Level], AggregateType.AddRaw)),
        [(13, 105)] = new(114, 4, 0, (Stats.MaximumShield, p => p.Attributes![Stats.Level] * 10, AggregateType.AddRaw)),
        [(14, 72)] = new(44, 0, 0, Fixo(Stats.AttackSpeedAny, 15)),
        [(14, 73)] = new(45, 0, 0, Fixo(Stats.DefenseBase, 60), Vezes(Stats.DefenseBase)),
        [(14, 74)] = new(46, 0, 0, Fixo(Stats.PhysicalBaseDmg, 30), Vezes(Stats.MinimumPhysBaseDmg), Vezes(Stats.MaximumPhysBaseDmg)),
        [(14, 75)] = new(47, 0, 0, Fixo(Stats.WizardryBaseDmg, 30), Vezes(Stats.MinimumWizBaseDmg), Vezes(Stats.MaximumWizBaseDmg)),
        [(14, 76)] = new(48, 0, 0, Fixo(Stats.MaximumHealth, 200), Vezes(Stats.MaximumHealth)),
        [(14, 77)] = new(49, 0, 0, Fixo(Stats.MaximumMana, 300), Vezes(Stats.MaximumMana)),
        [(14, 97)] = new(89, 0, 0, Fixo(Stats.CriticalDamageChance, 0.2f)),
        [(14, 98)] = new(90, 0, 0, Fixo(Stats.ExcellentDamageChance, 0.2f)),
    };

    private static readonly Dictionary<byte, Efeito> PorNumero = Todos.Values.ToDictionary(e => e.Numero);

    /// <summary>Chance, em %, de o monstro soltar um item a mais para este jogador.</summary>
    public static int ItemAMais(Player player)
        => Todos.Values.Where(e => e.ItemAMais > 0 && player.MagicEffectList.ContainsEffect(e.Numero)).Select(e => e.ItemAMais).DefaultIfEmpty().Max();

    /// <summary>O Kit PvP: Força, Batalha, Rapidez, Defesa e Vida de uma vez. No catálogo é o Pergaminho Força com nível 1.</summary>
    public static readonly IReadOnlyList<Efeito> KitPvp = [.. new short[] { 98, 97, 72, 73, 76 }.Select(n => Todos[(14, n)])];

    /// <summary>Usa vários que somam entre si. Os prazos entram no banco juntos: ou todos valem, ou nenhum.</summary>
    public static async ValueTask UsarJuntosAsync(Player player, IReadOnlyList<Efeito> efeitos, TimeSpan prazo)
    {
        var personagem = player.SelectedCharacter!;
        await BancoDaLoja.LerAsync(
            """
            insert into loja.efeitos as e (personagem, efeito, ate) select $1, n, now() + $3 from unnest($2) n
            on conflict (personagem, efeito) do update set ate = greatest(e.ate, now()) + $3
            """,
            personagem.GetId(),
            efeitos.Select(e => (short)e.Numero).ToArray(),
            prazo).ConfigureAwait(false);
        await ReativarAsync(player, personagem).ConfigureAwait(false);
    }

    /// <summary>Soma o prazo ao que ainda resta do mesmo efeito. Devolve falso quando outro da mesma família está ativo.</summary>
    public static async ValueTask<bool> UsarAsync(Player player, Efeito efeito, TimeSpan prazo)
    {
        if (player.SelectedCharacter is not { } personagem)
        {
            return false;
        }

        var rivais = Todos.Values.Where(e => efeito.Familia > 0 && e.Familia == efeito.Familia && e.Numero != efeito.Numero).Select(e => (short)e.Numero).ToArray();
        var ate = await BancoDaLoja.LerAsync(
            """
            insert into loja.efeitos as e (personagem, efeito, ate) select $1, $2, now() + $3
              where not exists (select from loja.efeitos where personagem = $1 and efeito = any($4) and ate > now())
            on conflict (personagem, efeito) do update set ate = greatest(e.ate, now()) + $3 returning ate
            """,
            personagem.GetId(),
            (short)efeito.Numero,
            prazo,
            rivais).ConfigureAwait(false);
        if (ate is not DateTime fim)
        {
            return false;
        }

        await AtivarAsync(player, efeito, fim - DateTime.UtcNow).ConfigureAwait(false);
        return true;
    }

    public static async ValueTask ReativarAsync(Player player, Character personagem)
    {
        foreach (var (numero, ate) in await BancoDaLoja.EfeitosAsync(personagem.GetId()).ConfigureAwait(false))
        {
            if (player.SelectedCharacter != personagem)
            {
                return;
            }

            if (PorNumero.TryGetValue((byte)numero, out var efeito))
            {
                await AtivarAsync(player, efeito, ate - DateTime.UtcNow).ConfigureAwait(false);
            }
            else
            {
                await FestaComPrazo.ReativarAsync(player, numero, ate - DateTime.UtcNow).ConfigureAwait(false);
            }
        }
    }

    private static (AttributeDefinition Atributo, Func<Player, float> Valor, AggregateType Conta) Fixo(AttributeDefinition atributo, float valor) => (atributo, _ => valor, AggregateType.AddRaw);

    private static (AttributeDefinition Atributo, Func<Player, float> Valor, AggregateType Conta) Vezes(AttributeDefinition atributo) => (atributo, _ => Porcento, AggregateType.Multiplicate);

    private static async ValueTask AtivarAsync(Player player, Efeito efeito, TimeSpan resta)
    {
        if (resta <= TimeSpan.Zero || player.Attributes is null)
        {
            return;
        }

        // Tira o anterior antes: ao trocar um pelo outro, o OpenMU não avisa o cliente do prazo novo.
        if (player.MagicEffectList.TryGetEffect(efeito.Numero, out var anterior))
        {
            await anterior.DisposeAsync().ConfigureAwait(false);
        }

        var definicao = new Definicao { Number = efeito.Numero, Name = $"Loja {efeito.Numero}", SendDuration = true };
        var ganhos = efeito.Ganhos.Select(g => new MagicEffect.ElementWithTarget(new SimpleElement(g.Valor(player), g.Conta), g.Atributo)).ToArray();
        await player.MagicEffectList.AddEffectAsync(new MagicEffect(resta < MaiorRelogio ? resta : MaiorRelogio, definicao, ganhos)).ConfigureAwait(false);
    }

    // As coleções da definição só nascem nas classes do banco; aqui ela é só uma ficha na memória.
    private sealed class Definicao : MagicEffectDefinition
    {
        public Definicao()
        {
            this.PowerUpDefinitions = [];
            this.PowerUpDefinitionsPvp = [];
        }
    }
}

internal static class BancoDaLoja
{
    private static readonly Lazy<NpgsqlDataSource> Fonte = new(() => NpgsqlDataSource.Create(new NpgsqlConnectionStringBuilder
    {
        Host = Environment.GetEnvironmentVariable("DB_HOST"),
        Database = "openmu",
        Username = Environment.GetEnvironmentVariable("DB_ADMIN_USER"),
        Password = Environment.GetEnvironmentVariable("DB_ADMIN_PW"),
        MaxPoolSize = 5,
        CommandTimeout = 10,
        ApplicationName = "loja",
    }));

    public static async Task<object?> LerAsync(string sql, params object[] valores)
    {
        await using var comando = Comando(sql, valores);
        return await comando.ExecuteScalarAsync().ConfigureAwait(false);
    }

    public static async Task<List<(short Numero, DateTime Ate)>> EfeitosAsync(Guid personagem)
    {
        await using var comando = Comando("select efeito, ate from loja.efeitos where personagem = $1 and ate > now()", personagem);
        await using var linhas = await comando.ExecuteReaderAsync().ConfigureAwait(false);
        var efeitos = new List<(short, DateTime)>();
        while (await linhas.ReadAsync().ConfigureAwait(false))
        {
            efeitos.Add((linhas.GetInt16(0), linhas.GetDateTime(1)));
        }

        return efeitos;
    }

    /// <summary>As concessões com prazo da conta, só destes atributos. As datas vêm em UTC.</summary>
    public static async Task<List<(Guid Id, Guid Atributo, float Valor, DateTime Ate)>> ConcessoesAsync(Guid conta, params Guid[] atributos)
    {
        await using var comando = Comando("select \"Id\", \"AttributeId\", \"Value\"::real, \"ValidUntil\" from data.\"AccountAttributeGrant\" where \"AccountId\" = $1 and \"AttributeId\" = any($2) and \"ValidUntil\" is not null", conta, atributos);
        await using var linhas = await comando.ExecuteReaderAsync().ConfigureAwait(false);
        var concessoes = new List<(Guid, Guid, float, DateTime)>();
        while (await linhas.ReadAsync().ConfigureAwait(false))
        {
            concessoes.Add((linhas.GetGuid(0), linhas.GetGuid(1), linhas.GetFloat(2), linhas.GetDateTime(3).ToUniversalTime()));
        }

        return concessoes;
    }

    /// <summary>Contas em que o site mudou o VIP há pouco, e quando. Quem entrou depois já leu o prazo certo.</summary>
    public static async Task<Dictionary<Guid, DateTime>> VipsMudadosAsync()
    {
        await using var comando = Comando("select conta, quando from vip.mudou where quando > now() - interval '10 minutes'");
        await using var linhas = await comando.ExecuteReaderAsync().ConfigureAwait(false);
        var contas = new Dictionary<Guid, DateTime>();
        while (await linhas.ReadAsync().ConfigureAwait(false))
        {
            contas[linhas.GetGuid(0)] = linhas.GetDateTime(1);
        }

        return contas;
    }

    public static async Task<List<T>> LinhasAsync<T>(string sql, Func<NpgsqlDataReader, T> ler, params object[] valores)
    {
        await using var comando = Comando(sql, valores);
        await using var linhas = await comando.ExecuteReaderAsync().ConfigureAwait(false);
        var lista = new List<T>();
        while (await linhas.ReadAsync().ConfigureAwait(false))
        {
            lista.Add(ler(linhas));
        }

        return lista;
    }

    private static NpgsqlCommand Comando(string sql, params object[] valores)
    {
        var comando = Fonte.Value.CreateCommand(sql);
        foreach (var valor in valores)
        {
            comando.Parameters.Add(new NpgsqlParameter { Value = valor });
        }

        return comando;
    }
}

[PlugIn]
[Display(Name = "Loja: efeitos na entrada", Description = "Liga de novo os selos e pergaminhos da loja que ainda têm prazo.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4C4F4A410001")]
public class EfeitosNaEntrada : IPlayerStateChangedPlugIn
{
    public ValueTask PlayerStateChangedAsync(Player player, State previousState, State currentState)
    {
        if (previousState == PlayerState.CharacterSelection && currentState == PlayerState.EnteredWorld && player.SelectedCharacter is { } personagem)
        {
            _ = DepoisDeEntrarAsync(player, personagem);
        }

        return ValueTask.CompletedTask;
    }

    // Espera o cliente terminar de abrir o mapa: antes disso ele ignora o ícone do efeito.
    private static async Task DepoisDeEntrarAsync(Player player, Character personagem)
    {
        try
        {
            await FenrirCoins.ConverterAntigasAsync(player).ConfigureAwait(false);
        }
        catch (Exception e)
        {
            player.Logger.LogError(e, "Loja: falha ao converter os W Coin de {Conta}. Fica para a próxima entrada.", player.Account?.LoginName);
        }

        try
        {
            await Task.Delay(TimeSpan.FromSeconds(2)).ConfigureAwait(false);
            await EfeitosDaLoja.ReativarAsync(player, personagem).ConfigureAwait(false);
        }
        catch (Exception e)
        {
            player.Logger.LogError(e, "Loja: falha ao religar os efeitos de {Personagem}.", personagem.Name);
        }
    }
}

[PlugIn]
[Display(Name = "Loja: item a mais", Description = "Com VIP, com o Selo da Riqueza ou com o da Divindade, o monstro pode soltar um item a mais.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4C4F4A410002")]
public class ItemAMais : IAttackableGotKilledPlugIn
{
    public ValueTask AttackableGotKilledAsync(IAttackable killed, IAttacker? killer)
    {
        // Nos eventos o prêmio é por regra própria, então a chance vale só nos mapas comuns.
        if (killed is Monster { SummonedBy: null } monstro && killer is Player { CurrentMiniGame: null } player)
        {
            if (Rand.NextRandomBool(EfeitosDaLoja.ItemAMais(player)))
            {
                _ = SoltarAsync(monstro, player);
            }

            // Drop do VIP: um sorteio a mais em cada três mortes leva os 30 itens por 100 mortes a 40. Os selos somam por fora.
            if (Vip.Ativo(player) && Rand.NextInt(0, 3) == 0)
            {
                _ = SoltarAsync(monstro, player);
            }
        }

        return ValueTask.CompletedTask;
    }

    private static async Task SoltarAsync(Monster monstro, Player player)
    {
        try
        {
            await Task.Delay(TimeSpan.FromSeconds(1)).ConfigureAwait(false);
            var mapa = monstro.CurrentMap;
            var (itens, _) = await player.GameContext.DropGenerator.GenerateItemDropsAsync(monstro.Definition, 0, player).ConfigureAwait(false);
            var regras = player.GameContext.PlugInManager.GetPlugInPoint<IMonsterItemDropPlugIn>();
            foreach (var item in itens)
            {
                var pedido = new CancelEventArgs();
                regras?.ItemDropping(monstro, player, item, pedido);
                if (!pedido.Cancel)
                {
                    var donos = player.Party?.PartyList.AsEnumerable<object>() ?? [player];
                    await mapa.AddAsync(new DroppedItem(item, mapa.Terrain.GetRandomCoordinate(monstro.Position, 2), mapa, null, donos)).ConfigureAwait(false);
                }
            }
        }
        catch (Exception e)
        {
            player.Logger.LogError(e, "Loja: falha no item a mais.");
        }
    }
}

/// <summary>Entrega dos itens de um grupo. As entregas próprias do OpenMU (mochila e cartas) têm preferência sobre estas; a do baú fica desligada (baus.sql).</summary>
public abstract class EntregaDaLoja(byte grupo) : ICashShopProductDeliveryPlugIn
{
    private const int PontosPorFruta = 200;

    private static readonly (byte Grupo, short Item) Moeda = (14, 120);

    private static readonly (byte Grupo, short Item) Expansao = (14, 163);

    private static readonly (byte Grupo, short Item) Passe = (13, 124);

    private static readonly (byte Grupo, short Item) KitPvp = (14, 98);

    private static readonly Dictionary<(byte, short), AttributeDefinition> Frutas = new()
    {
        [(13, 54)] = Stats.BaseStrength, [(13, 55)] = Stats.BaseAgility, [(13, 56)] = Stats.BaseVitality,
        [(13, 57)] = Stats.BaseEnergy, [(13, 58)] = Stats.BaseLeadership,
    };

    private static readonly Dictionary<(byte, short), MiniGameType> Bilhetes = new()
    {
        [(13, 46)] = MiniGameType.DevilSquare, [(13, 47)] = MiniGameType.BloodCastle, [(13, 121)] = MiniGameType.ChaosCastle,
    };

    public ItemIdentifier Key => new(null, grupo);

    public bool CanDeliver(CashShopProduct product)
        => Chave(product) is { } chave && (chave == Passe || EfeitosDaLoja.Todos.ContainsKey(chave) ? product.Duration > TimeSpan.Zero : product.Duration == TimeSpan.Zero);

    public async ValueTask DeliveredAsync(Player player, CashShopProduct product)
    {
        var chave = Chave(product);
        if (chave == Expansao)
        {
            await UsoDaExpansao.AvisarAsync(player).ConfigureAwait(false);
        }
        else if (chave == Passe && Vip.Ate(player) is { } ate)
        {
            await player.ShowBlueMessageAsync($"Sua conta é VIP até {Vip.Data(ate)}. Digite /vip para conferir.").ConfigureAwait(false);
        }
        else if (chave == Moeda && player.Account is { } conta)
        {
            await player.InvokeViewPlugInAsync<ICashShopViewPlugIn>(p => p.ShowPointsAsync(conta)).ConfigureAwait(false);
        }
    }

    public async ValueTask<CashShopUseResult> DeliverAsync(Player player, CashShopProduct product)
    {
        if (Chave(product) is not { } chave || player.Account is not { } conta)
        {
            return CashShopUseResult.CannotUse;
        }

        if (chave == Expansao)
        {
            return await UsoDaExpansao.UsarAsync(player).ConfigureAwait(false);
        }

        if (chave == Passe)
        {
            await Vip.AtualizarAsync(player).ConfigureAwait(false); // uma compra no site agora há pouco não pode se perder
            Vip.Estender(player, product.Duration);
            return CashShopUseResult.Success;
        }

        if (EfeitosDaLoja.Todos.TryGetValue(chave, out var efeito))
        {
            if (chave == KitPvp && product.ItemLevel == 1 && player.SelectedCharacter is not null)
            {
                await EfeitosDaLoja.UsarJuntosAsync(player, EfeitosDaLoja.KitPvp, product.Duration).ConfigureAwait(false);
                return CashShopUseResult.Success;
            }

            if (await EfeitosDaLoja.UsarAsync(player, efeito, product.Duration).ConfigureAwait(false))
            {
                return CashShopUseResult.Success;
            }

            await player.ShowBlueMessageAsync("Você já tem outro efeito que não soma com este. Espere ele acabar.").ConfigureAwait(false);
            return CashShopUseResult.CannotUse;
        }

        if (chave == Moeda)
        {
            // O nível do item diz a moeda: 2 são os Pontos Goblin e 3 as Fenrir Coins, que entram pelo gatilho loja.usar_moeda, na mesma
            // gravação em que o OpenMU apaga o item usado.
            if (product.ItemLevel == 2)
            {
                conta.GoblinPoints = (int)Math.Min((long)conta.GoblinPoints + product.Quantity, int.MaxValue);
            }

            return product.ItemLevel is 2 or 3 ? CashShopUseResult.Success : CashShopUseResult.CannotUse;
        }

        if (Frutas.TryGetValue(chave, out var atributo))
        {
            return product.ItemLevel == 1 ? await DevolverTudoAsync(player).ConfigureAwait(false) : await DevolverPontosAsync(player, atributo).ConfigureAwait(false);
        }

        if (Bilhetes.TryGetValue(chave, out var evento))
        {
            if (EntradaPara(player, evento) is not { TicketItem: { } bilhete } entrada)
            {
                await player.ShowBlueMessageAsync("Seu nível ainda não entra neste evento.").ConfigureAwait(false);
                return CashShopUseResult.CannotUse;
            }

            return await GuardarAsync(player, bilhete, (byte)entrada.TicketItemLevel, 1).ConfigureAwait(false);
        }

        return await GuardarAsync(player, product.ItemDefinition!, product.ItemLevel, product.Quantity).ConfigureAwait(false);
    }

    private static (byte Grupo, short Item)? Chave(CashShopProduct product)
        => product.ItemDefinition is { } item ? (item.Group, item.Number) : null;

    private static MiniGameDefinition? EntradaPara(Player player, MiniGameType evento)
    {
        var personagem = player.SelectedCharacter!;
        var especial = personagem.IsSpecialCharacter();
        var master = personagem.CharacterClass?.IsMasterClass is true;
        return player.GameContext.Configuration.MiniGameDefinitions
            .Where(d => d.Type == evento && d.RequiresMasterClass == master
                && player.Level >= (especial ? d.MinimumSpecialCharacterLevel : d.MinimumCharacterLevel)
                && player.Level <= (especial ? d.MaximumSpecialCharacterLevel : d.MaximumCharacterLevel))
            .MaxBy(d => d.GameLevel);
    }

    private static async ValueTask<CashShopUseResult> DevolverPontosAsync(Player player, AttributeDefinition atributo)
    {
        var personagem = player.SelectedCharacter!;
        if (personagem.CharacterClass?.GetStatAttribute(atributo) is not { IncreasableByPlayer: true } definicao)
        {
            await player.ShowBlueMessageAsync("Sua classe não usa este atributo.").ConfigureAwait(false);
            return CashShopUseResult.CannotUse;
        }

        if (player.Inventory!.EquippedItems.Any())
        {
            await player.ShowBlueMessageAsync("Tire todos os itens equipados antes de usar a fruta.").ConfigureAwait(false);
            return CashShopUseResult.CannotUse;
        }

        var pontos = (int)Math.Min(PontosPorFruta, player.Attributes![atributo] - definicao.BaseValue);
        if (pontos <= 0)
        {
            await player.ShowBlueMessageAsync("Este atributo já está no mínimo da sua classe.").ConfigureAwait(false);
            return CashShopUseResult.CannotUse;
        }

        player.Attributes[atributo] -= pontos;
        await SomarPontosAsync(player, personagem, pontos).ConfigureAwait(false);
        return CashShopUseResult.Success;
    }

    /// <summary>O Reset de Pontos: todos os atributos voltam ao começo da classe. No catálogo é a fruta de Força com nível 1.</summary>
    private static async ValueTask<CashShopUseResult> DevolverTudoAsync(Player player)
    {
        var personagem = player.SelectedCharacter!;
        if (player.Inventory!.EquippedItems.Any())
        {
            await player.ShowBlueMessageAsync("Tire todos os itens equipados antes de usar o Reset de Pontos.").ConfigureAwait(false);
            return CashShopUseResult.CannotUse;
        }

        var gastos = (personagem.CharacterClass?.StatAttributes ?? []).Where(a => a is { IncreasableByPlayer: true, Attribute: not null })
            .Select(a => (Atributo: a.Attribute!, a.BaseValue, Pontos: (int)(player.Attributes![a.Attribute!] - a.BaseValue))).Where(a => a.Pontos > 0).ToList();
        if (gastos.Count == 0)
        {
            await player.ShowBlueMessageAsync("Seus atributos já estão no mínimo da sua classe.").ConfigureAwait(false);
            return CashShopUseResult.CannotUse;
        }

        foreach (var (gasto, comeco, _) in gastos)
        {
            player.Attributes![gasto] = comeco;
        }

        await SomarPontosAsync(player, personagem, gastos.Sum(a => a.Pontos)).ConfigureAwait(false);
        return CashShopUseResult.Success;
    }

    private static async ValueTask SomarPontosAsync(Player player, Character personagem, int pontos)
    {
        personagem.LevelUpPoints += pontos;
        await player.InvokeViewPlugInAsync<IUpdateCharacterBaseStatsPlugIn>(p => p.UpdateCharacterBaseStatsAsync()).ConfigureAwait(false);
        if (player is RemotePlayer remoto)
        {
            await PontosAoSubirDeNivel.EnviarAsync(remoto).ConfigureAwait(false);
        }

        await player.ShowBlueMessageAsync($"{pontos} pontos voltaram para você distribuir.").ConfigureAwait(false);
    }

    // O que não couber no inventário vai para o Baú 1. Tudo ou nada: se faltar lugar nos dois, os que já entraram saem.
    private static async ValueTask<CashShopUseResult> GuardarAsync(Player player, ItemDefinition definicao, byte nivel, int quantidade)
    {
        var postos = new List<(IStorage Lugar, Item Item)>();
        IStorage lugar = player.Inventory!;
        IStorage? bau = null;
        for (var falta = Math.Max(quantidade, 1); falta > 0;)
        {
            var item = player.PersistenceContext.CreateNew<Item>();
            item.Definition = definicao;
            item.Level = nivel;
            var pilha = item.IsStackable() ? Math.Min(falta, (int)definicao.Durability) : 1; // nas poções a durabilidade é a quantidade
            item.Durability = item.IsStackable() ? pilha : definicao.Durability;
            falta -= pilha;
            // Opção que o item sempre tem: o OpenMU só a põe no que cai de monstro. Sem ela, o Anel do Esqueleto não dá XP com o mascote.
            foreach (var opcao in definicao.PossibleItemOptions.Where(o => o is { AddsRandomly: true, AddChance: >= 1 }).SelectMany(o => o.PossibleOptions))
            {
                var posta = player.PersistenceContext.CreateNew<ItemOptionLink>();
                posta.ItemOption = opcao;
                item.ItemOptions.Add(posta);
            }

            if (Prazos.Tem(item))
            {
                Prazos.Comecar(item);
            }

            var coube = await lugar.AddItemAsync(item).ConfigureAwait(false);
            if (!coube && bau is null)
            {
                // Sem janela de baú aberta, porque a loja só funciona fora de conversa com NPC: ninguém mais mexe nele agora.
                lugar = bau = await Baus.CarregarAsync(player, 1).ConfigureAwait(false);
                coube = await lugar.AddItemAsync(item).ConfigureAwait(false);
            }

            if (coube)
            {
                postos.Add((lugar, item));
                continue;
            }

            await player.PersistenceContext.DeleteAsync(item).ConfigureAwait(false);
            foreach (var (onde, posto) in postos)
            {
                await onde.RemoveItemAsync(posto).ConfigureAwait(false);
                await player.PersistenceContext.DeleteAsync(posto).ConfigureAwait(false);
            }

            await player.ShowBlueMessageAsync("Falta lugar no inventário e no Baú 1. Libere espaço e tente de novo.").ConfigureAwait(false);
            return CashShopUseResult.InventoryFull;
        }

        foreach (var (_, item) in postos.Where(p => p.Lugar != bau))
        {
            await player.InvokeViewPlugInAsync<IItemAppearPlugIn>(p => p.ItemAppearAsync(item)).ConfigureAwait(false);
        }

        if (bau is not null)
        {
            var noBau = postos.Count(p => p.Lugar == bau);
            await player.ShowBlueMessageAsync($"O inventário encheu: {noBau} de {postos.Count} foram para o Baú 1.").ConfigureAwait(false);
        }

        return CashShopUseResult.Success;
    }
}

[PlugIn]
[Display(Name = "Loja: entrega do grupo 13", Description = "Selos, auras, frutas, bilhetes, mascotes, anéis e VIP da loja.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4C4F4A410003")]
public class EntregaDoGrupo13() : EntregaDaLoja(13);

[PlugIn]
[Display(Name = "Loja: entrega do grupo 14", Description = "Pergaminhos, poções, caixas e moedas da loja.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4C4F4A410004")]
public class EntregaDoGrupo14() : EntregaDaLoja(14);

/// <summary>
/// O cliente (MuMain 1.51) usa o protocolo 0.11 do OpenMU, em que o pedido de presente tem um número a mais antes do item. O servidor
/// 0.10.1 lia o nome fora do lugar e respondia que o jogador não existe. Ao atualizar o OpenMU, confira se ainda é necessário.
/// </summary>
[PlugIn]
[Display(Name = "Loja: presente do cliente novo", Description = "Lê o pedido de presente no formato que o cliente manda.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4C4F4A410009")]
[BelongsToGroup(0xD2)]
[MinimumClient(106, 3, ClientLanguage.English)]
public class PresenteDoClienteNovo : ISubPacketHandlerPlugIn
{
    private const int TamanhoNovo = 238;

    private readonly CashShopActions _acoes = new();

    public bool IsEncryptionExpected => false;

    public byte Key => 0x04;

    public async ValueTask HandlePacketAsync(Player player, Memory<byte> packet)
    {
        var aMais = packet.Length >= TamanhoNovo ? 4 : 0;
        if (packet.Length < TamanhoNovo - 4)
        {
            return;
        }

        CashShopCoinType? moeda = Numero(18 + aMais) switch
        {
            508 => CashShopCoinType.WCoinC,
            509 => CashShopCoinType.WCoinP,
            0 => CashShopCoinType.GoblinPoints,
            _ => null,
        };
        await this._acoes.GiftAsync(player, Numero(4), Numero(12), moeda, Texto(23 + aMais, 11), Texto(34 + aMais, 200)).ConfigureAwait(false);

        int Numero(int onde) => BinaryPrimitives.ReadInt32LittleEndian(packet.Span[onde..]);

        string Texto(int onde, int tamanho) => packet.Slice(onde, tamanho).ToArray().ExtractString(0, tamanho, Encoding.UTF8);
    }
}

/// <summary>
/// A loja cobra em Fenrir Coins, que ficam no banco do mercado (mercado.contas) porque o site também mexe nelas. O OpenMU só sabe cobrar
/// de uma das moedas dele, então a W Coin (C) da conta serve de passagem: aqui o preço sai das Fenrir Coins e entra nela, e logo em seguida
/// o OpenMU o tira. Fora desse instante ela é sempre zero. Se a compra falhar no caminho, o que sobrou nela volta (<see cref="SaldoDaLoja"/>).
/// </summary>
internal static class FenrirCoins
{
    public static async Task<int> SaldoAsync(Account conta)
        => await BancoDaLoja.LerAsync("select coins from mercado.contas where conta = $1", conta.GetId()).ConfigureAwait(false) as int? ?? 0;

    public static async Task DevolverAsync(Player player)
    {
        if (player.Account is not { WCoinC: > 0 } conta)
        {
            return;
        }

        var sobra = conta.WCoinC;
        conta.WCoinC = 0;
        await BancoDaLoja.LerAsync("select loja.creditar($1, $2, $3)", conta.GetId(), sobra, "Compra não concluída").ConfigureAwait(false);
    }

    /// <summary>Os W Coin que a conta tinha antes viram Fenrir Coins, uma vez só por conta (loja.convertidas).</summary>
    public static async Task ConverterAntigasAsync(Player player)
    {
        if (player.Account is not { } conta || (conta.WCoinC == 0 && conta.WCoinP == 0))
        {
            return;
        }

        var ganhou = await BancoDaLoja.LerAsync("select loja.converter_w_coin($1, $2, $3)", conta.GetId(), conta.WCoinC, conta.WCoinP).ConfigureAwait(false) as int? ?? 0;
        (conta.WCoinC, conta.WCoinP) = (0, 0);
        if (ganhou > 0)
        {
            await Task.Delay(TimeSpan.FromSeconds(3)).ConfigureAwait(false);
            await player.ShowBlueMessageAsync($"Seus W Coin viraram {ganhou} Fenrir Coins, a moeda única da loja agora.").ConfigureAwait(false);
        }
    }
}

/// <summary>Mostra as Fenrir Coins no lugar da W Coin (C), que é como o cliente conhece a primeira moeda.</summary>
[PlugIn]
[Display(Name = "Loja: saldo", Description = "Mostra as Fenrir Coins e os Pontos Goblin na loja do jogo.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4C4F4A41000A")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class SaldoDaLoja(RemotePlayer player) : ICashShopViewPlugIn
{
    private readonly CashShopViewPlugIn _original = new(player);

    public ValueTask ShowVersionsAsync(CashShopConfiguration configuration) => this._original.ShowVersionsAsync(configuration);

    public ValueTask ShowOpenResultAsync(bool isAllowed) => this._original.ShowOpenResultAsync(isAllowed);

    public async ValueTask ShowPointsAsync(Account account)
    {
        double coins = await FenrirCoins.SaldoAsync(account).ConfigureAwait(false), goblin = account.GoblinPoints;
        await Pontos.Conexao(player).SendCashShopPointInfoAsync(0, coins, coins, 0, coins + goblin, goblin).ConfigureAwait(false);
    }

    public async ValueTask ShowBuyResultAsync(CashShopBuyResult result)
    {
        await FenrirCoins.DevolverAsync(player).ConfigureAwait(false);
        await this._original.ShowBuyResultAsync(result).ConfigureAwait(false);
    }

    public async ValueTask ShowGiftResultAsync(CashShopGiftResult result)
    {
        await FenrirCoins.DevolverAsync(player).ConfigureAwait(false);
        await this._original.ShowGiftResultAsync(result).ConfigureAwait(false);
    }

    public ValueTask ShowUseResultAsync(CashShopUseResult result) => this._original.ShowUseResultAsync(result);

    public ValueTask ShowStorageAsync(IReadOnlyList<CashShopStorageItem> items, int pageNumber, bool isGiftStorage)
        => this._original.ShowStorageAsync(items, pageNumber, isGiftStorage);
}

/// <summary>Cobra as Fenrir Coins. Os pacotes da aba Enviar (série 6000 do loja.json) só valem como presente.</summary>
[PlugIn]
[Display(Name = "Loja: cobrança", Description = "Cobra as compras em Fenrir Coins. A aba Enviar só vale como presente.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4C4F4A410005")]
public class CobrancaDaLoja : ICashShopPackageBuyingPlugIn
{
    public async ValueTask PackageBuyingAsync(Player player, CashShopPackage package, IReadOnlyCollection<CashShopProduct> products, string? giftRecipientName, CancelEventArgs eventArgs)
    {
        if (package.CoinType != CashShopCoinType.WCoinC || eventArgs.Cancel || player.Account is not { } conta)
        {
            return;
        }

        if (package.PackageSequence / 1000 == 6 && giftRecipientName is null)
        {
            eventArgs.Cancel = true;
            await player.ShowBlueMessageAsync("Para enviar Fenrir Coins, clique em Presente e digite o personagem.").ConfigureAwait(false);
            return;
        }

        try
        {
            await FenrirCoins.ConverterAntigasAsync(player).ConfigureAwait(false);
            var versao = player.GameContext.Configuration.CashShopConfiguration!;
            var catalogo = $"{versao.ScriptSaleZone}.{versao.ScriptYear}.{versao.ScriptYearId}";
            var preco = package.IsBundle ? package.Price : products.Sum(p => p.Price);
            await BancoDaLoja.LerAsync("select loja.cobrar_fenrir_coins($1, $2, $3, $4)", conta.LoginName, preco, package.Name.ToString() ?? string.Empty, catalogo).ConfigureAwait(false);
            conta.WCoinC = preco;
        }
        catch (PostgresException e) when (e.SqlState == "P0001")
        {
            eventArgs.Cancel = true;
            await player.ShowBlueMessageAsync(e.MessageText).ConfigureAwait(false);
        }
        catch (Exception e)
        {
            eventArgs.Cancel = true;
            player.Logger.LogError(e, "Loja: falha ao cobrar Fenrir Coins de {Conta}.", conta.LoginName);
        }
    }
}

[PlugIn]
[Display(Name = "Poção de Cura de Elite", Description = "Recupera toda a vida.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4C4F4A410006")]
public class PocaoDeCuraDeElite : HealthPotionConsumeHandlerPlugIn
{
    public override ItemIdentifier Key => new(70, 14);

    protected override int Multiplier => 10;
}

[PlugIn]
[Display(Name = "Poção de Mana de Elite", Description = "Recupera toda a mana.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4C4F4A410007")]
public class PocaoDeManaDeElite : ManaPotionConsumeHandler
{
    public override ItemIdentifier Key => new(71, 14);

    protected override int Multiplier => 10;
}

[PlugIn]
[Display(Name = "Poção de SD de Elite", Description = "Recupera todo o SD.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4C4F4A410008")]
public class PocaoDeSdDeElite : ShieldPotionConsumeHandlerPlugIn
{
    public override ItemIdentifier Key => new(133, 14);

    protected override double RecoverPercentage => 100;
}
