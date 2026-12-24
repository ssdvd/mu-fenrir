// Login que só aceita o cliente da versão publicada. O OpenMU recebe o serial do cliente e não confere.
// O serial de cada versão está no manifesto do launcher (versao.json), que entra na imagem junto com este plugin.
namespace Fenrir.Trava;

using System.ComponentModel.DataAnnotations;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using MUnique.OpenMU.GameLogic;
using MUnique.OpenMU.GameLogic.Views.Login;
using MUnique.OpenMU.GameServer;
using MUnique.OpenMU.GameServer.MessageHandler;
using MUnique.OpenMU.GameServer.MessageHandler.Login;
using MUnique.OpenMU.Network.Packets.ClientToServer;
using MUnique.OpenMU.Network.PlugIns;
using MUnique.OpenMU.PlugIns;

[PlugIn]
[Display(Name = "Trava de versão do cliente", Description = "Recusa o login de clientes com versão diferente da publicada.")]
[Guid("7C0C1E52-54D3-4C0B-9E9E-4D5552414C48")]
[BelongsToGroup(0xF1)]
[MinimumClient(106, 3, ClientLanguage.English)]
public class TravaDeVersao : ISubPacketHandlerPlugIn
{
    private const int TamanhoMinimo = 60;
    private static readonly (string Versao, byte[] Serial) Esperado = Ler();
    private readonly LogInHandlerPlugIn _original = new();

    public bool IsEncryptionExpected => true;

    public byte Key => LoginLongPassword.SubCode;

    public async ValueTask HandlePacketAsync(Player player, Memory<byte> packet)
    {
        if (packet.Length >= TamanhoMinimo && Confere(packet))
        {
            SoParaVip.Exigir(player.GameContext);
            await Fila.EntrarAsync(player, () => this._original.HandlePacketAsync(player, packet)).ConfigureAwait(false);
            return;
        }

        player.Logger.LogInformation("Login recusado: cliente diferente da versão {Versao}.", Esperado.Versao);
        await player.InvokeViewPlugInAsync<IShowLoginResultPlugIn>(p => p.ShowLoginResultAsync(LoginResult.WrongVersion)).ConfigureAwait(false);
    }

    private static bool Confere(Memory<byte> packet)
        => CryptographicOperations.FixedTimeEquals(new LoginLongPassword(packet).ClientSerial, Esperado.Serial);

    private static (string Versao, byte[] Serial) Ler()
    {
        // Sem manifesto válido isto lança exceção, o plugin não funciona e ninguém entra: falha fechada, de propósito.
        using var envelope = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "plugins", "versao.json")));
        using var dados = JsonDocument.Parse(envelope.RootElement.GetProperty("dados").GetBytesFromBase64());
        var serial = Encoding.ASCII.GetBytes(dados.RootElement.GetProperty("serial").GetString()!);
        return serial.Length == 16
            ? (dados.RootElement.GetProperty("versao").GetString()!, serial)
            : throw new InvalidOperationException("serial inválido no manifesto");
    }
}
