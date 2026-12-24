/* Buffs do MU Helper. Fonte de launcher/codigo/helper.json; para refazer: python launcher/codigo/montar.py helper

   O helper só lança um buff que não esteja ativo, mas em dois casos procurava um efeito que nunca aparece e lançava sem parar:
   1. as versões de mestre dos buffs de grupo do Rage Fighter ligam efeitos próprios, e ele procurava os das versões comuns;
   2. buff que só pega em quem lança: com o apoio ao grupo ligado, ele procurava também nos companheiros.
   Fica no lugar de CMuHelper::BuffTarget nas duas chamadas de CMuHelper::Buff e passa para ela o que não for isso. Devolver 1 é
   "nada a lançar, siga em frente". Ao trocar de MuMain, confira: o caso 1 e parte do 2 já estão corrigidos depois da 1.51.0. */
typedef unsigned char u8;

extern int BuffTarget(u8 *, u8 *, int);
extern u8 isBuff(const void *, int);
extern u8 *Hero;

int buff(u8 *helper, u8 *alvo, int habilidade) {
    int primeiro, ultimo;
    switch (habilidade) {
    case 77: case 441:            /* Infinity Arrow */
    case 217:                     /* Damage Reflection */
    case 218: case 469:           /* Berserker */
    case 233: case 380: case 383: /* Expansion of Wizardry */
    case 266:                     /* Ignore Defense */
        if (alvo != Hero)
            return 1;
        break;
    case 267: case 573: /* Increase Health */
        primeiro = ultimo = 155;
        goto familia;
    case 268: case 569: case 572: /* Increase Block */
        primeiro = 153, ultimo = 154;
    familia:
        /* Em +0x174, m_bTimerActivatedBuffOngoing: o jogador pediu para renovar de tempos em tempos, e chegou a hora. */
        if (!helper[0x174])
            for (; primeiro <= ultimo; primeiro++)
                if (isBuff(alvo + 0x780, primeiro))
                    return 1;
    }
    return BuffTarget(helper, alvo, habilidade);
}

/* Buff em quem lança: no lugar de CheckTarget em ExecuteSkill e nos ataques de cada classe. O jogo mirava no alvo marcado ou no chão
   embaixo do mouse, mesmo para um buff que não tem alvo. Com parede no caminho, o personagem andava até lá antes de lançar; longe demais,
   elfa e invocadora nem lançavam. Aqui a mira desses buffs é sempre o próprio personagem. */
typedef unsigned u32;

extern u8 CheckTarget(u8 *, int, float);
extern void SetTargetTile(const u8 *);

u8 mirar(u8 *quem, int habilidade, float distancia) {
    switch (habilidade) {
    case 48: case 356: case 360:           /* Swell Life */
    case 64: case 511: case 515: case 517: /* Increase Critical Damage */
    case 77: case 441:                     /* Infinity Arrow */
    case 217:                              /* Damage Reflection */
    case 218: case 469: case 470:          /* Berserker */
    case 233: case 380: case 383:          /* Expansion of Wizardry */
    case 266:                              /* Ignore Defense */
    case 267: case 573:                    /* Increase Health */
    case 268: case 569: case 572:          /* Increase Block */
        for (int i = 0; i < 12; i += 4)    /* TargetPosition = Object.Position */
            *(volatile u32 *)(quem + 0x1fc + i) = *(u32 *)(quem + 0x608 + i);
        SetTargetTile(quem);
        return 1;
    }
    return CheckTarget(quem, habilidade, distancia);
}
