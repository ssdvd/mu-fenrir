# Fonte do AVISO de launcher/programa.py. Para refazer os bytes, veja contador.s. Os endereços saem zerados; programa.py preenche.
#
# Entra no tratamento do pacote 0x82 ("baú fechado"), que o jogo só anotava no log. Recebe rcx = pacote. O servidor
# (publico/jogo/trava/Baus.cs) manda um byte a mais:
#   1 a 5: baú aberto. A tela do baú ganha a classe bau-N e perde as outras. A própria tela guarda isso; nada é gravado em outro lugar.
#   16: o saldo acabou de chegar. Abre a janela de comandos na última linha da lista, só se ela for "/#saldo": escolher uma linha
#       sem campos executaria o comando dela.
.intel_syntax noprefix
.text
aviso:
    push rbx
    push rsi
    push rdi
    sub rsp, 0x40
    cmp byte ptr [rcx + 1], 4           # o pacote comum tem 3 bytes
    jb fim
    movzx ebx, byte ptr [rcx + 3]
    .byte 0xe8, 0, 0, 0, 0              # CSystem::GetInstance()
    mov rdi, rax
    cmp ebx, 16
    je saldo
    lea eax, [rbx - 1]
    cmp eax, 5
    jae fim
    mov rcx, [rdi + 0xa0]               # janela do baú
    test rcx, rcx
    je fim
    add rcx, 0x58
    xor edx, edx
    .byte 0xe8, 0, 0, 0, 0              # ThemedDocuments::Document(0)
    test rax, rax
    je fim
    mov rdi, rax
    push 1
    pop rsi
classe:
    movabs rax, 0x002d756162            # "bau-"
    mov [rsp + 0x20], rax               # std::string curta, sem memória alocada
    lea eax, [rsi + 0x30]
    mov [rsp + 0x24], al
    push 5
    pop rax
    mov [rsp + 0x30], rax
    push 15
    pop rax
    mov [rsp + 0x38], rax
    mov rcx, rdi
    lea rdx, [rsp + 0x20]
    cmp esi, ebx
    sete r8b
    .byte 0xe8, 0, 0, 0, 0              # Element::SetClass(tela, "bau-N", é o aberto)
    inc esi
    cmp esi, 6
    jb classe
    jmp fim
saldo:
    mov rcx, rdi
    push 0x6e
    pop rdx
    .byte 0xe8, 0, 0, 0, 0              # CSystem::Show(lista de comandos)
    mov rdi, [rdi + 0x168]              # janela de comandos
    test rdi, rdi
    je fim
    mov rsi, [rdi + 0x40]
    sub rsi, [rdi + 0x38]
    sar rsi, 2
    dec esi
    js fim
    mov rcx, rdi
    mov edx, esi
    .byte 0xe8, 0, 0, 0, 0              # GetCommandAt(janela, última linha)
    test rax, rax
    je fim
    movabs rcx, 0x006100730023002f      # "/#sa"
    cmp [rax], rcx
    jne fim
    movabs rcx, 0x0000006f0064006c      # "ldo"
    cmp [rax + 8], rcx
    jne fim
    mov rcx, rdi
    mov edx, esi
    .byte 0xe8, 0, 0, 0, 0              # PickCommand(janela, última linha)
fim:
    add rsp, 0x40
    pop rdi
    pop rsi
    pop rbx
    ret
