namespace Fenrir;

using System;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

/// <summary>Cores e fontes, iguais às do site.</summary>
internal static class Tema
{
    public static readonly Color Fundo = Color.FromArgb(0x0d, 0x1f, 0x2b);
    public static readonly Color Painel = Color.FromArgb(0x17, 0x32, 0x3f);
    public static readonly Color Linha = Color.FromArgb(0x3b, 0x5d, 0x6b);
    public static readonly Color Texto = Color.FromArgb(0xe9, 0xf0, 0xf1);
    public static readonly Color Suave = Color.FromArgb(0xbc, 0xd0, 0xd6);
    public static readonly Color Destaque = Color.FromArgb(0xf0, 0xb1, 0x3c);
    public static readonly Color SobreDestaque = Color.FromArgb(0x13, 0x25, 0x2f);
    public static readonly Color Erro = Color.FromArgb(0xff, 0x9a, 0x7d);
    public const string Corpo = "Palatino Linotype";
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
        e.Graphics.Clear(Tema.Painel);
        using var cor = new SolidBrush(Tema.Destaque);
        var largura = _valor < 0 ? Width / 5 : (int)(Width * Math.Min(1, _valor));
        var x = _valor < 0 ? (int)(Environment.TickCount / 4 % (Width + largura)) - largura : 0;
        e.Graphics.FillRectangle(cor, x, 0, largura, Height);
    }
}

/// <summary>Quadro com o que mudou em cada versão, por cima da arte. Rola com a roda do mouse, com as setas e pela barra.</summary>
internal sealed class Quadro : Control
{
    private static readonly Color Ouro = Color.FromArgb(0xe8, 0xcf, 0x98), Prata = Color.FromArgb(0xc3, 0xca, 0xd3), Texto = Color.FromArgb(0xd9, 0xdd, 0xe2);
    private static readonly Color Aco = Color.FromArgb(0x6f, 0x79, 0x86), Brasa = Color.FromArgb(0xff, 0x7a, 0x2a);
    private readonly float _escala;
    private readonly Font _titulo, _grupo, _corpo;
    private Novidade[] _versoes = new Novidade[0];
    private int _rolagem, _alturaTotal, _pegou = -1;

    public Quadro(float escala)
    {
        _escala = escala;
        _titulo = new Font(Tema.Corpo, 13, FontStyle.Bold);
        _grupo = new Font(Tema.Corpo, 10, FontStyle.Bold);
        _corpo = new Font(Tema.Corpo, 10);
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
        using (var fundo = new SolidBrush(Color.FromArgb(225, 0x0b, 0x0d, 0x11)))
        {
            g.FillRectangle(fundo, ClientRectangle);
        }

        using (var borda = new Pen(Focused ? Ouro : Aco, E(1)))
        {
            g.DrawRectangle(borda, 0, 0, Width - 1, Height - 1);
        }

        g.SetClip(new Rectangle(0, E(10), Width, Visivel));
        Desenhar(g, E(10) - _rolagem, true);
        g.ResetClip();
        if (Maximo > 0)
        {
            using var cor = new SolidBrush(Aco);
            g.FillRectangle(cor, Polegar());
        }
    }

    protected override void OnMouseWheel(MouseEventArgs e) => Rolar(_rolagem - Math.Sign(e.Delta) * E(48));

    protected override void OnMouseEnter(EventArgs e) => Focus(); // sem foco a roda do mouse não chega aqui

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

    protected override void OnLostFocus(EventArgs e) => Invalidate();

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
        var largura = Width - E(36);
        int Linha(string texto, Font fonte, Color cor, int x)
        {
            var tamanho = TextRenderer.MeasureText(g, texto, fonte, new Size(largura - x, int.MaxValue), Quebra);
            if (pintar)
            {
                TextRenderer.DrawText(g, texto, fonte, new Rectangle(E(14) + x, y, largura - x, tamanho.Height), cor, Quebra);
            }

            return tamanho.Height;
        }

        for (var i = 0; i < _versoes.Length; i++)
        {
            var v = _versoes[i];
            if (i > 0)
            {
                y += E(12);
                if (pintar)
                {
                    using var risco = new Pen(Color.FromArgb(0x2b, 0x30, 0x39), E(1));
                    g.DrawLine(risco, E(14), y, E(14) + largura, y);
                }

                y += E(10);
            }

            y += Linha($"Versão {v.Versao}, {v.Data:dd/MM/yyyy}", _titulo, Ouro, 0);
            foreach (var (nome, itens) in v.Grupos)
            {
                y += E(6);
                y += Linha(nome, _grupo, Prata, 0);
                foreach (var item in itens)
                {
                    if (pintar)
                    {
                        using var cor = new SolidBrush(nome == "Novo" ? Brasa : nome == "Melhorias" ? Ouro : Aco);
                        int meio = y + E(10), r = E(4), x = E(19);
                        g.FillPolygon(cor, new[] { new Point(x, meio - r), new Point(x + r, meio), new Point(x, meio + r), new Point(x - r, meio) });
                    }

                    y += Linha(item, _corpo, Texto, E(16)) + E(2);
                }
            }
        }

        return y;
    }
}

internal sealed class Janela : Form
{
    private const int LarguraBase = 900, AlturaArte = 472, AlturaBase = 622;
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
        BackColor = Tema.Fundo;
        ForeColor = Tema.Texto;
        Font = new Font(Tema.Corpo, 11);
        DoubleBuffered = true;
        Icon = Icon.ExtractAssociatedIcon(Programa.Eu);
        using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream("fundo.jpg"))
        {
            _fundo = s is null ? null : new Bitmap(Image.FromStream(s), new Size(E(LarguraBase), E(AlturaArte)));
        }

        _texto = Rotulo("", 24, 484, 600, 48, Font, Tema.Texto);
        _servidor = Rotulo("", 630, 484, 246, 24, Font, Tema.Suave);
        _servidor.TextAlign = ContentAlignment.TopRight;
        _barra = new Barra { Bounds = R(24, 540, 852, 6), Visible = false, AccessibleName = "Progresso" };
        _principal = Botao("Jogar", 24, 560, 200, true);
        _reparar = Botao("Reparar", 240, 560, 130, false);
        _pasta = Botao("Mudar a pasta", 240, 560, 160, false);
        _atalho = new CheckBox
        {
            Text = "Criar atalho na área de trabalho", Checked = true, Bounds = R(420, 560, 380, 46), BackColor = Color.Transparent, ForeColor = Tema.Texto,
        };
        _novidades = new Quadro(_escala) { Bounds = R(24, 254, 440, 206), Visible = false };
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

    protected override void OnPaintBackground(PaintEventArgs e)
    {
        e.Graphics.Clear(Tema.Fundo);
        if (_fundo is not null)
        {
            e.Graphics.DrawImageUnscaled(_fundo, 0, 0);
        }
    }

    private int E(int v) => (int)Math.Round(v * _escala);

    private Rectangle R(int x, int y, int l, int a) => new(E(x), E(y), E(l), E(a));

    private Label Rotulo(string texto, int x, int y, int l, int a, Font fonte, Color cor)
        => new() { Text = texto, Bounds = R(x, y, l, a), Font = fonte, ForeColor = cor, BackColor = Color.Transparent, UseMnemonic = false };

    private Button Botao(string texto, int x, int y, int l, bool forte)
    {
        var b = new Button
        {
            Text = texto, Bounds = R(x, y, l, 46), FlatStyle = FlatStyle.Flat, Cursor = Cursors.Hand, UseVisualStyleBackColor = false,
            Font = new Font(Tema.Corpo, forte ? 13 : 11, FontStyle.Bold), BackColor = forte ? Tema.Destaque : Tema.Fundo, ForeColor = forte ? Tema.SobreDestaque : Tema.Texto,
        };
        b.FlatAppearance.BorderColor = forte ? Tema.Destaque : Tema.Linha;
        b.FlatAppearance.BorderSize = E(2);
        b.FlatAppearance.MouseOverBackColor = forte ? ControlPaint.Light(Tema.Destaque, .4f) : Tema.Painel;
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
}
