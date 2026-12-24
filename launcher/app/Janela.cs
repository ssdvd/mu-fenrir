namespace Fenrir;

using System;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

/// <summary>Cores e letra, iguais às do site.</summary>
internal static class Tema
{
    public static readonly Color Noite = Color.FromArgb(0x07, 0x09, 0x0f);
    public static readonly Color PainelAlto = Color.FromArgb(0x18, 0x1e, 0x2b);
    public static readonly Color Linha = Color.FromArgb(0x26, 0x2e, 0x3e);
    public static readonly Color Borda = Color.FromArgb(0x6b, 0x76, 0x8c);
    public static readonly Color Osso = Color.FromArgb(0xf1, 0xed, 0xe6);
    public static readonly Color Texto = Color.FromArgb(0xcc, 0xd2, 0xdc);
    public static readonly Color Suave = Color.FromArgb(0x98, 0xa2, 0xb4);
    public static readonly Color Fogo = Color.FromArgb(0xcc, 0x3a, 0x20);
    public static readonly Color FogoEscuro = Color.FromArgb(0xb4, 0x30, 0x19);
    public static readonly Color FogoClaro = Color.FromArgb(0xe0, 0x4a, 0x2c);
    public static readonly Color Brasa = Color.FromArgb(0xff, 0x8a, 0x5c);
    public static readonly Color Ouro = Color.FromArgb(0xe6, 0xbb, 0x6a);
    public static readonly Color Raio = Color.FromArgb(0x8d, 0xb8, 0xff);
    public static readonly Color Vivo = Color.FromArgb(0x5f, 0xd4, 0x9b);
    public static readonly Color Erro = Color.FromArgb(0xff, 0x8d, 0x72);

    private static readonly PrivateFontCollection Colecao = new();
    private static readonly FontFamily? Familia = Carregar();

    /// <summary>A letra vai dentro do programa. Se o Windows recusar, vale a do sistema.</summary>
    public static Font Letra(float tamanho, bool forte = false)
        => Familia is null ? new Font("Segoe UI", tamanho, forte ? FontStyle.Bold : FontStyle.Regular) : new Font(Familia, tamanho, forte ? FontStyle.Bold : FontStyle.Regular);

    public static GraphicsPath Cantos(Rectangle r, int raio)
    {
        var p = new GraphicsPath();
        p.AddArc(r.X, r.Y, raio * 2, raio * 2, 180, 90);
        p.AddArc(r.Right - (raio * 2), r.Y, raio * 2, raio * 2, 270, 90);
        p.AddArc(r.Right - (raio * 2), r.Bottom - (raio * 2), raio * 2, raio * 2, 0, 90);
        p.AddArc(r.X, r.Bottom - (raio * 2), raio * 2, raio * 2, 90, 90);
        p.CloseFigure();
        return p;
    }

    private static FontFamily? Carregar()
    {
        try
        {
            foreach (var nome in new[] { "figtree-400.ttf", "figtree-700.ttf" })
            {
                using var s = Assembly.GetExecutingAssembly().GetManifestResourceStream(nome)!;
                var dados = new byte[s.Length];
                s.Read(dados, 0, dados.Length);

                // Não se libera: as duas APIs leem dessa memória enquanto o programa roda. O GDI é quem escreve na tela, e só vê a letra por aqui.
                var memoria = Marshal.AllocCoTaskMem(dados.Length);
                Marshal.Copy(dados, 0, memoria, dados.Length);
                uint quantas = 0;
                Colecao.AddMemoryFont(memoria, dados.Length);
                if (AddFontMemResourceEx(memoria, (uint)dados.Length, IntPtr.Zero, ref quantas) == IntPtr.Zero)
                {
                    return null;
                }
            }

            return Colecao.Families.FirstOrDefault(f => f.IsStyleAvailable(FontStyle.Regular) && f.IsStyleAvailable(FontStyle.Bold));
        }
        catch (Exception e) when (e is ExternalException or ArgumentException or IOException or NullReferenceException)
        {
            return null;
        }
    }

    [DllImport("gdi32.dll")]
    private static extern IntPtr AddFontMemResourceEx(IntPtr dados, uint tamanho, IntPtr reservado, ref uint quantas);
}

internal sealed class Barra : Control
{
    private double _valor;

    public Barra() => SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint, true);

    /// <summary>De 0 a 1, ou -1 para "trabalhando".</summary>
    public double Valor
    {
        get => _valor;
        set
        {
            _valor = value;
            AccessibleDescription = value < 0 ? "Em andamento" : $"{value:P0}";
            Invalidate();
        }
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        e.Graphics.Clear(Tema.Linha);
        using var cor = new SolidBrush(Tema.FogoClaro);
        var largura = _valor < 0 ? Width / 5 : (int)(Width * Math.Min(1, _valor));
        var x = _valor < 0 ? (int)(Environment.TickCount / 4 % (Width + largura)) - largura : 0;
        e.Graphics.FillRectangle(cor, x, 0, largura, Height);
    }
}

/// <summary>Botão liso do site: vermelho quando é a ação principal, escuro nos outros.</summary>
internal sealed class Botao : Button
{
    private readonly bool _forte;
    private readonly float _escala;
    private bool _dentro;

    public Botao(bool forte, float escala)
    {
        (_forte, _escala) = (forte, escala);
        SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint | ControlStyles.SupportsTransparentBackColor, true);
        BackColor = Color.Transparent;
        Cursor = Cursors.Hand;
        UseMnemonic = false;
    }

    protected override void OnMouseEnter(EventArgs e)
    {
        _dentro = true;
        base.OnMouseEnter(e);
    }

    protected override void OnMouseLeave(EventArgs e)
    {
        _dentro = false;
        base.OnMouseLeave(e);
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        InvokePaintBackground(this, e);
        var g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        int E(int v) => (int)Math.Round(v * _escala);
        var r = new Rectangle(E(3), E(3), Width - E(6) - 1, Height - E(6) - 1);
        using (var forma = Tema.Cantos(r, E(4)))
        using (var fundo = new SolidBrush(!Enabled ? Tema.PainelAlto : _forte ? (_dentro ? Tema.FogoEscuro : Tema.Fogo) : _dentro ? Tema.Linha : Tema.PainelAlto))
        {
            g.FillPath(fundo, forma);
            if (!_forte && Enabled)
            {
                using var borda = new Pen(Tema.Borda, _escala);
                g.DrawPath(borda, forma);
            }
        }

        if (Focused && ShowFocusCues)
        {
            using var volta = Tema.Cantos(new Rectangle(E(1), E(1), Width - E(2) - 1, Height - E(2) - 1), E(5));
            using var foco = new Pen(Tema.Raio, E(2));
            g.DrawPath(foco, volta);
        }

        TextRenderer.DrawText(g, Text, Font, ClientRectangle, !Enabled ? Tema.Suave : _forte ? Color.White : Tema.Osso, TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix);
    }
}

/// <summary>Caixa de marcar no mesmo desenho.</summary>
internal sealed class Marca : CheckBox
{
    private readonly float _escala;

    public Marca(float escala)
    {
        _escala = escala;
        SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint | ControlStyles.SupportsTransparentBackColor, true);
        BackColor = Color.Transparent;
        Cursor = Cursors.Hand;
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        InvokePaintBackground(this, e);
        var g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        int E(int v) => (int)Math.Round(v * _escala);
        var caixa = new Rectangle(E(3), (Height - E(18)) / 2, E(18), E(18));
        using (var forma = Tema.Cantos(caixa, E(3)))
        using (var fundo = new SolidBrush(Checked ? Tema.Fogo : Tema.Noite))
        using (var borda = new Pen(Focused && ShowFocusCues ? Tema.Raio : Checked ? Tema.Fogo : Tema.Borda, Focused && ShowFocusCues ? E(2) : _escala))
        {
            g.FillPath(fundo, forma);
            g.DrawPath(borda, forma);
        }

        if (Checked)
        {
            using var traco = new Pen(Color.White, 2 * _escala);
            g.DrawLines(traco, new[] { new Point(caixa.X + E(4), caixa.Y + E(9)), new Point(caixa.X + E(8), caixa.Y + E(13)), new Point(caixa.X + E(14), caixa.Y + E(5)) });
        }

        TextRenderer.DrawText(g, Text, Font, new Rectangle(E(30), 0, Width - E(30), Height), Tema.Texto, TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix | TextFormatFlags.NoPadding);
    }
}

/// <summary>Quadro com o que mudou em cada versão, por cima da arte. Rola com a roda do mouse, com as setas e pela barra.</summary>
internal sealed class Quadro : Control
{
    private static readonly System.Globalization.CultureInfo Portugues = new("pt-BR");
    private readonly float _escala;
    private readonly Font _titulo, _grupo, _corpo;
    private Novidade[] _versoes = new Novidade[0];
    private int _rolagem, _alturaTotal, _pegou = -1;
    private bool _comTeclado = true;

    public Quadro(float escala)
    {
        _escala = escala;
        _titulo = Tema.Letra(15, true);
        _grupo = Tema.Letra(10, true);
        _corpo = Tema.Letra(10);
        SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint | ControlStyles.SupportsTransparentBackColor | ControlStyles.Selectable, true);
        BackColor = Color.Transparent;
        TabStop = true;
        AccessibleName = "Novidades";
        AccessibleRole = AccessibleRole.Text;
    }

    private int Visivel => Height - E(20);

    private int Maximo => Math.Max(0, _alturaTotal - Visivel);

    public void Mostrar(Novidade[] versoes)
    {
        _versoes = versoes;
        AccessibleDescription = string.Join("\n", versoes.Select(v => $"Versão {v.Versao}, {v.Data:dd/MM/yyyy}. " + string.Join(" ", v.Grupos.Select(g => g.Nome + ": " + string.Join(" ", g.Itens)))));
        using (var g = CreateGraphics())
        {
            _alturaTotal = Desenhar(g, 0, false);
        }

        Rolar(0);
        Visible = versoes.Length > 0;
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        var g = e.Graphics;
        if (Focused && _comTeclado)
        {
            using var foco = new Pen(Tema.Raio, E(2));
            g.DrawRectangle(foco, E(1), E(1), Width - E(2) - 1, Height - E(2) - 1);
        }

        g.SetClip(new Rectangle(0, E(10), Width, Visivel));
        Desenhar(g, E(10) - _rolagem, true);
        g.ResetClip();
        if (_rolagem < Maximo)
        {
            // A última linha some aos poucos: dá para ver que tem mais embaixo.
            var fim = new Rectangle(0, E(10) + Visivel - E(48), Width - E(16), E(50));
            using var sombra = new LinearGradientBrush(new Rectangle(fim.X, fim.Y - 1, fim.Width, fim.Height + 2), Color.FromArgb(0, Tema.Noite), Tema.Noite, 90f);
            g.FillRectangle(sombra, fim);
        }

        if (Maximo > 0)
        {
            using var cor = new SolidBrush(Tema.Borda);
            g.FillRectangle(cor, Polegar());
        }
    }

    protected override void OnMouseWheel(MouseEventArgs e) => Rolar(_rolagem - Math.Sign(e.Delta) * E(48));

    // Sem foco a roda do mouse não chega aqui. A borda de foco é só para quem veio pelo teclado.
    protected override void OnMouseEnter(EventArgs e)
    {
        if (!Focused)
        {
            _comTeclado = false;
            Focus();
        }
    }

    protected override void OnMouseDown(MouseEventArgs e) => _pegou = e.X >= Width - E(18) && Maximo > 0 ? e.Y - Polegar().Y : -1;

    protected override void OnMouseUp(MouseEventArgs e) => _pegou = -1;

    protected override void OnMouseMove(MouseEventArgs e)
    {
        if (_pegou >= 0)
        {
            Rolar((e.Y - _pegou - E(10)) * Maximo / Math.Max(1, Visivel - Polegar().Height));
        }
    }

    protected override void OnGotFocus(EventArgs e) => Invalidate();

    protected override void OnLostFocus(EventArgs e)
    {
        _comTeclado = true;
        Invalidate();
    }

    protected override bool IsInputKey(Keys k) => k is Keys.Up or Keys.Down || base.IsInputKey(k);

    protected override void OnKeyDown(KeyEventArgs e)
    {
        var passo = e.KeyCode switch { Keys.Up => -E(24), Keys.Down => E(24), Keys.PageUp => -Visivel, Keys.PageDown => Visivel, Keys.Home => -_alturaTotal, Keys.End => _alturaTotal, _ => 0 };
        if (passo != 0)
        {
            Rolar(_rolagem + passo);
            e.Handled = true;
        }
    }

    private int E(int v) => (int)Math.Round(v * _escala);

    private void Rolar(int para)
    {
        _rolagem = Math.Max(0, Math.Min(Maximo, para));
        Invalidate();
    }

    private Rectangle Polegar()
    {
        var altura = Math.Max(E(24), Visivel * Visivel / Math.Max(1, _alturaTotal));
        return new Rectangle(Width - E(10), E(10) + (Visivel - altura) * _rolagem / Math.Max(1, Maximo), E(4), altura);
    }

    /// <summary>Escreve tudo a partir de y e devolve onde terminou. Sem pintar, serve para medir.</summary>
    private int Desenhar(Graphics g, int y, bool pintar)
    {
        const TextFormatFlags Quebra = TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix | TextFormatFlags.NoPadding | TextFormatFlags.PreserveGraphicsClipping;
        var largura = Width - E(28);
        int Linha(string texto, Font fonte, Color cor, int x)
        {
            var tamanho = TextRenderer.MeasureText(g, texto, fonte, new Size(largura - x, int.MaxValue), Quebra);
            if (pintar)
            {
                TextRenderer.DrawText(g, texto, fonte, new Rectangle(x, y, largura - x, tamanho.Height), cor, Quebra);
            }

            return tamanho.Height;
        }

        for (var i = 0; i < _versoes.Length; i++)
        {
            var v = _versoes[i];
            if (i > 0)
            {
                y += E(18);
                if (pintar)
                {
                    using var risco = new Pen(Tema.Linha, E(1));
                    g.DrawLine(risco, 0, y, largura, y);
                }

                y += E(16);
            }

            y += Linha("Versão " + v.Versao, _titulo, Tema.Osso, 0);
            y += Linha(v.Data.ToString("d 'de' MMMM", Portugues), _corpo, Tema.Suave, 0);
            foreach (var (nome, itens) in v.Grupos)
            {
                y += E(10);
                y += Linha(nome, _grupo, Tema.Osso, 0) + E(3);
                foreach (var item in itens)
                {
                    if (pintar)
                    {
                        using var cor = new SolidBrush(nome == "Novo" ? Tema.Brasa : nome == "Melhorias" ? Tema.Ouro : Tema.Raio);
                        g.FillEllipse(cor, E(1), y + E(6), E(6), E(6));
                    }

                    y += Linha(item, _corpo, Tema.Texto, E(16)) + E(5);
                }
            }
        }

        return y;
    }
}

internal sealed class Janela : Form
{
    private const int LarguraBase = 960, AlturaBase = 600;
    private readonly string _origem;
    private readonly float _escala;
    private readonly Image? _fundo;
    private readonly Label _texto, _servidor;
    private readonly Barra _barra;
    private readonly Quadro _novidades;
    private readonly Button _principal, _reparar, _pasta;
    private readonly CheckBox _atalho;
    private readonly System.Windows.Forms.Timer _relogio = new() { Interval = 40 };
    private readonly CancellationTokenSource _parar = new();
    private Nucleo? _nucleo;
    private string _destino;
    private Action _acao;
    private bool _ocupado;

    public Janela(string? pasta, string origem)
    {
        _origem = origem;
        _destino = pasta ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", "MU Fenrir");
        using (var g = CreateGraphics())
        {
            _escala = g.DpiX / 96f;
        }

        Text = Programa.Nome;
        AutoScaleMode = AutoScaleMode.None;
        ClientSize = new Size(E(LarguraBase), E(AlturaBase));
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;
        BackColor = Tema.Noite;
        ForeColor = Tema.Texto;
        Font = Tema.Letra(11);
        DoubleBuffered = true;
        Icon = Icon.ExtractAssociatedIcon(Programa.Eu);
        using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream("fundo.jpg"))
        {
            _fundo = s is null ? null : Ajustar(Image.FromStream(s), ClientSize);
        }

        _servidor = Rotulo("", 42, 92, 380, 24, Tema.Letra(11, true), Tema.Osso);
        _servidor.Padding = new Padding(E(14), 0, 0, 0);
        _servidor.Paint += (_, e) =>
        {
            if (_servidor.Text.Length > 0)
            {
                using var cor = new SolidBrush(_servidor.Text.Contains("manutenção") ? Tema.Erro : Tema.Vivo);
                e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
                e.Graphics.FillEllipse(cor, 0, E(6), E(9), E(9));
            }
        };
        _novidades = new Quadro(_escala) { Bounds = R(42, 130, 400, 316), Visible = false };
        _barra = new Barra { Bounds = R(42, 470, 876, 4), Visible = false, AccessibleName = "Progresso" };
        _texto = Rotulo("", 40, 492, 480, 50, Font, Tema.Texto);
        _principal = Fazer("Jogar", 720, 496, 201, true);
        _reparar = Fazer("Reparar", 574, 496, 140, false);
        _pasta = Fazer("Mudar a pasta", 544, 496, 170, false);
        _atalho = new Marca(_escala) { Text = "Criar atalho na área de trabalho", Checked = true, Bounds = R(40, 546, 380, 30), Font = Tema.Letra(10.5f) };
        Controls.AddRange(new Control[] { _servidor, _texto, _barra, _principal, _reparar, _pasta, _atalho, _novidades });
        AcceptButton = _principal;
        _principal.Click += (_, _) => _acao!();
        _reparar.Click += (_, _) => Trabalhar(() => _nucleo!.Atualizar(_parar.Token, reparar: true));
        _pasta.Click += (_, _) => EscolherPasta();
        _relogio.Tick += (_, _) =>
        {
            if (_barra.Visible && _barra.Valor < 0)
            {
                _barra.Invalidate();
            }
        };
        _relogio.Start();
        _acao = pasta is null ? Instalar : Jogar;
        MostrarInstalacao(pasta is null);
        Shown += (_, _) =>
        {
            MostrarServidor();
            MostrarNovidades();
            if (pasta is not null)
            {
                Abrir(pasta);
            }
        };
        FormClosing += (_, e) =>
        {
            if (_ocupado && MessageBox.Show(this, "Parar agora? O que já foi baixado fica guardado e continua depois.", Text, MessageBoxButtons.YesNo) != DialogResult.Yes)
            {
                e.Cancel = true;
                return;
            }

            _parar.Cancel();
        };
    }

    /// <summary>Barra de título escura, da cor da janela. Windows antigo ignora o pedido e mostra a dele.</summary>
    protected override void OnHandleCreated(EventArgs e)
    {
        base.OnHandleCreated(e);
        try
        {
            int sim = 1, cor = Tema.Noite.R | (Tema.Noite.G << 8) | (Tema.Noite.B << 16);
            DwmSetWindowAttribute(Handle, 20, ref sim, 4);
            DwmSetWindowAttribute(Handle, 35, ref cor, 4);
        }
        catch (Exception x) when (x is DllNotFoundException or EntryPointNotFoundException)
        {
            // só o visual da barra
        }
    }

    protected override void OnPaintBackground(PaintEventArgs e)
    {
        e.Graphics.Clear(Tema.Noite);
        if (_fundo is not null)
        {
            e.Graphics.DrawImageUnscaled(_fundo, 0, 0);
        }
    }

    private int E(int v) => (int)Math.Round(v * _escala);

    private Rectangle R(int x, int y, int l, int a) => new(E(x), E(y), E(l), E(a));

    private Label Rotulo(string texto, int x, int y, int l, int a, Font fonte, Color cor)
        => new() { Text = texto, Bounds = R(x, y, l, a), Font = fonte, ForeColor = cor, BackColor = Color.Transparent, UseMnemonic = false };

    private Button Fazer(string texto, int x, int y, int l, bool forte)
        => new Botao(forte, _escala) { Text = texto, Bounds = R(x, y, l, 58), Font = Tema.Letra(forte ? 15 : 11.5f, true) };

    private static Image Ajustar(Image arte, Size tamanho)
    {
        var b = new Bitmap(tamanho.Width, tamanho.Height);
        using var g = Graphics.FromImage(b);
        g.InterpolationMode = InterpolationMode.HighQualityBicubic;
        g.PixelOffsetMode = PixelOffsetMode.HighQuality;
        g.DrawImage(arte, 0, 0, tamanho.Width, tamanho.Height);
        arte.Dispose();
        return b;
    }

    private void MostrarInstalacao(bool instalando)
    {
        _pasta.Visible = _atalho.Visible = instalando;
        _reparar.Visible = !instalando;
        _principal.Text = instalando ? "Instalar" : "Jogar";
        if (instalando)
        {
            Dizer($"Vou baixar cerca de 1,2 GB e usar 1,4 GB em:\n{_destino}");
        }
    }

    private void Dizer(string texto, bool erro = false)
    {
        _texto.ForeColor = erro ? Tema.Erro : Tema.Texto;
        _texto.Text = texto;
    }

    private void EscolherPasta()
    {
        using var d = new FolderBrowserDialog { Description = "Onde instalar o jogo?", SelectedPath = Path.GetDirectoryName(_destino)! };
        if (d.ShowDialog(this) == DialogResult.OK)
        {
            _destino = Path.Combine(d.SelectedPath, "MU Fenrir");
            MostrarInstalacao(true);
        }
    }

    private void Instalar()
    {
        try
        {
            if (Directory.Exists(_destino) && !Nucleo.EhInstalacao(_destino) && Directory.EnumerateFileSystemEntries(_destino).Any(a => Path.GetFileName(a) != Nucleo.Exe && Path.GetFileName(a) != "baixados"))
            {
                throw new Aviso("Essa pasta já tem outros arquivos. Escolha outra.");
            }

            Programa.Registrar(_destino, _atalho.Checked);
        }
        catch (Exception e) when (e is Aviso or IOException or UnauthorizedAccessException)
        {
            Dizer(e is Aviso ? e.Message : "Não consegui gravar nessa pasta. Escolha outra.", true);
            return;
        }

        _acao = Jogar;
        MostrarInstalacao(false);
        Abrir(_destino);
    }

    private void Abrir(string pasta)
    {
        _nucleo = new Nucleo(pasta, _origem)
        {
            Progresso = (etapa, valor) =>
            {
                try
                {
                    BeginInvoke((Action)(() =>
                    {
                        Dizer(etapa);
                        _barra.Valor = valor;
                    }));
                }
                catch (InvalidOperationException)
                {
                    // a janela já fechou
                }
            },
        };
        Trabalhar(() => _nucleo.Atualizar(_parar.Token));
    }

    /// <summary>Roda fora da tela. Se o launcher foi trocado, reabre o novo.</summary>
    private async void Trabalhar(Func<bool> tarefa, bool fecharNoFim = false)
    {
        _ocupado = true;
        _principal.Enabled = _reparar.Enabled = false;
        _barra.Valor = -1;
        _barra.Visible = true;
        try
        {
            var reabrir = await Task.Run(tarefa);
            _ocupado = false;
            if (reabrir)
            {
                Process.Start(Path.Combine(_nucleo!.Pasta, Nucleo.Exe), "--reaberto");
                Close();
                return;
            }

            if (fecharNoFim)
            {
                Close();
                return;
            }

            _principal.Text = "Jogar";
            _acao = Jogar;
            Dizer($"Versão {_nucleo!.VersaoInstalada}, em dia." + (_nucleo.AvisoDoSom.Length > 0 ? "\n" + _nucleo.AvisoDoSom : !_novidades.Visible && _nucleo.Notas.Length > 0 ? "\n" + _nucleo.Notas : ""));
            _barra.Visible = false;
        }
        catch (OperationCanceledException)
        {
            return;
        }
        catch (Exception e)
        {
            // Sem conferir a versão não há botão Jogar: só tentar de novo.
            _principal.Text = "Tentar de novo";
            _acao = () => Trabalhar(() => _nucleo!.Atualizar(_parar.Token));
            Dizer(e is Aviso ? e.Message : "Algo deu errado: " + e.Message, true);
            _barra.Visible = false;
        }

        _ocupado = false;
        _principal.Enabled = _reparar.Enabled = true;
        _principal.Focus();
    }

    private void Jogar() => Trabalhar(
        () =>
        {
            _nucleo!.Jogar(_parar.Token);
            return false;
        },
        fecharNoFim: true);

    private async void MostrarServidor()
    {
        var nucleo = new Nucleo(_destino, _origem);
        _servidor.Text = await Task.Run(nucleo.Estado) ?? "";
    }

    private async void MostrarNovidades()
    {
        var nucleo = new Nucleo(_destino, _origem);
        _novidades.Mostrar(await Task.Run(nucleo.Novidades));
    }

    [DllImport("dwmapi.dll")]
    private static extern int DwmSetWindowAttribute(IntPtr janela, int qual, ref int valor, int tamanho);
}
