/* Botão direito nas janelas de itens. Fonte de launcher/codigo/clique.json; para refazer: python launcher/codigo/montar.py clique

   O jogo já movia itens com o botão direito no baú, na troca e nas máquinas de combinar, refinar e restaurar. Faltavam três casos:
   1. o que fica na máquina depois de combinar (o resultado, ou o que sobrou de uma falha) só saía arrastando;
   2. com a mochila principal cheia, o item da máquina ou da troca não ia para a mochila expandida, como já ia o do baú;
   3. da mochila para a loja pessoal não havia nada. Agora o clique abre a pergunta do preço, como ao arrastar. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long long u64;

typedef struct { const u16 *longe; u64 nada, tamanho, cabe; } TextoLargo; /* std::wstring com o texto fora */

extern void *GetInstance(void);
extern u8 *GetMyInventory(void *), *GetMyShop(void *);
extern void *GetSystemLog(void *);
extern u8 IsVisible(void *, unsigned);
extern void AddText(void *, const TextoLargo *, int);
extern int FindEmptySlot(void *, int, int);
extern int FindEmptySlotIncludingExtensions(void *, int, int);
extern u8 AutoMoveItem(u8 *, void *, int, void *, int, u8);
extern u8 HandleRightClick(void ***, void *);
extern void *GetPickedItem(void);
extern short *FindItemAtPointer(void *);
extern u8 IsPersonalShopBan(const short *);
extern u8 CreatePickedItem(void *, short *, u8);
extern void RemoveItem(void *, short *);
extern void HidePickedItem(void *);
extern int GetSourceLinealPos(void *);
extern void ShowPersonalShopItemValueDialog(void);
extern u8 *ItemAttribute, EquipmentItem;
extern const u16 *NaoVaiParaALoja;

#define LOJA_PESSOAL 16 /* INTERFACE_MYSHOP_INVENTORY */
#define GRADE(janela) (*(void **)(janela))

/* No lugar de AutoMoveItem quando o item sai da máquina. Ela só move no estado 0 (pronta); terminada a combinação, o estado é 2.
   No estado 1 (esperando o servidor) continua parada. */
u8 tirar(u8 *maquina, void *de, int tipo, void *para, int tipo_para, u8 so_ingrediente) {
    volatile int *estado = (int *)(maquina + 0x38);
    int antes = *estado;
    if (antes == 2)
        *estado = 0;
    u8 moveu = AutoMoveItem(maquina, de, tipo, para, tipo_para, so_ingrediente);
    *estado = antes;
    return moveu;
}

/* No lugar de FindEmptySlot em AutoMoveItemAtCursor: se o destino é a mochila principal e não coube, tenta a expandida. */
int vaga(void *para, int largura, int altura) {
    int lugar = FindEmptySlot(para, largura, altura);
    if (lugar < 0) {
        u8 *mochila = GetMyInventory(GetInstance());
        if (mochila && GRADE(mochila + 0x38) == para)
            lugar = FindEmptySlotIncludingExtensions(mochila, largura, altura);
    }
    return lugar;
}

/* No lugar de HandleRightClick, com a loja pessoal aberta. Dali em diante é igual a soltar o item na loja: quem envia é a pergunta do
   preço, e cancelar devolve o item. Só vale para a mochila principal, porque da expandida o jogo não vende nem arrastando. */
u8 clicar(void ***controle, void *grade) {
    void *sistema = GetInstance();
    if (!IsVisible(sistema, LOJA_PESSOAL))
        return HandleRightClick(controle, grade);
    ((void (*)(void *))(*(void ***)*controle)[3])(*controle); /* ResetMouseRButton: o clique não passa para o chão */

    u8 *mochila = GetMyInventory(sistema), *loja = GetMyShop(sistema);
    if (GRADE(mochila + 0x38) != grade || GetPickedItem() || loja[0x4cd] || EquipmentItem)
        return 0;
    short *item = FindItemAtPointer(grade);
    if (!item)
        return 0;
    if (IsPersonalShopBan(item)) {
        TextoLargo aviso;
        aviso.longe = NaoVaiParaALoja;
        aviso.nada = 0;
        aviso.tamanho = 0;
        while (aviso.longe[aviso.tamanho])
            aviso.tamanho++;
        aviso.cabe = aviso.tamanho | 15; /* maior que 7: o jogo lê do ponteiro */
        AddText(GetSystemLog(sistema), &aviso, 4);
        return 1;
    }
    u8 *atributo = ItemAttribute + 160 * *item;
    int lugar = FindEmptySlot(GRADE(loja + 0x30), atributo[0x6c], atributo[0x6d]);
    if (lugar < 0 || !CreatePickedItem(grade, item, 0))
        return 0;
    void *na_mao = GetPickedItem();
    RemoveItem(grade, item);
    HidePickedItem(na_mao);
    *(int *)(loja + 0x4c8) = GetSourceLinealPos(na_mao); /* ChangeSourceIndex */
    *(int *)(loja + 0x4c4) = lugar;                      /* ChangeTargetIndex */
    ShowPersonalShopItemValueDialog();
    loja[0x4cd] = 1; /* SetInputValueTextBox */
    return 1;
}
