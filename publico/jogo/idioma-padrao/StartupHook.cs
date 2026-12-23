using System.Globalization;

// O .NET executa isto antes do OpenMU (DOTNET_STARTUP_HOOKS no Dockerfile). O nome da classe e o do método são exigidos por ele.
// Sem isto, o painel volta para o inglês nas partes que se atualizam sozinhas (jogadores online, estado dos servidores).
// Só muda o idioma dos textos: números, datas e as mensagens aos jogadores, que seguem o idioma da conta, ficam como estavam.
internal static class StartupHook
{
    public static void Initialize() => CultureInfo.DefaultThreadCurrentUICulture = CultureInfo.GetCultureInfo("pt");
}
