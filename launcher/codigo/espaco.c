/* Trava ao abrir e fechar janela. Fonte de launcher/codigo/espaco.json; para refazer: python launcher/codigo/montar.py espaco

   A cada janela lateral que abre ou fecha, e a cada mensagem que muda a altura do quadro do sistema, o jogo publica quanto da tela sobrou (--world-left, --world-right, --workspace-top e
   --workspace-bottom) na raiz da interface. Uma variável que muda na raiz faz o RmlUi refazer o estilo de todas as telas, e o jogo parava
   por isso. Só quatro telas leem essas medidas: efeitos, grupo, minimapa e durabilidade. Aqui a medida vai direto para elas.
   Fica no lugar de Element::SetProperty nas quatro chamadas de PublishWorkspaceBounds. A raiz recebe só a primeira medida, que vale para
   uma tela criada depois, até a próxima janela. Tela do tema que passar a usar essas variáveis tem de entrar em "usa";
   testes/testar_espaco.py confere. */
typedef unsigned char u8;
typedef unsigned long long u64;

typedef struct { union { char curto[16]; const char *longo; }; u64 tamanho, cabe; } Texto; /* std::string do MSVC */

extern int GetNumChildren(void *, u8);
extern void *GetChild(void *, int);
extern const Texto *GetTitle(void *);
extern void *GetLocalProperty(void *, const Texto *);
extern u8 SetProperty(void *, const Texto *, const Texto *);

static __forceinline u8 usa(const Texto *t) {
    if (t->tamanho < 8)
        return 0;
    /* As oito primeiras letras do <title>, lidas como número. */
    switch (*(const u64 *)(t->cabe > 15 ? t->longo : t->curto)) {
    case 0x7274532066667542: /* "Buff Str"ip */
    case 0x694c207974726150: /* "Party Li"st */
    case 0x70614d20696e694d: /* "Mini Map" */
    case 0x646e65206d657449: /* "Item end"urance */
        return 1;
    }
    return 0;
}

u8 publicar(void *raiz, const Texto *nome, const Texto *valor) {
    int telas = GetNumChildren(raiz, 0);
    if (!GetLocalProperty(raiz, nome))
        SetProperty(raiz, nome, valor);
    for (int i = 0; i < telas; i++) {
        void *tela = GetChild(raiz, i);
        if (tela && usa(GetTitle(tela)))
            SetProperty(tela, nome, valor);
    }
    return 1;
}
