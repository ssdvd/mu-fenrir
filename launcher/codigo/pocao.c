/* Poção automática no inventário e tempo do MU Helper no painel dele. Fonte de launcher/codigo/pocao.json; para refazer:
   python launcher/codigo/montar.py pocao

   O servidor (publico/jogo/trava/NaTela.cs) manda o estado no pacote 0x82, que o jogo só anotava no log, com o código 17. Aqui ele vira
   classes e textos nas duas telas, e o tema (pocao.rcss) desenha. Só pode usar as funções abaixo, e nada de texto ou constante fora do
   código. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long long u64;

typedef struct { union { u8 curto[16]; u64 partes[2]; u8 *longe; }; u64 tamanho, cabe; } Texto; /* std::string */

extern void *GetInstance(void);
extern void *DocumentoDaVista(void *, u64);
extern void *GetElementById(void *, const Texto *);
extern void SetClass(void *, const Texto *, u8);
extern u8 IsClassSet(void *, const Texto *);
extern void SetInnerRML(void *, const Texto *);
extern void Toggle(void *, unsigned);
extern u8 GetInto(const void *, int *);
extern int PlayBuffer(int, void *, int);
extern void SendPublicChatMessage(void *, const u16 *, const u16 *);
extern u8 *SocketClient, *Hero;

#define CURTO(nome, texto, n) volatile Texto nome; nome.partes[0] = texto; nome.partes[1] = 0; nome.tamanho = n; nome.cabe = 15
#define VIP 0x706976ull            /* "vip" */
#define SOBRE 0x6572626f73ull      /* "sobre": o quadro das porcentagens está aberto */
#define POUCO 0x6f63756f70ull      /* "pouco" */
#define ACABOU 0x756f62616361ull   /* "acabou" */
#define CASA 0x302d70ull           /* "p-0" a "p-9" */
#define PCT 0x7463702d6f63ull      /* "co-pct": a porcentagem no botão */
#define HORA 0x61726f682d6dull     /* "m-hora": o tempo no painel */

/* A janela (posição dela em CSystem) e onde fica a tela dentro dela. Nulo enquanto não existe. */
#define TELA(janela, vista) ({ u8 *j = *(u8 **)((u8 *)GetInstance() + (janela)); j ? DocumentoDaVista(j + (vista), 0) : 0; })
#define INVENTARIO TELA(0x58, 0x210)
#define PAINEL_DO_HELPER TELA(0x278, 0x78)

static inline u8 *numero(u8 *p, unsigned n) {
    if (n >= 10)
        *p++ = '0' + n / 10;
    *p++ = '0' + n % 10;
    return p;
}

/* Pacote: C1, tamanho 9, 82, 17, VIP, limite (0 é desligada), minutos que restam (2 bytes, o menor antes), horas do dia. */
void estado(const u8 *pacote) {
    if (pacote[1] != 9 || pacote[3] != 17)
        return;
    unsigned limite = pacote[5], minutos = pacote[6] | pacote[7] << 8;
    void *tela = INVENTARIO;
    if (tela) {
        CURTO(vip, VIP, 3);
        SetClass(tela, (Texto *)&vip, pacote[4]);
        for (unsigned i = 0; i < 10; i++) {
            CURTO(casa, CASA + (i << 16), 3);
            SetClass(tela, (Texto *)&casa, limite == i * 10);
        }
        CURTO(id, PCT, 6);
        void *lugar = GetElementById(tela, (Texto *)&id);
        if (lugar) {
            CURTO(texto, 0, 0);
            u8 *p = (u8 *)&texto, *fim = p;
            if (limite < 100)
                fim = numero(p, limite);
            *fim++ = '%';
            texto.tamanho = fim - p;
            SetInnerRML(lugar, (Texto *)&texto);
        }
    }
    tela = PAINEL_DO_HELPER;
    if (tela) {
        CURTO(pouco, POUCO, 5);
        CURTO(acabou, ACABOU, 6);
        SetClass(tela, (Texto *)&pouco, minutos && minutos <= 15);
        SetClass(tela, (Texto *)&acabou, !minutos);
        CURTO(id, HORA, 6);
        void *lugar = GetElementById(tela, (Texto *)&id);
        if (lugar) {
            /* "15 h 59 min de 16 h" tem 19 letras: não cabe na forma curta. */
            volatile u8 letras[32];
            u8 *p = (u8 *)letras;
            unsigned h = minutos / 60, m = minutos % 60;
            if (h) {
                p = numero(p, h);
                *p++ = ' ', *p++ = 'h';
                if (m)
                    *p++ = ' ';
            }
            if (m || !h) {
                p = numero(p, m);
                *p++ = ' ', *p++ = 'm', *p++ = 'i', *p++ = 'n';
            }
            *p++ = ' ', *p++ = 'd', *p++ = 'e', *p++ = ' ';
            p = numero(p, pacote[8]);
            *p++ = ' ', *p++ = 'h';
            *p = 0;
            volatile Texto texto;
            texto.partes[0] = (u64)letras;
            texto.partes[1] = 0;
            texto.tamanho = p - (u8 *)letras;
            texto.cabe = 31; /* maior que 15: o jogo lê do ponteiro */
            SetInnerRML(lugar, (Texto *)&texto);
        }
    }
}

/* No lugar do clique de "abrir inventário expandido". Sem argumento é ele mesmo. De 0 a 90, escolhe a porcentagem, com o comando que o
   jogador digitaria. 100 abre e fecha o quadro. 101 é o botão
   de organizar (publico/jogo/trava/Organizar.cs). */
void clique(void *a, void *b, void *c, u8 **lista) {
    u8 *primeiro = lista[0];
    int n = 0;
    if (lista[1] - primeiro != 0x28) { /* um argumento: Rml::Variant tem 0x28 bytes */
        Toggle(GetInstance(), 15);
        return;
    }
    GetInto(primeiro, &n);
    void *tela = INVENTARIO;
    if (!tela)
        return;
    CURTO(sobre, SOBRE, 5);
    SetClass(tela, (Texto *)&sobre, n == 100 && !IsClassSet(tela, (Texto *)&sobre));
    PlayBuffer(25, 0, 0);
    if (((unsigned)n <= 90 || n == 101) && SocketClient && Hero) {
        volatile u64 linha[3];
        linha[0] = 0x0063006f0070002full; /* /poc */
        linha[1] = 0x00000020006f0061ull; /* "ao " */
        linha[2] = 0;
        u16 *p = (u16 *)linha + 7;
        if (n == 101) {
            linha[0] = 0x00670072006f002full; /* /org */
            linha[1] = 0x007a0069006e0061ull; /* aniz */
            linha[2] = 0x00720061ull;         /* ar */
        } else {
            if (n >= 10)
                *p++ = '0' + n / 10;
            *p = '0' + n % 10;
        }
        SendPublicChatMessage(*(void **)(SocketClient + 0x10), (u16 *)(Hero + 0x5e), (u16 *)linha);
    }
}
