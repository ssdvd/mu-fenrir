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

internal sealed class Janela : Form
{
    private const int LarguraBase = 900, AlturaArte = 472, AlturaBase = 622;
    private readonly string _origem;
    private readonly float _escala;
    private readonly Image? _fundo;
    private readonly Label _texto, _servidor;
    private readonly Barra _barra;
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
        Controls.AddRange(new Control[] { _servidor, _texto, _barra, _principal, _reparar, _pasta, _atalho });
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
            Dizer($"Versão {_nucleo!.VersaoInstalada}, em dia." + (_nucleo.AvisoDoSom.Length > 0 ? "\n" + _nucleo.AvisoDoSom : _nucleo.Notas.Length > 0 ? "\n" + _nucleo.Notas : ""));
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
}
