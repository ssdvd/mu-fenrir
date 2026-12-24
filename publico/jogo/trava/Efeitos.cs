// Três correções nos efeitos mostrados pelo cliente (buffs e debuffs):
// 1. Congelamento sem fim: a cada golpe com magia, o OpenMU 0.10.1 avisa que o efeito do monstro pegou, mesmo quando o jogador
//    resistiu ou já estava com ele. O cliente liga o gelo ou o veneno por conta própria e fica à espera de um fim que o servidor
//    nunca manda. Quem liga e desliga efeito passa a ser só o pacote de efeito (C1 07), que o servidor já manda quando pega.
// 2. Tempo restante: o cliente já conta o tempo e mostra na dica do ícone, mas o 0.10.1 não manda a duração. Aqui ela vai no
//    formato estendido do C1 07, que o OpenMU passou a usar depois (MUnique/OpenMU#1476). Ao atualizar o OpenMU, confira se
//    esta parte ainda é necessária.
// 3. Ícones na troca de mapa: ao entrar em um mapa, renascer ou se transformar, o jogador recebe o próprio personagem de novo, e o
//    cliente apaga os ícones e só religa os que vêm nesse pacote: os que os outros jogadores também veem, e sem o tempo. Os selos e
//    pergaminhos da loja sumiam da tela, com o bônus valendo. Aqui todos os efeitos vão de novo logo depois, com o tempo que falta.
namespace Fenrir.Trava;

using System.Buffers.Binary;
using System.Collections.Concurrent;
using System.ComponentModel.DataAnnotations;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.DataModel.Configuration;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.Views;
using MUnique.OpenMU.GameLogic.Views.World;
using MUnique.OpenMU.GameServer;
using MUnique.OpenMU.GameServer.RemoteView;
using MUnique.OpenMU.GameServer.RemoteView.World;
using MUnique.OpenMU.Network;
using MUnique.OpenMU.Network.PlugIns;
using MUnique.OpenMU.PlugIns;

[PlugIn]
[Display(Name = "Magia sem efeito falso", Description = "O golpe do monstro só anima; quem liga gelo e veneno no cliente é o aviso de efeito, que tem começo e fim.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414C51")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class AnimacaoDeMagia(RemotePlayer player) : IShowSkillAnimationPlugIn
{
    private readonly ShowSkillAnimationPlugIn _original = new(player);

    public ValueTask ShowSkillAnimationAsync(IAttacker attacker, IAttackable? target, Skill skill, bool effectApplied)
        => this._original.ShowSkillAnimationAsync(attacker, target, skill, effectApplied && attacker is Player);

    public ValueTask ShowSkillAnimationAsync(IAttacker attacker, IAttackable? target, short skillNumber, bool effectApplied)
        => this._original.ShowSkillAnimationAsync(attacker, target, skillNumber, effectApplied);

    public ValueTask ShowComboAnimationAsync(IAttacker attacker, IAttackable? target) => this._original.ShowComboAnimationAsync(attacker, target);

    public ValueTask ShowNovaStartAsync(IAttacker attacker) => this._original.ShowNovaStartAsync(attacker);
}

[PlugIn]
[Display(Name = "Tempo dos efeitos", Description = "Manda ao jogador quanto falta para acabar cada buff e debuff dele.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414C52")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class TempoDosEfeitos(RemotePlayer player) : IActivateMagicEffectPlugIn, IDeactivateMagicEffectPlugIn
{
    private readonly DeActivateMagicEffectPlugIn _original = new(player);

    public async ValueTask ActivateMagicEffectAsync(MagicEffect effect, IAttackable affectedObject)
    {
        await this._original.ActivateMagicEffectAsync(effect, affectedObject).ConfigureAwait(false);
        if (affectedObject == player && effect.Id is > 0 and <= byte.MaxValue)
        {
            await Relogio.AcompanharAsync(player, effect).ConfigureAwait(false);
        }
    }

    public ValueTask DeactivateMagicEffectAsync(MagicEffect effect, IAttackable affectedObject)
    {
        Relogio.Esquecer(effect);
        return this._original.DeactivateMagicEffectAsync(effect, affectedObject);
    }
}

[PlugIn]
[Display(Name = "Efeitos na troca de mapa", Description = "Mostra de novo ao jogador os efeitos dele, com o tempo, quando o cliente refaz o personagem.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414C53")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class EfeitosNaTrocaDeMapa(RemotePlayer player) : INewPlayersInScopePlugIn
{
    private readonly NewPlayersInScopeExtendedPlugIn _original = new(player);

    public async ValueTask NewPlayersInScopeAsync(IEnumerable<Player> newPlayers, bool isSpawned = true)
    {
        var chegaram = newPlayers.ToList();
        await this._original.NewPlayersInScopeAsync(chegaram, isSpawned).ConfigureAwait(false);
        if (!chegaram.Contains(player))
        {
            return;
        }

        foreach (var efeito in player.MagicEffectList.GetActiveEffectsSnapshot().Where(e => e.Id is > 0 and < 200)) // de 200 em diante, o OpenMU não mostra
        {
            await Relogio.AcompanharAsync(player, efeito).ConfigureAwait(false);
        }
    }
}

internal static class Relogio
{
    private const int Tamanho = 12;
    private static readonly TimeSpan Intervalo = TimeSpan.FromMilliseconds(500);
    private static readonly TimeSpan SemFim = TimeSpan.FromDays(24); // a marca do game master dura o máximo que o temporizador aceita

    // O OpenMU renova o efeito (magia lançada de novo) sem avisar a visão, e o MagicEffect não diz quando ele acaba.
    // A hora está no temporizador dele. Se estes nomes mudarem em outra versão, a primeira chamada falha e o teste acusa.
    private static readonly FieldInfo Temporizador = Campo(typeof(MagicEffect), "_finishTimer");
    private static readonly FieldInfo Suporte = Campo(typeof(Timer), "_timer");
    private static readonly FieldInfo Fila = Campo(Suporte.FieldType, "_timer");
    private static readonly FieldInfo Inicio = Campo(Fila.FieldType, "_startTicks");
    private static readonly FieldInfo Prazo = Campo(Fila.FieldType, "_dueTime");

    private static readonly ConcurrentDictionary<MagicEffect, (RemotePlayer Player, long Fim)> Ativos = new(ReferenceEqualityComparer.Instance);
    private static readonly Lazy<Task> Vigia = new(() => Task.Run(VigiarAsync));

    public static async ValueTask AcompanharAsync(RemotePlayer player, MagicEffect efeito)
    {
        if (Fim(efeito) is not { } fim)
        {
            return;
        }

        Ativos[efeito] = (player, fim);
        _ = Vigia.Value;
        await EnviarAsync(player, efeito).ConfigureAwait(false);
    }

    public static void Esquecer(MagicEffect efeito) => Ativos.TryRemove(efeito, out _);

    /// <summary>Quando o efeito acaba, no relógio de <see cref="Environment.TickCount64"/>. Nulo se já acabou ou se não tem fim.</summary>
    private static long? Fim(MagicEffect efeito)
    {
        if (efeito.IsDisposed || efeito.IsDisposing || efeito.Duration >= SemFim)
        {
            return null;
        }

        var item = Fila.GetValue(Suporte.GetValue(Temporizador.GetValue(efeito)))!;
        var prazo = (uint)Prazo.GetValue(item)!;
        return prazo == uint.MaxValue ? null : (long)Inicio.GetValue(item)! + prazo;
    }

    private static async Task VigiarAsync()
    {
        using var relogio = new PeriodicTimer(Intervalo);
        while (await relogio.WaitForNextTickAsync().ConfigureAwait(false))
        {
            foreach (var (efeito, (player, antes)) in Ativos)
            {
                try
                {
                    if (Fim(efeito) is not { } fim)
                    {
                        Esquecer(efeito);
                    }
                    else if (fim != antes && Ativos.TryUpdate(efeito, (player, fim), (player, antes)))
                    {
                        await EnviarAsync(player, efeito).ConfigureAwait(false);
                    }
                }
                catch (Exception ex)
                {
                    // A conexão de um jogador não pode parar o relógio dos outros.
                    Esquecer(efeito);
                    player.Logger.LogWarning(ex, "Tempo do efeito {Efeito} não enviado.", efeito.Id);
                }
            }
        }
    }

    private static async ValueTask EnviarAsync(RemotePlayer player, MagicEffect efeito)
    {
        if (Conexao(player) is not { Connected: true } conexao)
        {
            return;
        }

        // C1 07 estendido: ligado, jogador, efeito, segundos que faltam e nenhum valor (o cliente segue com as contas dele).
        // Lê a hora já com a vez de escrever: depois do fim não sai mais nada, senão o efeito voltaria à tela.
        int Escrever()
        {
            if (Fim(efeito) is not { } fim || fim - Environment.TickCount64 is not (> 0 and var falta))
            {
                return 0;
            }

            var span = conexao.Output.GetSpan(Tamanho)[..Tamanho];
            span[0] = 0xC1;
            span[1] = Tamanho;
            span[2] = 0x07;
            span[3] = 1;
            BinaryPrimitives.WriteUInt16BigEndian(span[4..], player.GetId(player));
            span[6] = (byte)efeito.Id;
            BinaryPrimitives.WriteUInt32LittleEndian(span[7..], (uint)((falta + 999) / 1000));
            span[11] = 0;
            return Tamanho;
        }

        await conexao.SendAsync(Escrever).ConfigureAwait(false);
    }

    private static FieldInfo Campo(Type tipo, string nome)
        => tipo.GetField(nome, BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public)
            ?? throw new MissingFieldException(tipo.FullName, nome);

    [UnsafeAccessor(UnsafeAccessorKind.Method, Name = "get_Connection")]
    private static extern IConnection? Conexao(RemotePlayer player);
}
