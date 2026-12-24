// /fase: mostra ou muda a fase de itens. As regras ficam no banco (publico/backup/fases.sql) e as listas no fases.json.
namespace Fenrir.Mercado;

using System.ComponentModel.DataAnnotations;
using System.Runtime.InteropServices;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.DataModel.Entities;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands;
using MUnique.OpenMU.GameLogic.PlugIns.ChatCommands.Arguments;
using MUnique.OpenMU.PlugIns;
using Npgsql;

public class FaseArgs : ArgumentsBase
{
    [Argument("fase", false)]
    public int Fase { get; set; }
}

[PlugIn]
[Display(Name = "Comando /fase", Description = "Mostra a fase de itens do servidor. Com um número, muda a fase; vale quando o jogo reiniciar.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414C70")]
[ChatCommandHelp("/fase", typeof(FaseArgs), CharacterStatus.GameMaster)]
public class FasePlugIn : IChatCommandPlugIn
{
    public string Key => "/fase";

    public CharacterStatus MinCharacterStatusRequirement => CharacterStatus.GameMaster;

    public async ValueTask HandleCommandAsync(Player player, string command)
    {
        string resposta;
        try
        {
            // O painel da tecla J pode mandar "fase=2"; digitado, vem só o número.
            var campo = command.Split(' ', StringSplitOptions.RemoveEmptyEntries).Skip(1).FirstOrDefault()?.Replace("fase=", string.Empty);
            if (string.IsNullOrEmpty(campo))
            {
                resposta = await Banco.PedirAsync("select fases.mostrar()").ConfigureAwait(false);
            }
            else if (int.TryParse(campo, out var fase))
            {
                resposta = await Banco.PedirAsync(
                    "select fases.aplicar($1, $2)",
                    new NpgsqlParameter { Value = fase },
                    new NpgsqlParameter { Value = player.Name }).ConfigureAwait(false);
                player.Logger.LogInformation("Fase de itens: {Personagem} pediu a {Fase}: {Resposta}", player.Name, fase, resposta);
            }
            else
            {
                resposta = "Use: /fase para ver ou /fase número para mudar";
            }
        }
        catch (Recusa e)
        {
            resposta = e.Message;
        }
        catch (Exception e)
        {
            player.Logger.LogError(e, "Falha no comando /fase.");
            resposta = "Não deu para mudar a fase. Confira com /fase antes de repetir.";
        }

        foreach (var linha in resposta.Split('\n'))
        {
            await player.ShowBlueMessageAsync(linha).ConfigureAwait(false);
        }
    }
}
