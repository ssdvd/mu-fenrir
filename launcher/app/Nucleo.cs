// Instalação, atualização e abertura do jogo. Sem interface: a janela e o modo silencioso usam esta classe.
namespace Fenrir;

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using Json = System.Collections.Generic.Dictionary<string, object>;

/// <summary>Problema que o jogador pode entender e resolver; a mensagem vai para a tela.</summary>
public class Aviso : Exception
{
    public Aviso(string mensagem, Exception? causa = null) : base(mensagem, causa) { }
}

public sealed class Novidade
{
    public Novidade(string versao, DateTime data, (string Nome, string[] Itens)[] grupos) => (Versao, Data, Grupos) = (versao, data, grupos);

    public string Versao { get; }

    public DateTime Data { get; }

    public (string Nome, string[] Itens)[] Grupos { get; }
}

public class Nucleo
{
    public const string Exe = "MU-Fenrir.exe";
    private const string ArquivoEstado = "mu-fenrir.json";
    private const string ChavePublica = "<RSAKeyValue><Modulus>9OlELElAL5QFCdsG2nt2q/E4SdUPsRDjIyLpAr/NBAL3na+ITVaeTYJNAoD4mgCpSBug/qJ+DzSnagj3cXct+UKKgBFK4+OuJSzxtNr3EQJfNnPvrqk6Okl/qu3h3lSYczwZrjB7f1MxkhtgpArCPdz5c5oImRUYPNS43ZeVWWPCMqoJ+KwBePxJPIURJutwvU88xxmrQv72QG5fh3LjofRbEl0swWD/Ho0/nZIxcLFw1iJkH5MvZsrndo7Tev1KHT07bhQAMOR9Br/2TW1oFeuKf/rJw+DZhOHHj3k0TP7d4lYFQe8xWwx6uUzvp0iD8qKs19ZyKq6DjJbTsYvZsg184jpM0/WOoR5BrMH6JAxZUBKtRRh5+5bR9rs+oGwbRpzB7twaEUKeR71Qa6m2rTr7tQoHeZucdRtQK6tbP3ofzHRMRx0pRX3d3PirQ3H6QEWWAgI6kUfIBkYl6GCiuxbsbIg4wrz1xx5JAYy2AoP/ckSq7TG6anRDgvhE1Gtl</Modulus><Exponent>AQAB</Exponent></RSAKeyValue>";

    private readonly string _origem;
    private readonly JavaScriptSerializer _json = new() { MaxJsonLength = 10_000_000 };
    private DateTime _conferidoEm = DateTime.MinValue;
    private Json? _manifesto;

    public Nucleo(string pasta, string origem)
    {
        Pasta = Path.GetFullPath(pasta);
        _origem = origem.TrimEnd('/') + "/";
    }

    public string Pasta { get; }

    public string Notas => (string?)_manifesto?["notas"] ?? "";

    public string VersaoInstalada => LerEstado().TryGetValue("versao", out var v) ? (string)v : "";

    /// <summary>Recebe a etapa e o progresso de 0 a 1, ou -1 quando não dá para medir.</summary>
    public Action<string, double> Progresso { get; set; } = (_, _) => { };

    /// <summary>Preenchido quando o som não pôde ser baixado. Não impede de jogar; a próxima abertura tenta de novo.</summary>
    public string AvisoDoSom { get; private set; } = "";

    public static bool EhInstalacao(string pasta) => File.Exists(Path.Combine(pasta, ArquivoEstado));

    /// <summary>Deixa a pasta igual à versão publicada. Devolve true se o launcher foi trocado e precisa reabrir.</summary>
    public bool Atualizar(CancellationToken parar, bool reparar = false, bool trocarLauncher = true)
    {
        _conferidoEm = DateTime.MinValue;
        Progresso("Procurando atualização", -1);
        Directory.CreateDirectory(Pasta);
        var m = BaixarManifesto();
        var estado = LerEstado();
        if (estado.TryGetValue("versao", out var atual) && Versao((string)m["versao"]) < Versao((string)atual))
        {
            throw new Aviso("O site respondeu com uma versão mais antiga que a sua. Tente de novo em alguns minutos.");
        }

        if (JogoAberto())
        {
            throw new Aviso("Feche o jogo antes de atualizar.");
        }

        if (trocarLauncher && TrocarLauncher((Json)m["launcher"], parar))
        {
            return true;
        }

        var instalados = estado.TryGetValue("pacotes", out var p) ? (Json)p : new Json();
        estado["pacotes"] = instalados;
        var exe = (Json)m["exe"];
        var proprios = Lista(m["arquivos"]).Select(a => (string)a["destino"])
            .Concat(new[] { (string)exe["arquivo"], (string)((Json)m["ajustes"])["arquivo"] }).Concat(Receitas().Select(r => (string)r["destino"])).ToArray();
        foreach (var pacote in Lista(m["pacotes"]))
        {
            var id = (string)pacote["id"];
            var emDia = instalados.TryGetValue(id, out var s) && (string)s == (string)pacote["sha256"];
            if (emDia && reparar)
            {
                Progresso("Conferindo " + pacote["nome"], -1);
                emDia = Inteiro(id, proprios);
            }

            if (!emDia)
            {
                estado.Remove("montado");
                InstalarPacote(pacote, instalados, estado, parar);
            }
        }

        if (reparar || !estado.ContainsKey("montado") || !GravarSerial(exe, (string)m["serial"]))
        {
            if (!Montar(parar) || !GravarSerial(exe, (string)m["serial"]))
            {
                // Arquivo original estragado ou mexido: volta aos do pacote e tenta uma única vez.
                foreach (var pacote in Lista(m["pacotes"]))
                {
                    InstalarPacote(pacote, instalados, estado, parar);
                }

                if (!Montar(parar) || !GravarSerial(exe, (string)m["serial"]))
                {
                    throw new Aviso("O programa do jogo não confere com o publicado. Seu antivírus pode ter alterado o arquivo.");
                }
            }

            estado["montado"] = true;
        }

        foreach (var a in Lista(m["arquivos"]))
        {
            var destino = Dentro((string)a["destino"]);
            if (!File.Exists(destino) || Sha(destino) != (string)a["sha256"])
            {
                Baixar(new Uri(new Uri(_origem), (string)a["origem"]).AbsoluteUri, destino, (string)a["sha256"], Convert.ToInt64(a["tamanho"]), "Atualizando arquivos", parar);
            }
        }

        AplicarAjustes((Json)m["ajustes"]);
        estado["versao"] = m["versao"];
        GravarEstado(estado);
        // Por último, com o jogo já pronto: se o som falhar, dá para jogar assim mesmo.
        BaixarAudio(m, estado, reparar, parar);
        _manifesto = m;
        _conferidoEm = DateTime.UtcNow;
        Progresso("Tudo pronto", 1);
        return false;
    }

    /// <summary>Só abre o jogo se a versão acabou de ser conferida com o site e o programa está intacto.</summary>
    public void Jogar(CancellationToken parar)
    {
        if (DateTime.UtcNow - _conferidoEm > TimeSpan.FromMinutes(5) && Atualizar(parar, trocarLauncher: false))
        {
            return;
        }

        var exe = (Json)_manifesto!["exe"];
        var caminho = Dentro((string)exe["arquivo"]);
        if (!File.Exists(caminho) || Sha(caminho) != (string)exe["sha256"])
        {
            _conferidoEm = DateTime.MinValue;
            throw new Aviso("O programa do jogo foi alterado. Use Reparar e tente de novo.");
        }

        FixarOpcoes((Json)_manifesto["ajustes"]);
        var servidor = (Json)_manifesto["servidor"];
        Process.Start(new ProcessStartInfo(caminho, $"connect /u{servidor["ip"]} /p{servidor["porta"]}") { WorkingDirectory = Pasta, UseShellExecute = false });
    }

    /// <summary>Texto curto sobre o servidor, ou nulo se o site não respondeu.</summary>
    public string? Estado()
    {
        try
        {
            using var c = new WebClient { Encoding = Encoding.UTF8 };
            var e = _json.Deserialize<Json>(c.DownloadString(_origem + "api/estado"));
            if (!(bool)e["no_ar"])
            {
                return "Servidor em manutenção";
            }

            var n = Convert.ToInt32(e["online"]);
            return n == 0 ? "Servidor no ar, ninguém online" : n == 1 ? "1 jogador online" : n + " jogadores online";
        }
        catch (Exception ex) when (ex is WebException or KeyNotFoundException or ArgumentException or InvalidOperationException)
        {
            return null;
        }
    }

    /// <summary>O que mudou em cada versão, da mais nova para a mais velha. Vazio se o site não respondeu.</summary>
    public Novidade[] Novidades()
    {
        try
        {
            using var c = new WebClient { Encoding = Encoding.UTF8, CachePolicy = new System.Net.Cache.RequestCachePolicy(System.Net.Cache.RequestCacheLevel.NoCacheNoStore) };
            string[] Itens(Json v, string grupo) => v.TryGetValue(grupo, out var l) ? ((System.Collections.IEnumerable)l).Cast<string>().ToArray() : new string[0];

            // Entrada sem data é a versão que ainda não saiu.
            return _json.Deserialize<Json[]>(c.DownloadString(_origem + "novidades.json")).Where(v => v.ContainsKey("data")).Select(v => new Novidade(
                (string)v["versao"], DateTime.ParseExact((string)v["data"], "yyyy-MM-dd", CultureInfo.InvariantCulture),
                new[] { ("Novo", Itens(v, "novo")), ("Melhorias", Itens(v, "melhorou")), ("Correções", Itens(v, "corrigido")) }.Where(g => g.Item2.Length > 0).ToArray())).ToArray();
        }
        catch (Exception ex) when (ex is WebException or KeyNotFoundException or ArgumentException or InvalidOperationException or InvalidCastException or FormatException)
        {
            return new Novidade[0];
        }
    }

    /// <summary>Apaga a instalação. Só age em pasta que tem o nosso arquivo de estado.</summary>
    public void Desinstalar()
    {
        if (!EhInstalacao(Pasta))
        {
            throw new Aviso("Não há instalação do MU Fenrir nesta pasta.");
        }

        if (JogoAberto())
        {
            throw new Aviso("Feche o jogo antes de desinstalar.");
        }

        var eu = Path.GetFullPath(Process.GetCurrentProcess().MainModule!.FileName);
        foreach (var arquivo in Directory.EnumerateFiles(Pasta, "*", SearchOption.AllDirectories).Where(a => !Igual(a, eu)).ToList())
        {
            File.Delete(arquivo);
        }

        foreach (var sub in Directory.EnumerateDirectories(Pasta))
        {
            Directory.Delete(sub, true);
        }
    }

    public static string Sha(string caminho)
    {
        using var f = File.OpenRead(caminho);
        return Hex(f);
    }

    private static string Hex(Stream s)
    {
        using var sha = SHA256.Create();
        return BitConverter.ToString(sha.ComputeHash(s)).Replace("-", "").ToLowerInvariant();
    }

    private static bool Igual(string a, string b) => string.Equals(a, b, StringComparison.OrdinalIgnoreCase);

    private static Version Versao(string v) => new(v);

    private static IEnumerable<Json> Lista(object o) => ((System.Collections.IEnumerable)o).Cast<Json>();

    private Json BaixarManifesto()
    {
        string texto;
        try
        {
            using var c = new WebClient { Encoding = Encoding.UTF8, CachePolicy = new System.Net.Cache.RequestCachePolicy(System.Net.Cache.RequestCacheLevel.NoCacheNoStore) };
            texto = c.DownloadString(_origem + "atualizacao/versao.json");
        }
        catch (WebException e)
        {
            throw new Aviso("Não consegui falar com o site para conferir a versão. Veja sua internet e tente de novo.", e);
        }

        try
        {
            var envelope = _json.Deserialize<Json>(texto);
            var dados = Convert.FromBase64String((string)envelope["dados"]);
            using var rsa = RSA.Create();
            rsa.FromXmlString(ChavePublica);
            if (rsa.VerifyData(dados, Convert.FromBase64String((string)envelope["assinatura"]), HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1))
            {
                return _json.Deserialize<Json>(Encoding.UTF8.GetString(dados));
            }
        }
        catch (Exception e) when (e is FormatException or ArgumentException or KeyNotFoundException or InvalidOperationException or CryptographicException)
        {
            throw new Aviso("A lista de atualização chegou estragada. Tente de novo em alguns minutos.", e);
        }

        throw new Aviso("A lista de atualização não foi assinada pela equipe do servidor. Por segurança, nada foi instalado.");
    }

    private bool TrocarLauncher(Json l, CancellationToken parar)
    {
        var instalado = Path.Combine(Pasta, Exe);
        var antigo = instalado + ".antigo";
        try
        {
            File.Delete(antigo);
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException)
        {
            // o processo anterior ainda está fechando; sai na próxima vez
        }

        if (File.Exists(instalado) && Sha(instalado) == (string)l["sha256"])
        {
            return false;
        }

        var novo = instalado + ".novo";
        Baixar(new Uri(new Uri(_origem), (string)l["origem"]).AbsoluteUri, novo, (string)l["sha256"], Convert.ToInt64(l["tamanho"]), "Atualizando o launcher", parar);
        if (File.Exists(instalado))
        {
            File.Delete(antigo);
            File.Move(instalado, antigo); // o Windows deixa renomear um programa aberto, só não deixa apagar
        }

        File.Move(novo, instalado);
        return true;
    }

    private void InstalarPacote(Json pacote, Json instalados, Json estado, CancellationToken parar)
    {
        var id = (string)pacote["id"];
        var tamanho = Convert.ToInt64(pacote["tamanho"]);
        var livre = new DriveInfo(Path.GetPathRoot(Pasta)!).AvailableFreeSpace;
        if (livre < tamanho * 3)
        {
            throw new Aviso($"Falta espaço em disco: libere pelo menos {tamanho * 3 / 1_000_000_000.0:0.0} GB em {Path.GetPathRoot(Pasta)}.");
        }

        var baixado = Path.Combine(Pasta, "baixados", id + ".tar.gz");
        Baixar(new Uri(new Uri(_origem), (string)pacote["url"]).AbsoluteUri, baixado, (string)pacote["sha256"], tamanho, "Baixando " + pacote["nome"], parar);

        // Enquanto extrai, o pacote não conta como instalado: se cair no meio, refaz.
        instalados.Remove(id);
        GravarEstado(estado);
        var pular = pacote.TryGetValue("pular", out var x) ? ((System.Collections.IEnumerable)x).Cast<string>().ToArray() : new string[0];
        Extrair(baixado, id, pular, "Instalando " + pacote["nome"], parar);
        instalados[id] = pacote["sha256"];
        GravarEstado(estado);
        File.Delete(baixado);
    }

    private void Baixar(string url, string destino, string sha, long tamanho, string etapa, CancellationToken parar)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(destino)!);
        var parcial = destino + ".parcial";
        if (File.Exists(destino) && new FileInfo(destino).Length == tamanho && Sha(destino) == sha)
        {
            return;
        }

        for (var tentativa = 1; ; tentativa++)
        {
            try
            {
                BaixarParte(url, parcial, tamanho, etapa, parar);
                Progresso("Conferindo o que foi baixado", -1);
                if (Sha(parcial) == sha)
                {
                    File.Delete(destino);
                    File.Move(parcial, destino);
                    return;
                }

                File.Delete(parcial);
                throw new IOException("o arquivo baixado não confere");
            }
            catch (Exception e) when (e is WebException or IOException && !parar.IsCancellationRequested)
            {
                if (tentativa == 5)
                {
                    throw new Aviso("O download falhou várias vezes. O que já baixou foi guardado: tente de novo mais tarde.", e);
                }

                Progresso("A conexão caiu, tentando de novo", -1);
                parar.WaitHandle.WaitOne(TimeSpan.FromSeconds(2 * tentativa));
                parar.ThrowIfCancellationRequested();
            }
        }
    }

    private void BaixarParte(string url, string parcial, long tamanho, string etapa, CancellationToken parar)
    {
        var feito = File.Exists(parcial) ? new FileInfo(parcial).Length : 0;
        if (feito == tamanho)
        {
            return;
        }

        if (feito > tamanho)
        {
            File.Delete(parcial);
            feito = 0;
        }

        var pedido = (HttpWebRequest)WebRequest.Create(url);
        pedido.UserAgent = "MU-Fenrir";
        pedido.ReadWriteTimeout = pedido.Timeout = 30_000;
        if (feito > 0)
        {
            pedido.AddRange(feito); // continua de onde parou
        }

        using var resposta = (HttpWebResponse)pedido.GetResponse();
        var continua = resposta.StatusCode == HttpStatusCode.PartialContent;
        feito = continua ? feito : 0;
        using var entrada = resposta.GetResponseStream();
        using var saida = new FileStream(parcial, continua ? FileMode.Append : FileMode.Create);
        var bloco = new byte[256 * 1024];
        var relogio = Stopwatch.StartNew();
        long nesta = 0;
        var aviso = 0L;
        for (int n; (n = entrada.Read(bloco, 0, bloco.Length)) > 0;)
        {
            parar.ThrowIfCancellationRequested();
            saida.Write(bloco, 0, n);
            feito += n;
            nesta += n;
            if (feito > tamanho)
            {
                throw new IOException("o servidor mandou dados demais");
            }

            if (relogio.ElapsedMilliseconds - aviso > 150)
            {
                aviso = relogio.ElapsedMilliseconds;
                Progresso($"{etapa}: {feito / 1e6:0} de {tamanho / 1e6:0} MB, {nesta / 1e6 / relogio.Elapsed.TotalSeconds:0.0} MB/s", (double)feito / tamanho);
            }
        }

        if (feito != tamanho)
        {
            throw new IOException("o download terminou antes da hora");
        }
    }

    /// <summary>Busca sons e músicas dentro do zip do cliente oficial da Webzen, só os trechos que faltam.</summary>
    private void BaixarAudio(Json m, Json estado, bool reparar, CancellationToken parar)
    {
        AvisoDoSom = "";
        if (!m.TryGetValue("audio", out var a) || (!reparar && estado.TryGetValue("audio", out var feito) && (string)feito == (string)((Json)a)["sha256"]))
        {
            return;
        }

        // Enquanto baixa, o som não conta como instalado: se falhar, a próxima abertura confere de novo.
        var audio = (Json)a;
        estado.Remove("audio");
        GravarEstado(estado);
        try
        {
            var lista = Path.Combine(Pasta, "baixados", "audio.json");
            Baixar(new Uri(new Uri(_origem), (string)audio["origem"]).AbsoluteUri, lista, (string)audio["sha256"], Convert.ToInt64(audio["tamanho"]), "Atualizando lista de sons", parar);
            var fonte = _json.Deserialize<Json>(File.ReadAllText(lista));
            Progresso("Conferindo sons e músicas", -1);
            var faltam = ((System.Collections.IEnumerable)fonte["arquivos"]).Cast<System.Collections.IEnumerable>().Select(x => new Trecho(x.Cast<object>().ToArray(), Dentro))
                .Where(t => !File.Exists(t.Destino) || new FileInfo(t.Destino).Length != t.Tamanho || Sha(t.Destino) != t.Sha256).OrderBy(t => t.Inicio).ToList();
            if (new DriveInfo(Path.GetPathRoot(Pasta)!).AvailableFreeSpace < faltam.Sum(t => t.Tamanho) + 50_000_000)
            {
                throw new IOException("falta espaço em disco para os sons");
            }

            long total = faltam.Sum(t => t.Fim - t.Inicio), antes = total;
            for (var falhas = 0; faltam.Count > 0;)
            {
                try
                {
                    BaixarTrechos((string)fonte["url"], Convert.ToInt64(fonte["tamanho"]), faltam, total, parar);
                }
                catch (Exception e) when (e is WebException or IOException && !parar.IsCancellationRequested)
                {
                    // Cada arquivo pronto sai da lista, então a nova tentativa continua de onde parou.
                    var resta = faltam.Sum(t => t.Fim - t.Inicio);
                    falhas = resta < antes ? 1 : falhas + 1;
                    antes = resta;
                    if (falhas == 3)
                    {
                        throw;
                    }

                    parar.WaitHandle.WaitOne(TimeSpan.FromSeconds(2 * falhas));
                    parar.ThrowIfCancellationRequested();
                }
            }

            estado["audio"] = audio["sha256"];
            GravarEstado(estado);
        }
        catch (Exception e) when (e is Aviso or WebException or IOException or InvalidDataException or UnauthorizedAccessException && !parar.IsCancellationRequested)
        {
            AvisoDoSom = "Parte dos sons não baixou agora. Dá para jogar assim; tento de novo na próxima vez.";
            Progresso(AvisoDoSom, -1);
        }
    }

    /// <summary>Baixa em um pedido os arquivos vizinhos do começo da lista e tira dela cada um que ficou pronto.</summary>
    private void BaixarTrechos(string url, long tamanhoDoZip, List<Trecho> faltam, long total, CancellationToken parar)
    {
        var juntos = 1;
        while (juntos < faltam.Count && faltam[juntos].Inicio - faltam[juntos - 1].Fim <= 256 * 1024)
        {
            juntos++;
        }

        var pedido = (HttpWebRequest)WebRequest.Create(url);
        pedido.UserAgent = "MU-Fenrir";
        pedido.ReadWriteTimeout = pedido.Timeout = 20_000;
        pedido.AddRange(faltam[0].Inicio, faltam[juntos - 1].Fim - 1);
        using var resposta = (HttpWebResponse)pedido.GetResponse();
        if (resposta.StatusCode != HttpStatusCode.PartialContent || !(resposta.Headers["Content-Range"] ?? "").EndsWith("/" + tamanhoDoZip))
        {
            pedido.Abort();
            throw new IOException("o arquivo da Webzen mudou");
        }

        var concluido = false;
        try
        {
            using var rede = new BufferedStream(resposta.GetResponseStream(), 1 << 16);
            var posicao = faltam[0].Inicio;
            var relogio = Stopwatch.StartNew();
            for (; juntos > 0; juntos--)
            {
                var t = faltam[0];
                Pular(rede, t.Inicio - posicao, parar);
                var bruto = new byte[t.Fim - t.Inicio];
                for (int feito = 0, n; feito < bruto.Length; feito += n)
                {
                    parar.ThrowIfCancellationRequested();
                    if ((n = rede.Read(bruto, feito, Math.Min(bruto.Length - feito, 1 << 16))) == 0)
                    {
                        throw new IOException("a conexão terminou antes da hora");
                    }

                    if (relogio.ElapsedMilliseconds > 150)
                    {
                        relogio.Restart();
                        var baixado = total - faltam.Sum(f => f.Fim - f.Inicio) + feito;
                        Progresso($"Baixando sons e músicas: {baixado / 1e6:0} de {total / 1e6:0} MB", (double)baixado / total);
                    }
                }

                posicao = t.Fim;
                t.Gravar(bruto);
                faltam.RemoveAt(0);
            }

            concluido = true;
        }
        finally
        {
            if (!concluido)
            {
                pedido.Abort(); // sem isso o .NET leria o resto da resposta antes de fechar
            }
        }
    }

    private static void Pular(Stream s, long quanto, CancellationToken parar)
    {
        var bloco = new byte[1 << 16];
        for (int n; quanto > 0; quanto -= n)
        {
            parar.ThrowIfCancellationRequested();
            if ((n = s.Read(bloco, 0, (int)Math.Min(bloco.Length, quanto))) == 0)
            {
                throw new IOException("a conexão terminou antes da hora");
            }
        }
    }

    /// <summary>Um áudio dentro do zip, do cabeçalho dele até o do próximo arquivo.</summary>
    private sealed class Trecho
    {
        private readonly int _compactado;

        public Trecho(object[] campos, Func<string, string> dentro)
        {
            var nome = (string)campos[0];
            Destino = dentro(nome);
            var permitido = new[] { "Data/Sound/", "Data/Music/" }.Any(p => Destino.StartsWith(dentro(p), StringComparison.OrdinalIgnoreCase))
                && new[] { ".wav", ".mp3", ".ogg" }.Contains(Path.GetExtension(Destino).ToLowerInvariant());
            Inicio = Convert.ToInt64(campos[1]);
            Fim = Convert.ToInt64(campos[2]);
            _compactado = Convert.ToInt32(campos[3]);
            Tamanho = Convert.ToInt32(campos[4]);
            Sha256 = (string)campos[5];
            if (!permitido || Fim - Inicio is < 30 or > 50_000_000 || Tamanho is < 0 or > 50_000_000)
            {
                throw new InvalidDataException("a lista de sons tem um arquivo inesperado: " + nome);
            }
        }

        public string Destino { get; }

        public long Inicio { get; }

        public long Fim { get; }

        public int Tamanho { get; }

        public string Sha256 { get; }

        /// <summary>Descompacta, confere e só então põe no lugar.</summary>
        public void Gravar(byte[] bruto)
        {
            // Cabeçalho do zip: 30 bytes, com o tamanho do nome e do campo extra nos quatro últimos.
            var dados = 30 + BitConverter.ToUInt16(bruto, 26) + BitConverter.ToUInt16(bruto, 28);
            var pronto = new byte[Tamanho];
            if (BitConverter.ToUInt32(bruto, 0) != 0x04034B50 || dados + _compactado > bruto.Length)
            {
                throw new InvalidDataException("o arquivo da Webzen não confere com a lista");
            }

            using (var solto = new DeflateStream(new MemoryStream(bruto, dados, _compactado), CompressionMode.Decompress))
            {
                if (!LerTudo(solto, pronto, Tamanho) || solto.ReadByte() != -1 || Hex(new MemoryStream(pronto)) != Sha256)
                {
                    throw new InvalidDataException("um som chegou diferente do esperado");
                }
            }

            Directory.CreateDirectory(Path.GetDirectoryName(Destino)!);
            File.WriteAllBytes(Destino + ".novo", pronto);
            File.Delete(Destino);
            File.Move(Destino + ".novo", Destino);
        }
    }

    /// <summary>Leitor mínimo de .tar.gz (ustar, GNU e pax). Ignora links e recusa caminho para fora da pasta.</summary>
    private void Extrair(string origem, string id, string[] pular, string etapa, CancellationToken parar)
    {
        using var bruto = File.OpenRead(origem);
        using var gz = new GZipStream(bruto, CompressionMode.Decompress);
        using var tar = new BufferedStream(gz, 1 << 20);
        var cabeca = new byte[512];
        var bloco = new byte[256 * 1024];
        var indice = new StringBuilder();
        string? nomeLongo = null;
        var aviso = Stopwatch.StartNew();
        while (LerTudo(tar, cabeca, 512) && cabeca.Any(b => b != 0))
        {
            parar.ThrowIfCancellationRequested();
            var tamanho = Octal(cabeca, 124, 12);
            var tipo = (char)cabeca[156];
            var resto = (512 - (tamanho % 512)) % 512;
            if (tipo is 'L' or 'x' or 'g')
            {
                var meta = new byte[tamanho];
                Exigir(LerTudo(tar, meta, meta.Length) && LerTudo(tar, bloco, (int)resto));
                nomeLongo = tipo == 'L' ? Texto(meta, 0, meta.Length) : tipo == 'x' ? CaminhoPax(meta) ?? nomeLongo : nomeLongo;
                continue;
            }

            var prefixo = Texto(cabeca, 257, 5) == "ustar" && cabeca[262] == 0 ? Texto(cabeca, 345, 155) : "";
            var nome = nomeLongo ?? (prefixo.Length > 0 ? prefixo + "/" : "") + Texto(cabeca, 0, 100);
            nomeLongo = null;
            nome = nome.StartsWith("./") ? nome.Substring(2) : nome;
            if (tipo is '0' or '\0' && nome.Length > 0 && !nome.EndsWith("/"))
            {
                var destino = Dentro(nome);
                var querido = !pular.Any(f => nome.EndsWith(f, StringComparison.OrdinalIgnoreCase));
                Directory.CreateDirectory(Path.GetDirectoryName(destino)!);
                using (var saida = querido ? File.Create(destino) : Stream.Null)
                {
                    for (var falta = tamanho; falta > 0;)
                    {
                        var n = tar.Read(bloco, 0, (int)Math.Min(bloco.Length, falta));
                        Exigir(n > 0);
                        saida.Write(bloco, 0, n);
                        falta -= n;
                    }
                }

                if (querido)
                {
                    indice.Append(tamanho).Append('|').Append(nome).Append('\n');
                }
            }
            else
            {
                Exigir(tamanho == 0);
            }

            Exigir(LerTudo(tar, bloco, (int)resto));
            if (aviso.ElapsedMilliseconds > 150)
            {
                aviso.Restart();
                Progresso(etapa, (double)bruto.Position / bruto.Length);
            }
        }

        File.WriteAllText(Path.Combine(Pasta, "baixados", id + ".indice"), indice.ToString());
    }

    private bool Inteiro(string id, string[] ignorar)
    {
        var indice = Path.Combine(Pasta, "baixados", id + ".indice");
        return File.Exists(indice) && File.ReadLines(indice).Select(l => l.Split(new[] { '|' }, 2)).Where(l => !ignorar.Contains(l[1]))
            .All(l => new FileInfo(Dentro(l[1])) is { Exists: true } f && f.Length == long.Parse(l[0]));
    }

    private Json[] Receitas()
    {
        var arquivo = Path.Combine(Pasta, "fenrir", "receitas.json");
        return File.Exists(arquivo) ? Lista(new JavaScriptSerializer { MaxJsonLength = 50_000_000 }.DeserializeObject(File.ReadAllText(arquivo))).ToArray() : new Json[0];
    }

    /// <summary>
    /// Monta os arquivos que partem do cliente original: programa com os nossos textos, tema das telas e missões.
    /// Cada receita alterna trechos do original com trechos nossos. Devolve false se falta um original.
    /// </summary>
    private bool Montar(CancellationToken parar)
    {
        Progresso("Preparando telas e textos", -1);
        foreach (var r in Receitas())
        {
            parar.ThrowIfCancellationRequested();
            var destino = Dentro((string)r["destino"]);
            var original = Original((string)r["origem"], (string)r["sha256_origem"], (string)r["origem"] == (string)r["destino"]);
            if (original is null)
            {
                return false;
            }

            var saida = new MemoryStream();
            foreach (var passo in (System.Collections.IEnumerable)r["passos"])
            {
                if (passo is string nosso)
                {
                    var b = Convert.FromBase64String(nosso);
                    saida.Write(b, 0, b.Length);
                }
                else
                {
                    var trecho = ((System.Collections.IEnumerable)passo).Cast<object>().Select(n => Convert.ToInt32(n)).ToArray();
                    saida.Write(original, trecho[0], trecho[1]);
                }
            }

            saida.Position = 0;
            if (Hex(saida) != (string)r["sha256"])
            {
                return false;
            }

            Directory.CreateDirectory(Path.GetDirectoryName(destino)!);
            File.WriteAllBytes(destino + ".novo", saida.ToArray());
            File.Delete(destino);
            File.Move(destino + ".novo", destino);
        }

        return true;
    }

    /// <summary>Lê o arquivo original. Se a receita grava por cima dele, guarda uma cópia para a próxima versão.</summary>
    private byte[]? Original(string relativo, string sha, bool guardar)
    {
        var copia = Dentro("originais/" + relativo);
        foreach (var caminho in new[] { Dentro(relativo), copia })
        {
            if (!File.Exists(caminho))
            {
                continue;
            }

            var dados = File.ReadAllBytes(caminho);
            if (Hex(new MemoryStream(dados)) == sha)
            {
                if (guardar && caminho != copia)
                {
                    Directory.CreateDirectory(Path.GetDirectoryName(copia)!);
                    File.WriteAllBytes(copia, dados);
                }

                return dados;
            }
        }

        return null;
    }

    private bool GravarSerial(Json exe, string serial)
    {
        var caminho = Dentro((string)exe["arquivo"]);
        if (!File.Exists(caminho))
        {
            return false;
        }

        if (Sha(caminho) == (string)exe["sha256"])
        {
            return true;
        }

        var dados = File.ReadAllBytes(caminho);
        var posicao = Convert.ToInt32(exe["posicao"]);
        if (dados.Length < posicao + serial.Length)
        {
            return false;
        }

        Encoding.ASCII.GetBytes(serial).CopyTo(dados, posicao);
        if (Hex(new MemoryStream(dados)) != (string)exe["sha256"])
        {
            return false;
        }

        File.WriteAllBytes(caminho + ".novo", dados);
        File.Delete(caminho);
        File.Move(caminho + ".novo", caminho);
        return true;
    }

    /// <summary>Muda chaves do modelo de configuração. "Seção/Chave" vale para chave que o modelo não tem.</summary>
    private void AplicarAjustes(Json ajustes)
    {
        MudarChaves(Dentro((string)ajustes["arquivo"]), (Json)ajustes["valores"]);
        FixarOpcoes(ajustes);
    }

    /// <summary>Volta ao padrão, na configuração do jogador, as opções que saíram da janela do jogo. O resto fica como está.</summary>
    private static void FixarOpcoes(Json ajustes)
    {
        if (!ajustes.TryGetValue("fixos", out var fixos))
        {
            return;
        }

        var nome = (string)((Json)ajustes["valores"])["Name"];
        var caminho = Path.Combine(Environment.ExpandEnvironmentVariables("%APPDATA%"), "MuMain", nome, "config.ini");
        try
        {
            if (File.Exists(caminho))
            {
                MudarChaves(caminho, (Json)fixos);
            }
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException)
        {
            // Arquivo em uso ou protegido: não impede de jogar; a próxima abertura tenta de novo.
        }
    }

    /// <summary>Só grava se algo mudou. Lê byte a byte (Latin-1) para não estragar o que não conhece.</summary>
    private static void MudarChaves(string caminho, Json valores)
    {
        var latin = Encoding.GetEncoding(28591);
        var antes = File.ReadAllText(caminho, latin);
        var linhas = antes.Replace("\r\n", "\n").Split('\n').ToList();
        foreach (var valor in valores)
        {
            var chave = valor.Key.Split('/').Last();
            var nova = chave + "=" + valor.Value;
            var i = linhas.FindIndex(l => l.StartsWith(chave + "=", StringComparison.OrdinalIgnoreCase));
            if (i >= 0)
            {
                linhas[i] = nova;
            }
            else if (valor.Key != chave)
            {
                var secao = "[" + valor.Key.Split('/')[0] + "]";
                var s = linhas.FindIndex(l => l.Trim().Equals(secao, StringComparison.OrdinalIgnoreCase));
                if (s < 0)
                {
                    linhas.Insert(0, secao);
                    s = 0;
                }

                linhas.Insert(s + 1, nova);
            }
        }

        var depois = string.Join("\r\n", linhas);
        if (depois != antes)
        {
            File.WriteAllText(caminho + ".novo", depois, latin);
            File.Delete(caminho);
            File.Move(caminho + ".novo", caminho);
        }
    }

    private bool JogoAberto() => Process.GetProcessesByName("Main").Any(p =>
    {
        try
        {
            return Igual(p.MainModule!.FileName, Dentro("Main.exe"));
        }
        catch (Exception e) when (e is System.ComponentModel.Win32Exception or InvalidOperationException)
        {
            return false;
        }
    });

    private string Dentro(string relativo)
    {
        var caminho = Path.GetFullPath(Path.Combine(Pasta, relativo.Replace('/', '\\')));
        return caminho.StartsWith(Pasta.TrimEnd('\\') + "\\", StringComparison.OrdinalIgnoreCase)
            ? caminho : throw new Aviso("O pacote tem um arquivo fora da pasta do jogo. Nada mais foi instalado.");
    }

    private Json LerEstado()
    {
        try
        {
            return _json.Deserialize<Json>(File.ReadAllText(Path.Combine(Pasta, ArquivoEstado))) ?? new Json();
        }
        catch (Exception e) when (e is IOException or ArgumentException or InvalidOperationException)
        {
            return new Json();
        }
    }

    private void GravarEstado(Json estado) => File.WriteAllText(Path.Combine(Pasta, ArquivoEstado), _json.Serialize(estado));

    private static void Exigir(bool ok)
    {
        if (!ok)
        {
            throw new Aviso("O pacote baixado está incompleto. Use Reparar.");
        }
    }

    private static bool LerTudo(Stream s, byte[] destino, int quanto)
    {
        for (int feito = 0, n; feito < quanto; feito += n)
        {
            if ((n = s.Read(destino, feito, quanto - feito)) == 0)
            {
                return false;
            }
        }

        return true;
    }

    private static string Texto(byte[] b, int inicio, int max)
    {
        var fim = Array.IndexOf(b, (byte)0, inicio, max);
        return Encoding.UTF8.GetString(b, inicio, (fim < 0 ? inicio + max : fim) - inicio);
    }

    private static long Octal(byte[] b, int inicio, int max) => Convert.ToInt64("0" + Texto(b, inicio, max).Trim(), 8);

    private static string? CaminhoPax(byte[] meta) => Encoding.UTF8.GetString(meta).Split('\n')
        .Select(l => l.Substring(l.IndexOf(' ') + 1)).Where(l => l.StartsWith("path=")).Select(l => l.Substring(5)).LastOrDefault();
}
