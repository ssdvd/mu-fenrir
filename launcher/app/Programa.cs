// Um executável só: baixado do site ele instala; dentro da pasta do jogo ele atualiza e abre.
namespace Munin;

using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

internal static class Programa
{
    public const string Nome = "Munin";
    public const string Site = "https://mu-online.ssdvdlab.tech/";
    private const string Registro = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\Munin";

    public static string Eu => Path.GetFullPath(Assembly.GetExecutingAssembly().Location);

    public static string? PastaInstalada
    {
        get
        {
            using var k = Registry.CurrentUser.OpenSubKey(Registro);
            return k?.GetValue("InstallLocation") is string p && Nucleo.EhInstalacao(p) ? p : null;
        }
    }

    [STAThread]
    private static int Main(string[] args)
    {
        ServicePointManager.SecurityProtocol |= SecurityProtocolType.Tls12;
        string? Opcao(string nome) => args.SkipWhile(a => a != nome).Skip(1).FirstOrDefault();
        var origem = Opcao("--origem") ?? Site;
        if (args.Contains("--silencioso"))
        {
            return Silencioso(Opcao("--pasta") ?? Path.GetDirectoryName(Eu)!, origem, args);
        }

        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        using var unico = new Mutex(false, @"Local\Munin-launcher");
        var livre = false;
        try
        {
            livre = unico.WaitOne(TimeSpan.FromSeconds(args.Contains("--reaberto") ? 15 : 0));
        }
        catch (AbandonedMutexException)
        {
            livre = true;
        }

        if (!livre)
        {
            MessageBox.Show("O launcher já está aberto.", Nome);
            return 1;
        }

        try
        {
            var aqui = Path.GetDirectoryName(Eu)!;
            if (args.Contains("--desinstalar"))
            {
                return Desinstalar(aqui);
            }

            if (!Nucleo.EhInstalacao(aqui) && PastaInstalada is { } pasta && File.Exists(Path.Combine(pasta, Nucleo.Exe)))
            {
                unico.ReleaseMutex();
                Process.Start(Path.Combine(pasta, Nucleo.Exe), "--reaberto");
                return 0;
            }

            Application.Run(new Janela(Nucleo.EhInstalacao(aqui) ? aqui : null, origem));
            return 0;
        }
        catch (Aviso e)
        {
            MessageBox.Show(e.Message, Nome, MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return 1;
        }
    }

    /// <summary>Copia o launcher para a pasta e cria atalhos e a entrada em "Aplicativos instalados". Não pede administrador.</summary>
    public static void Registrar(string pasta, bool atalhoNaMesa)
    {
        Directory.CreateDirectory(pasta);
        var exe = Path.Combine(pasta, Nucleo.Exe);
        if (!string.Equals(exe, Eu, StringComparison.OrdinalIgnoreCase))
        {
            File.Copy(Eu, exe, true);
        }

        if (atalhoNaMesa)
        {
            CriarAtalho(Environment.SpecialFolder.DesktopDirectory, exe);
        }

        CriarAtalho(Environment.SpecialFolder.Programs, exe);
        using var k = Registry.CurrentUser.CreateSubKey(Registro);
        k.SetValue("DisplayName", Nome);
        k.SetValue("DisplayIcon", exe);
        k.SetValue("Publisher", "Projeto de fãs, sem vínculo com a Webzen");
        k.SetValue("InstallLocation", pasta);
        k.SetValue("UninstallString", $"\"{exe}\" --desinstalar");
        k.SetValue("NoModify", 1);
        k.SetValue("NoRepair", 1);
    }

    private static string Atalho(Environment.SpecialFolder onde) => Path.Combine(Environment.GetFolderPath(onde), Nome + ".lnk");

    private static void CriarAtalho(Environment.SpecialFolder onde, string exe)
    {
        dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        var atalho = shell.CreateShortcut(Atalho(onde));
        atalho.TargetPath = exe;
        atalho.WorkingDirectory = Path.GetDirectoryName(exe);
        atalho.Save();
    }

    private static int Desinstalar(string pasta)
    {
        var nucleo = new Nucleo(pasta, Site);
        if (MessageBox.Show($"Remover o {Nome} deste computador?\n\n{pasta}\n\nSua conta e seus personagens ficam no servidor.", Nome,
                MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes)
        {
            return 1;
        }

        nucleo.Desinstalar();
        File.Delete(Atalho(Environment.SpecialFolder.DesktopDirectory));
        File.Delete(Atalho(Environment.SpecialFolder.Programs));
        Registry.CurrentUser.DeleteSubKeyTree(Registro, false);
        MessageBox.Show($"{Nome} removido.", Nome);

        // O programa não apaga a si mesmo enquanto roda: um cmd apaga o exe e a pasta, se ela ficou vazia.
        Process.Start(new ProcessStartInfo("cmd.exe", $"/c ping -n 3 127.0.0.1 >nul & del \"{Eu}\" & rmdir \"{pasta}\"")
        {
            CreateNoWindow = true, UseShellExecute = false, WorkingDirectory = Path.GetTempPath(),
        });
        return 0;
    }

    /// <summary>Para testes: atualiza sem janela, sem atalhos e sem registro. --reparar e --jogar são opcionais.</summary>
    private static int Silencioso(string pasta, string origem, string[] args)
    {
        Directory.CreateDirectory(pasta);
        using var log = new StreamWriter(Path.Combine(pasta, "launcher.log"), true) { AutoFlush = true };
        var ultima = "";
        var nucleo = new Nucleo(pasta, origem)
        {
            Progresso = (etapa, _) =>
            {
                var curta = etapa.Split(':')[0];
                if (curta != ultima)
                {
                    log.WriteLine(ultima = curta);
                }
            },
        };
        try
        {
            if (nucleo.Atualizar(CancellationToken.None, args.Contains("--reparar")))
            {
                nucleo.Atualizar(CancellationToken.None, args.Contains("--reparar"), trocarLauncher: false);
            }

            if (args.Contains("--jogar"))
            {
                nucleo.Jogar(CancellationToken.None);
            }

            log.WriteLine("ok " + nucleo.VersaoInstalada);
            return 0;
        }
        catch (Exception e)
        {
            log.WriteLine("ERRO " + e.Message + (e is Aviso ? "" : "\n" + e));
            return 1;
        }
    }
}
