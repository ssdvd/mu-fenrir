/* Janela de eventos (tecla H). Fonte de launcher/codigo/eventos.json; para refazer: python launcher/codigo/montar.py eventos

   H manda "/eventos" ao servidor. Ele responde com uma lista de comandos marcada, em que as descrições, emendadas, são a tela
   pronta (publico/jogo/trava/Eventos.cs), e logo depois manda a lista verdadeira de novo. A tela entra em <div id="eventos">
   do chat_command.rml, e a classe "eventos" no painel troca a janela da tecla J por ela.
   Só pode usar as funções abaixo: nada de texto ou constante fora do código, porque a seção não tem onde guardar. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long long u64;

typedef struct { union { u8 curto[16]; u64 partes[2]; u8 *longe; }; u64 tamanho, cabe; } Texto;           /* std::string */
typedef struct { union { u16 curto[8]; u64 partes[2]; u16 *longe; }; u64 tamanho, cabe; } TextoLargo;      /* std::wstring */
typedef struct { TextoLargo comando, nome, descricao; u64 estado; void *parametros[3]; } Comando;          /* 128 bytes */
typedef struct { Comando *inicio, *fim, *limite; u8 esperados, completa, pedida; } Catalogo;

extern u8 AddFromPacket(Catalogo *, const u8 *, int);
extern void OpenningProcess(void *);
extern void *GetPlacedDocument(void *);
extern u8 IsPress(int);
extern void *GetInstance(void);
extern void *GetWindow(void *);
extern u8 IsVisible(void *, unsigned);
extern void Hide(void *, unsigned);
extern void Show(void *, unsigned);
extern void *GetElementById(void *, const Texto *);
extern void SetClass(void *, const Texto *, u8);
extern u8 IsClassSet(void *, const Texto *);
extern void SetInnerRML(void *, const Texto *);
extern void *Novo(u64);
extern void Apagar(void *);
extern int PlayBuffer(int, void *, int);
extern void SendPublicChatMessage(void *, const u16 *, const u16 *);
extern u8 *SocketClient, *Hero;

#define LISTA 0x6e /* INTERFACE_COMMAND_LIST */
#define BAU 8       /* INTERFACE_STORAGE */
#define BAU_2 9     /* INTERFACE_STORAGE_EXT */
#define CURTO(nome, texto, n) volatile Texto nome; nome.partes[0] = texto; nome.partes[1] = 0; nome.tamanho = n; nome.cabe = 15
#define PAINEL 0x6c656e6170ull       /* "panel" */
#define EVENTOS 0x736f746e657665ull  /* "eventos" */

/* No lugar de IsPress('M') em CHotKey::UpdateKeyEvent: olha o H antes. */
u8 tecla(int outra) {
    void *sistema = GetInstance();
    /* Com o baú aberto, o H é da segunda grade dele, mesmo que a conta não tenha a expansão. */
    if (!IsVisible(sistema, BAU) && !IsVisible(sistema, BAU_2) && IsPress('H')) {
        u8 fechar = 0;
        if (IsVisible(sistema, LISTA)) {
            void *documento = GetPlacedDocument(GetWindow(sistema));
            CURTO(id, PAINEL, 5);
            CURTO(classe, EVENTOS, 7);
            void *painel = documento ? GetElementById(documento, (Texto *)&id) : 0;
            fechar = painel && IsClassSet(painel, (Texto *)&classe);
        }
        if (fechar) {
            Hide(sistema, LISTA);
        } else if (SocketClient && Hero) {
            volatile u64 linha[3];
            linha[0] = 0x006500760065002full; /* /eve */
            linha[1] = 0x0073006f0074006eull; /* ntos */
            linha[2] = 0;
            SendPublicChatMessage(*(void **)(SocketClient + 0x10), (u16 *)(Hero + 0x5e), (u16 *)linha);
        }
        PlayBuffer(25, 0, 0);
    }
    return IsPress(outra);
}

/* No lugar de CChatCommandWindow::OpenningProcess em CSystem::Show: a janela abre sempre como a da tecla J. */
void abrir(void *janela) {
    OpenningProcess(janela);
    void *documento = GetPlacedDocument(janela);
    if (documento) {
        CURTO(id, PAINEL, 5);
        CURTO(classe, EVENTOS, 7);
        void *painel = GetElementById(documento, (Texto *)&id);
        if (painel)
            SetClass(painel, (Texto *)&classe, 0);
    }
}

/* No lugar de AddFromPacket na chegada da lista. Marca: o primeiro comando se chama "@eventos". */
u8 lista(Catalogo *catalogo, const u8 *dados, int tamanho) {
    u8 certo = AddFromPacket(catalogo, dados, tamanho);
    Comando *c = catalogo->inicio, *fim = catalogo->fim;
    if (!certo || !catalogo->completa || c == fim || c->comando.tamanho != 8)
        return certo;
    /* Oito letras não cabem na forma curta do Windows (7), então o texto está fora. */
    const u64 *marca = (const u64 *)c->comando.longe;
    if (marca[0] != 0x0065007600650040ull || marca[1] != 0x0073006f0074006eull)
        return certo;

    void *sistema = GetInstance(), *janela = GetWindow(sistema);
    if (IsVisible(sistema, BAU) || IsVisible(sistema, BAU_2)) /* abriu o baú antes de a resposta chegar */
        return certo;
    u64 letras = 0;
    for (Comando *x = c; x != fim; x++)
        letras += x->descricao.tamanho;
    Show(sistema, LISTA);
    void *documento = GetPlacedDocument(janela);
    if (!documento || !IsVisible(sistema, LISTA))
        return certo;
    CURTO(id, PAINEL, 5);
    CURTO(classe, EVENTOS, 7);
    void *painel = GetElementById(documento, (Texto *)&id), *lugar = GetElementById(documento, (Texto *)&classe);
    if (!painel || !lugar)
        return certo;

    u8 *tela = Novo(letras * 3 + 16), *p = tela; /* até 3 bytes por letra em UTF-8 */
    for (Comando *x = c; x != fim; x++) {
        const u16 *t = x->descricao.cabe > 7 ? x->descricao.longe : x->descricao.curto;
        for (u64 i = 0; i < x->descricao.tamanho; i++) {
            unsigned l = t[i];
            if (l < 0x80) {
                *p++ = l;
            } else {
                if (l < 0x800) {
                    *p++ = 0xc0 | l >> 6;
                } else {
                    *p++ = 0xe0 | l >> 12;
                    *p++ = 0x80 | (l >> 6 & 63);
                }
                *p++ = 0x80 | (l & 63);
            }
        }
    }
    *p = 0;
    Texto conteudo;
    conteudo.partes[0] = (u64)tela;
    conteudo.partes[1] = 0;
    conteudo.tamanho = p - tela;
    conteudo.cabe = letras * 3 + 16; /* maior que 15: o jogo lê do ponteiro */
    SetInnerRML(lugar, &conteudo);
    SetClass(painel, (Texto *)&classe, 1);
    Apagar(tela);
    return certo;
}
