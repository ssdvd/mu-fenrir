# Janela de atributos (amostra, espera o ok do David no visual)

`amostra.py` desenha a janela sobre uma captura do jogo. Nada disto está no jogo ainda.

## Como fazer, sem função nova no `Main.exe`

- **Tela:** o cliente já mostra qualquer tela que chegue na lista marcada com `@eventos` (`launcher/codigo/eventos.c`). O servidor manda a de atributos pelo mesmo caminho, como `Eventos.cs`. O título "Eventos" e as notas são fixos no `chat_command.rml`: precisam passar para dentro do que o servidor manda.
- **Botão "Ver tudo", na janela C:** a tela chama `chainfo_increase_stat(0 + 8 * 65535)`. Hoje o `SOMAR` recusa acima de 32.767; troque o limite dele de `7fff` para `ffff` (mesmo tamanho). Aí sai "/add str 65535", que a tela de somar nunca manda, e o servidor abre a janela no lugar de somar. O `/add` do OpenMU sai e entra um nosso, que repassa o resto.
- **Comando:** `/atributos`, também na tecla J.
- Abrir a janela fecha a C (`HideAllGroupA`), como já acontece com a H.

## De onde vem cada número (`player.Attributes`, OpenMU 0.10.1)

- Dano: `Minimum/MaximumPhysBaseDmg`; nas classes de magia, `Wiz` e `Curse` vezes `WizardryAttackDamageIncrease` e `CurseAttackDamageIncrease`. Acerto e esquiva: `AttackRatePvm/Pvp`, `DefenseRatePvm/Pvp`.
- Chances: `CriticalDamageChance`, `ExcellentDamageChance`, `DoubleDamageChance`, `DefenseIgnoreChance`. Combo: `ComboBonus`, só de quem tem.
- Redução: as duas contas são seguidas, então é `1 - (1 - ArmorDamageDecrease) * DamageReceiveDecrement`. Reflexão: `DamageReflection`.
- Resistência: o efeito pega com chance `1 / (r + 1)`, e a tela mostra o contrário, `r / (r + 1)`; 255 é imune. Vale para o efeito (gelo, veneno, empurrão), não corta dano.
- Recuperação: `Maximum* x *RecoveryMultiplier + *RecoveryAbsolute`, vida a cada 7 s e mana a cada 3 s.
- Experiência: taxa do servidor x (`ExperienceRate` + `BonusExperienceRate`), e o bônus de novato. Zen: `MoneyAmountRate`. Drop: VIP e selos (`ItemAMais`, em `Loja.cs`).
- Azul: o atributo é alvo de algum efeito ativo. Linha que a classe não tem não aparece.
