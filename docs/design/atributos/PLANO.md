# Janela de atributos

Visual aprovado pelo David em 27/12. `amostra.py` desenhou a amostra; o que vale agora é o código: `publico/jogo/trava/Atributos.cs`, `JanelaPronta.cs` e `chat_command.rcss`.

## Como funciona, sem função nova no `Main.exe`

- **Tela:** o cliente já mostra qualquer tela que chegue na lista marcada com `@eventos` (`launcher/codigo/eventos.c`). O servidor manda a de atributos pelo mesmo caminho, como `Eventos.cs`. O título e as notas vão do servidor, então cliente e servidor precisam subir juntos.
- **Botão "Ver tudo", na janela C:** a tela chama `chainfo_increase_stat(0 + 8 * 65535)`. O `SOMAR` recusava acima de 32.767; o limite dele passou de `7fff` para `ffff` (mesmo tamanho). Sai "/add str 65535", que a tela de somar nunca manda, e o servidor abre a janela no lugar de somar. O nosso `/add` toma o lugar do original em execução, sem mexer no banco, e repassa o resto. Um `jbe` do `Main.exe` virou NOP, porque sem pontos livres o clique parava antes do nosso código.
- **Comando:** `/atributos`, também na tecla J.
- Abrir a janela fecha a C (`HideAllGroupA`), como já acontece com a H.

## De onde vem cada número (`player.Attributes`, OpenMU 0.10.1)

- Dano: `Minimum/MaximumPhysBaseDmg`; nas classes de magia, `Wiz` e `Curse` vezes `WizardryAttackDamageIncrease` e `CurseAttackDamageIncrease`. Acerto e esquiva: `AttackRatePvm/Pvp`, `DefenseRatePvm/Pvp`.
- Chances: `CriticalDamageChance`, `ExcellentDamageChance`, `DoubleDamageChance`, `DefenseIgnoreChance`. Combo: `ComboBonus`, só de quem tem.
- Redução: as duas contas são seguidas, então é `1 - (1 - ArmorDamageDecrease) * DamageReceiveDecrement`. Reflexão: `DamageReflection`.
- Resistência: o efeito pega com chance `1 / (r + 1)`, e a tela mostra o contrário, `r / (r + 1)`; 255 é imune. Vale para o efeito (gelo, veneno, empurrão), não corta dano.
- Recuperação: `Maximum* x *RecoveryMultiplier + *RecoveryAbsolute`, vida a cada 7 s e mana a cada 3 s.
- Experiência: taxa do servidor x (`ExperienceRate` + `BonusExperienceRate`), e o bônus de novato. Zen: `MoneyAmountRate`. Drop: VIP e selos (`ItemAMais`, em `Loja.cs`).
- Azul: o atributo é alvo de algum efeito ativo, direto ou pelas contas do OpenMU (Expandir Vida, por exemplo, muda a vitalidade e, por ela, a recuperação). Linha que a classe não tem não aparece.
