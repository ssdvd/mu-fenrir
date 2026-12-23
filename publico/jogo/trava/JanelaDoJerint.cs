// Janela do Jerint (Guardião Imperial, em Devias). Ao andar, no Esc ou no Fechar, o cliente fecha esta janela sem avisar o
// servidor (ClosingProcess vazio em UI/NPCs/EmpireGuardianNPC.cpp do MuMain 1.51.0). Para o servidor ela seguia aberta, e com uma
// janela aberta ele recusa falar com qualquer NPC, negociar e entrar em grupo, até o jogador trocar de mapa ou sair do jogo.
// Aqui a janela não prende o jogador: ele só fica marcado como cliente do Jerint, o que o botão de entrar confere, até andar.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Runtime.InteropServices;
using MUnique.OpenMU.DataModel.Configuration;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.PlugIns;
using MUnique.OpenMU.GameLogic.Views.NPC;
using MUnique.OpenMU.GameServer;
using MUnique.OpenMU.GameServer.RemoteView;
using MUnique.OpenMU.GameServer.RemoteView.NPC;
using MUnique.OpenMU.Network.PlugIns;
using MUnique.OpenMU.Pathfinding;
using MUnique.OpenMU.PlugIns;

[PlugIn]
[Display(Name = "Janela do Jerint", Description = "Abre a janela do Jerint sem prender o jogador, porque o cliente não avisa quando ela fecha.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D554A455201")]
[MinimumClient(106, 3, ClientLanguage.English)]
public class JanelaDoJerint(RemotePlayer player) : IOpenNpcWindowPlugIn
{
    private readonly OpenNpcWindowPlugIn _original = new(player);

    public async ValueTask OpenNpcWindowAsync(NpcWindow window)
    {
        await this._original.OpenNpcWindowAsync(window).ConfigureAwait(false);
        if (window == NpcWindow.JerintGaionEvententry)
        {
            await player.PlayerState.TryAdvanceToAsync(PlayerState.EnteredWorld).ConfigureAwait(false);
        }
    }
}

/// <summary>O pedido de andar chega na ordem dos cliques e já significa que o cliente fechou a janela.</summary>
[PlugIn]
[Display(Name = "Saída do Jerint", Description = "Esquece o Jerint quando o jogador anda, para o duelo e o chamado do grupo não ficarem recusados.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D554A455202")]
public class SaidaDoJerint : IWalkRequestValidationPlugIn
{
    public ValueTask ValidateWalkRequestAsync(Player player, Memory<WalkingStep> steps, WalkRequestValidationArgs eventArgs)
    {
        if (player.OpenedNpc?.Definition.NpcWindow == NpcWindow.JerintGaionEvententry)
        {
            player.OpenedNpc = null;
        }

        return ValueTask.CompletedTask;
    }
}
