/* Guia do jogo (tecla F1). Fonte de launcher/codigo/ajuda.json; para refazer: python launcher/codigo/montar.py ajuda

   A janela é o documento help_window.rml do tema (launcher/ajuda.py), que troca de página sozinho. O jogo só sabe fechá-la pelo
   teclado, então aqui o X do canto também fecha. No lugar de IsPress(VK_ESCAPE) em CHelpWindow::UpdateKeyEvent: diz se é para fechar.
   Só pode usar as funções abaixo: nada de texto ou constante fora do código, porque a seção não tem onde guardar. */
typedef unsigned char u8;
typedef unsigned long long u64;

typedef struct { u64 partes[2], tamanho, cabe; } Texto; /* std::string com até 15 letras */

extern u8 IsPress(int);
extern void *DocumentoDaVista(void *, u64); /* ThemedView::Document */
extern void *GetElementById(void *, const Texto *);
extern u8 IsPseudoClassSet(void *, const Texto *);

#define CURTO(nome, texto, n) volatile Texto nome; nome.partes[0] = texto; nome.partes[1] = 0; nome.tamanho = n; nome.cabe = 15

u8 fechar(u8 *janela) {
    if (IsPress(0x1b) == 1)
        return 1;
    void *documento = DocumentoDaVista(janela + 0x38, 0);
    if (!documento)
        return 0;
    CURTO(id, 0x726168636566ull, 6);     /* "fechar" */
    CURTO(estado, 0x657669746361ull, 6); /* "active": apertado */
    void *x = GetElementById(documento, (Texto *)&id);
    return x && IsPseudoClassSet(x, (Texto *)&estado);
}
