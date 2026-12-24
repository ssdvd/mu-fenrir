// Loja do jogo (tecla X). O OpenMU só entrega o que cabe no inventário e não tem prazo; aqui entram os selos, pergaminhos, frutas,
// bilhetes, poções de elite o W Coin enviado e a troca de Fenrir Coins. Nomes, preços e descrições ficam em launcher/textos/loja.json: se um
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
using MUnique.OpenMU.Network;
using MUnique.OpenMU.Network.PlugIns;
using MUnique.OpenMU.Persistence;
using MUnique.OpenMU.PlugIns;
using Npgsql;

/// <summary>Os efeitos com prazo. Contam em dias corridos e ficam no banco, então sobrevivem a sair do jogo e a reiniciar o servidor.</summary>
internal static class EfeitosDaLoja
{
    // O relógio do OpenMU conta em milissegundos num int, que estoura em 24,8 dias. Quem ficar mais que isto sem sair refaz ao entrar.
    private static readonly TimeSpan MaiorRelogio = TimeSpan.FromDays(20);

    public sealed record Efeito(byte Numero, int Familia, int ItemAMais, params (AttributeDefinition Atributo, Func<Player, float> Valor)[] Ganhos);

    /// <summary>Por item (grupo, número). O número do efeito é o do ícone no cliente. Dois da mesma família (acima de 0) não somam.</summary>
    public static readonly IReadOnlyDictionary<(byte Grupo, short Item), Efeito> Todos = new Dictionary<(byte, short), Efeito>
    {
        [(13, 43)] = new(40, 1, 0, Fixo(Stats.ExperienceRate, 0.5f)),
        [(13, 44)] = new(41, 1, 50, Fixo(Stats.ExperienceRate, 1f)),
        [(13, 62)] = new(87, 2, 0, Fixo(Stats.ExperienceRate, 0.5f), Fixo(Stats.HealthRecoveryMultiplier, 0.05f)),
        [(13, 63)] = new(88, 2, 50, Fixo(Stats.ManaRecoveryMultiplier, 0.05f)),
        [(13, 93)] = new(101, 3, 0, Fixo(Stats.MasterExperienceRate, 0.5f)),
        [(13, 94)] = new(102, 3, 50, Fixo(Stats.MasterExperienceRate, 1f)),
        [(13, 104)] = new(113, 4, 0, (Stats.MaximumAbility, p => p.Attributes![Stats.Level])),
        [(13, 105)] = new(114, 4, 0, (Stats.MaximumShield, p => p.Attributes![Stats.Level] * 10)),
        [(14, 72)] = new(44, 0, 0, Fixo(Stats.AttackSpeedAny, 15)),
        [(14, 73)] = new(45, 0, 0, Fixo(Stats.DefenseBase, 60)),
        [(14, 74)] = new(46, 0, 0, Fixo(Stats.PhysicalBaseDmg, 30)),
        [(14, 75)] = new(47, 0, 0, Fixo(Stats.WizardryBaseDmg, 30)),
        [(14, 76)] = new(48, 0, 0, Fixo(Stats.MaximumHealth, 200)),
        [(14, 77)] = new(49, 0, 0, Fixo(Stats.MaximumMana, 300)),
        [(14, 97)] = new(89, 0, 0, Fixo(Stats.CriticalDamageChance, 0.2f)),
        [(14, 98)] = new(90, 0, 0, Fixo(Stats.ExcellentDamageChance, 0.2f)),
    };

    private static readonly Dictionary<byte, Efeito> PorNumero = Todos.Values.ToDictionary(e => e.Numero);

    /// <summary>Chance, em %, de o monstro soltar um item a mais para este jogador.</summary>
    public static int ItemAMais(Player player)
        => Todos.Values.Where(e => e.ItemAMais > 0 && player.MagicEffectList.ContainsEffect(e.Numero)).Select(e => e.ItemAMais).DefaultIfEmpty().Max();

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
            if (player.SelectedCharacter == personagem && PorNumero.TryGetValue((byte)numero, out var efeito))
            {
                await AtivarAsync(player, efeito, ate - DateTime.UtcNow).ConfigureAwait(false);
            }
        }
    }

    private static (AttributeDefinition Atributo, Func<Player, float> Valor) Fixo(AttributeDefinition atributo, float valor) => (atributo, _ => valor);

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
        var ganhos = efeito.Ganhos.Select(g => new MagicEffect.ElementWithTarget(new SimpleElement(g.Valor(player), AggregateType.AddRaw), g.Atributo)).ToArray();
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
[Display(Name = "Loja: item a mais", Description = "Com o Selo da Riqueza ou da Divindade, o monstro pode soltar um item a mais.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4C4F4A410002")]
public class ItemAMais : IAttackableGotKilledPlugIn
{
    public ValueTask AttackableGotKilledAsync(IAttackable killed, IAttacker? killer)
    {
        // Nos eventos o prêmio é por regra própria, então a chance vale só nos mapas comuns.
        if (killed is Monster { SummonedBy: null } monstro && killer is Player { CurrentMiniGame: null } player && Rand.NextRandomBool(EfeitosDaLoja.ItemAMais(player)))
        {
            _ = SoltarAsync(monstro, player);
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

    private static readonly Dictionary<(byte, short), AttributeDefinition> Frutas = new()
    {
        [(13, 54)] = Stats.BaseStrength, [(13, 55)] = Stats.BaseAgility, [(13, 56)] = Stats.BaseVitality,
        [(13, 57)] = Stats.BaseEnergy, [(13, 58)] = Stats.BaseLeadership,
    };

    private static readonly Dictionary<(byte, short), MiniGameType> Bilhetes = new()
    {
        [(13, 46)] = MiniGameType.DevilSquare, [(13, 47)] = MiniGameType.BloodCastle,
    };

    public ItemIdentifier Key => new(null, grupo);

    public bool CanDeliver(CashShopProduct product)
        => Chave(product) is { } chave && (EfeitosDaLoja.Todos.ContainsKey(chave) ? product.Duration > TimeSpan.Zero : product.Duration == TimeSpan.Zero);

    public ValueTask DeliveredAsync(Player player, CashShopProduct product)
        => Chave(product) == Expansao ? UsoDaExpansao.AvisarAsync(player) : ValueTask.CompletedTask;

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

        if (EfeitosDaLoja.Todos.TryGetValue(chave, out var efeito))
        {
            if (await EfeitosDaLoja.UsarAsync(player, efeito, product.Duration).ConfigureAwait(false))
            {
                return CashShopUseResult.Success;
            }

            await player.ShowBlueMessageAsync("Você já tem outro efeito que não soma com este. Espere ele acabar.").ConfigureAwait(false);
            return CashShopUseResult.CannotUse;
        }

        if (chave == Moeda)
        {
            // O nível do item diz a moeda: 0 é W Coin (C), 1 é W Coin (P) e 2 são os Pontos Goblin.
            var tipo = (CashShopCoinType)product.ItemLevel;
            conta.SetCashShopCoins(tipo, (int)Math.Min((long)conta.GetCashShopCoins(tipo) + product.Quantity, int.MaxValue));
            return CashShopUseResult.Success;
        }

        if (Frutas.TryGetValue(chave, out var atributo))
        {
            return await DevolverPontosAsync(player, atributo).ConfigureAwait(false);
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
        personagem.LevelUpPoints += pontos;
        await player.InvokeViewPlugInAsync<IUpdateCharacterBaseStatsPlugIn>(p => p.UpdateCharacterBaseStatsAsync()).ConfigureAwait(false);
        if (player is RemotePlayer remoto)
        {
            await PontosAoSubirDeNivel.EnviarAsync(remoto).ConfigureAwait(false);
        }

        await player.ShowBlueMessageAsync($"{pontos} pontos voltaram para você distribuir.").ConfigureAwait(false);
        return CashShopUseResult.Success;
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
[Display(Name = "Loja: entrega do grupo 13", Description = "Selos, auras, frutas, bilhetes, mascotes e anéis da loja.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4C4F4A410003")]
public class EntregaDoGrupo13() : EntregaDaLoja(13);

[PlugIn]
[Display(Name = "Loja: entrega do grupo 14", Description = "Pergaminhos, poções, caixas e W Coin da loja.")]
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

/// <summary>Regras de compra das abas Enviar (série 6000) e Converter (série 7000) do loja.json.</summary>
[PlugIn]
[Display(Name = "Loja: enviar e converter", Description = "Enviar só vale como presente; converter cobra em Fenrir Coins.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4C4F4A410005")]
public class EnviarEConverter : ICashShopPackageBuyingPlugIn
{
    // Quanto vale uma Fenrir Coin em cada moeda, na ordem do nível do item: W Coin (C), W Coin (P) e Pontos Goblin. A (P) rende mais
    // porque só compra para a própria conta; os Pontos Goblin rendem menos porque compram joias e saem do tempo de jogo.
    private static readonly int[] ValorDaFenrirCoin = [10, 12, 5];

    public async ValueTask PackageBuyingAsync(Player player, CashShopPackage package, IReadOnlyCollection<CashShopProduct> products, string? giftRecipientName, CancelEventArgs eventArgs)
    {
        var serie = package.PackageSequence / 1000;
        if (serie == 6 && giftRecipientName is null)
        {
            eventArgs.Cancel = true;
            await player.ShowBlueMessageAsync("Para enviar W Coin, clique em Presente e digite o personagem.").ConfigureAwait(false);
        }
        else if (serie == 7)
        {
            var moedas = products.Sum(p => p.Quantity / ValorDaFenrirCoin[p.ItemLevel]);
            try
            {
                var resta = giftRecipientName is null
                    ? await BancoDaLoja.LerAsync("select loja.cobrar_fenrir_coins($1, $2, $3)", player.Account!.LoginName, moedas, package.Name.ToString() ?? string.Empty).ConfigureAwait(false)
                    : null;
                await player.ShowBlueMessageAsync($"Troca feita: saíram {moedas} Fenrir Coins e restam {resta}.").ConfigureAwait(false);
            }
            catch (PostgresException e) when (e.SqlState == "P0001")
            {
                eventArgs.Cancel = true;
                await player.ShowBlueMessageAsync(e.MessageText).ConfigureAwait(false);
            }
            catch (Exception e)
            {
                eventArgs.Cancel = true;
                player.Logger.LogError(e, "Loja: falha ao cobrar Fenrir Coins de {Conta}.", player.Account?.LoginName);
            }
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
