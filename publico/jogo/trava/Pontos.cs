// Com muitos resets sobram mais de 65.535 pontos para distribuir, mas o pacote do jogo só leva até esse número e a conta dava
// a volta (70.000 aparecia como 4.465). Estas visões mostram 65.535 enquanto houver mais; abaixo disso, vale a original.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using MUnique.OpenMU.AttributeSystem;
using MUnique.OpenMU.DataModel.Configuration;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.Attributes;
using MUnique.OpenMU.GameLogic.Views;
using MUnique.OpenMU.GameLogic.Views.Character;
using MUnique.OpenMU.GameServer;
using MUnique.OpenMU.GameServer.RemoteView;
using MUnique.OpenMU.GameServer.RemoteView.Character;
using MUnique.OpenMU.Network;
using MUnique.OpenMU.Network.Packets.ServerToClient;
using MUnique.OpenMU.Network.PlugIns;
using MUnique.OpenMU.PlugIns;

internal static class Pontos
{
    public const int Maximo = ushort.MaxValue;

    // Quantos pontos o cliente mostra agora: ele mesmo desconta os que são distribuídos.
    private static readonly ConditionalWeakTable<Player, StrongBox<int>> Vistos = new();

    // A conexão é interna no OpenMU. Se mudar de nome em outra versão, isto falha na primeira chamada.
    [UnsafeAccessor(UnsafeAccessorKind.Method, Name = "get_Connection")]
    public static extern IConnection? Conexao(RemotePlayer player);

    public static ushort Mostrar(Player player)
    {
        var pontos = (ushort)Math.Clamp(player.SelectedCharacter?.LevelUpPoints ?? 0, 0, Maximo);
        Vistos.AddOrUpdate(player, new StrongBox<int>(pontos));
        return pontos;
    }

    /// <summary>Desconta o que foi distribuído e diz se o cliente está perto de mostrar zero ainda havendo pontos.</summary>
    public static bool PrecisaRepor(Player player, int distribuidos)
        => Vistos.TryGetValue(player, out var vistos) && (vistos.Value -= distribuidos) < 1000
            && player.SelectedCharacter?.LevelUpPoints > vistos.Value;
}

[PlugIn]
[Display(Name = "Pontos na entrada", Description = "Mostra 65.535 quando há mais pontos do que cabe no pacote.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414C4B")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class PontosNaEntrada(RemotePlayer player) : IUpdateCharacterStatsPlugIn
{
    private readonly UpdateCharacterStatsExtendedPlugIn _original = new(player);

    public async ValueTask UpdateCharacterStatsAsync()
    {
        var pontos = Pontos.Mostrar(player);
        if (player.SelectedCharacter is not { } c || c.LevelUpPoints <= Pontos.Maximo || Pontos.Conexao(player) is not { } conexao
            || player.Attributes is not { } a || c.CurrentMap is not { } mapa)
        {
            await this._original.UpdateCharacterStatsAsync().ConfigureAwait(false);
            return;
        }

        var velocidade = player.GameContext.Configuration.Attributes.FirstOrDefault(x => x == Stats.AttackSpeed)?.MaximumValue ?? 200;
        var proximo = player.GameServerContext.ExperienceTable[(int)a[Stats.Level] + 1];

        // Igual ao UpdateCharacterStatsExtendedPlugIn do OpenMU 0.10.1, menos LevelUpPoints.
        int Escrever()
        {
            var tamanho = CharacterInformationExtendedRef.Length;
            var span = conexao.Output.GetSpan(tamanho)[..tamanho];
            span.Clear();
            _ = new CharacterInformationExtendedRef(span)
            {
                X = player.Position.X,
                Y = player.Position.Y,
                MapId = ShortExtensions.ToUnsigned(mapa.Number),
                CurrentExperience = (ulong)c.Experience,
                ExperienceForNextLevel = (ulong)proximo,
                LevelUpPoints = pontos,
                Strength = (ushort)a[Stats.BaseStrength],
                Agility = (ushort)a[Stats.BaseAgility],
                Vitality = (ushort)a[Stats.BaseVitality],
                Energy = (ushort)a[Stats.BaseEnergy],
                Leadership = (ushort)a[Stats.BaseLeadership],
                CurrentHealth = (uint)a[Stats.CurrentHealth],
                MaximumHealth = (uint)a[Stats.MaximumHealth],
                CurrentMana = (uint)a[Stats.CurrentMana],
                MaximumMana = (uint)a[Stats.MaximumMana],
                CurrentShield = (uint)a[Stats.CurrentShield],
                MaximumShield = (uint)a[Stats.MaximumShield],
                CurrentAbility = (uint)a[Stats.CurrentAbility],
                MaximumAbility = (uint)a[Stats.MaximumAbility],
                Money = (uint)player.Money,
                HeroState = Enum.Parse<MUnique.OpenMU.Network.Packets.CharacterHeroState>(c.State.ToString()),
                Status = Enum.Parse<MUnique.OpenMU.Network.Packets.ServerToClient.CharacterStatus>(c.CharacterStatus.ToString()),
                UsedFruitPoints = (ushort)c.UsedFruitPoints,
                MaxFruitPoints = c.GetMaximumFruitPoints(),
                UsedNegativeFruitPoints = (ushort)c.UsedNegFruitPoints,
                MaxNegativeFruitPoints = c.GetMaximumFruitPoints(),
                AttackSpeed = (ushort)a[Stats.AttackSpeed],
                MagicSpeed = (ushort)a[Stats.MagicSpeed],
                MaximumAttackSpeed = (ushort)velocidade,
                InventoryExtensions = (byte)c.InventoryExtensions,
                Resets = (ushort)a[Stats.Resets],
                MapDiscriminator = mapa.Discriminator is >= byte.MinValue and <= byte.MaxValue ? (byte)mapa.Discriminator : (byte)0,
            };
            return tamanho;
        }

        await conexao.SendAsync(Escrever).ConfigureAwait(false);
        if (c.CharacterClass!.IsMasterClass)
        {
            await player.InvokeViewPlugInAsync<IUpdateMasterStatsPlugIn>(p => p.SendMasterStatsAsync()).ConfigureAwait(false);
        }
    }
}

[PlugIn]
[Display(Name = "Pontos ao subir de nível", Description = "Mostra 65.535 quando há mais pontos do que cabe no pacote.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414C4C")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class PontosAoSubirDeNivel(RemotePlayer player) : IUpdateLevelPlugIn
{
    private readonly UpdateLevelExtendedPlugIn _original = new(player);

    public ValueTask UpdateMasterLevelAsync() => this._original.UpdateMasterLevelAsync();

    public async ValueTask UpdateLevelAsync()
    {
        if (player.SelectedCharacter?.LevelUpPoints > Pontos.Maximo)
        {
            await EnviarAsync(player).ConfigureAwait(false);
            await player.ShowLocalizedBlueMessageAsync("LevelUpCongrats", player.Attributes![Stats.Level]).ConfigureAwait(false);
            return;
        }

        Pontos.Mostrar(player);
        await this._original.UpdateLevelAsync().ConfigureAwait(false);
    }

    internal static async ValueTask EnviarAsync(RemotePlayer player)
    {
        if (player.SelectedCharacter is not { } c || player.Attributes is not { } a || Pontos.Conexao(player) is not { } conexao)
        {
            return;
        }

        await conexao.SendCharacterLevelUpdateExtendedAsync(
            (ushort)a[Stats.Level],
            Pontos.Mostrar(player),
            (uint)a[Stats.MaximumHealth],
            (uint)a[Stats.MaximumMana],
            (uint)a[Stats.MaximumShield],
            (uint)a[Stats.MaximumAbility],
            (ushort)c.UsedFruitPoints,
            c.GetMaximumFruitPoints(),
            (ushort)c.UsedNegFruitPoints,
            c.GetMaximumFruitPoints()).ConfigureAwait(false);
    }
}

[PlugIn]
[Display(Name = "Pontos ao distribuir", Description = "Repõe o número de pontos na tela quando ele chega perto de zero e ainda há pontos.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414C4D")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class PontosAoDistribuir(RemotePlayer player) : IStatIncreaseResultPlugIn
{
    private readonly StatIncreaseResultExtendedPlugIn _original = new(player);

    public async ValueTask StatIncreaseResultAsync(AttributeDefinition attribute, ushort addedPoints)
    {
        await this._original.StatIncreaseResultAsync(attribute, addedPoints).ConfigureAwait(false);
        if (Pontos.PrecisaRepor(player, addedPoints))
        {
            await PontosAoSubirDeNivel.EnviarAsync(player).ConfigureAwait(false);
        }
    }
}
