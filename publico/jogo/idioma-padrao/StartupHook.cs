using System.Globalization;
using System.IO;
using System;
using System.Runtime.Loader;

// O .NET executa isto antes do OpenMU (DOTNET_STARTUP_HOOKS no Dockerfile). O nome da classe e o do método são exigidos por ele.
// Sem isto, o painel volta para o inglês nas partes que se atualizam sozinhas (jogadores online, estado dos servidores).
// Só muda o idioma dos textos: números, datas e as mensagens aos jogadores, que seguem o idioma da conta, ficam como estavam.
internal static class StartupHook
{
    public static void Initialize()
    {
        CultureInfo.DefaultThreadCurrentUICulture = CultureInfo.GetCultureInfo("pt");

        // O .NET não procura sozinho uma biblioteca que não veio com o OpenMU. Só ensina onde está a do mercado; quem a carrega é o ASP.NET.
        AssemblyLoadContext.Default.Resolving += (contexto, nome) => nome.Name == "Fenrir.Mercado"
            ? contexto.LoadFromAssemblyPath(Path.Combine(AppContext.BaseDirectory, "Fenrir.Mercado.dll")) : null;
    }
}
