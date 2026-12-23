# Fonte do AVISO de launcher/programa.py. Para refazer os bytes, veja contador.s. Os endereços saem zerados; programa.py preenche.
#
# Entra no tratamento do pacote 0x82 ("baú fechado"), que o jogo só anotava no log. Recebe rcx = pacote. O servidor
# (publico/jogo/trava/Baus.cs) manda bytes a mais:
#   1 a 10, liberados, expandido: baú aberto. A tela do baú ganha a classe do aberto (bau-a a bau-j) e a de quantos estão liberados (tem-b
#       a tem-j) e perde as outras. O terceiro vai para a marca de baú expandido do personagem, que o jogo só recebia na lista de
#       personagens: é ela que mostra o botão e libera a tecla H.
#   16: o saldo acabou de chegar. Abre a janela de comandos na última linha da lista, só se ela for "/#saldo": escolher uma linha
#       sem campos executaria o comando dela.
.intel_syntax noprefix
.text
aviso:
    push rbx
    push rbp
    push rsi
    push rdi
    sub rsp, 0x48
    movzx eax, byte ptr [rcx + 1]       # tamanho: o pacote comum tem 3 bytes
    cmp eax, 4
    jb fim
    movzx ebx, byte ptr [rcx + 3]
    cmp ebx, 16
    je saldo
    cmp eax, 6
    jb fim
    lea eax, [rbx - 1]
    cmp eax, 10
    jae fim
    movzx ebp, byte ptr [rcx + 4]
    .byte 0x48, 0x8b, 0x05, 0, 0, 0, 0  # mov rax, [atributos do personagem]
    test rax, rax
    je fim
    mov cl, [rcx + 5]
    mov [rax + 0x19], cl                # IsVaultExtended
    .byte 0xe8, 0, 0, 0, 0              # CSystem::GetInstance()
    mov rcx, [rax + 0xa0]               # janela do baú
    test rcx, rcx
    je fim
    add rcx, 0x58
    xor edx, edx
    .byte 0xe8, 0, 0, 0, 0              # ThemedDocuments::Document(0)
    test rax, rax
    je fim
    mov rdi, rax
    xor esi, esi                        # 0 a 9: bau-a a bau-j; 10 a 19: tem-a a tem-j
classe:
    mov eax, 0x2d756162                 # "bau-"
    mov ecx, ebx
    mov edx, esi
    cmp esi, 10
    jb montar
    mov eax, 0x2d6d6574                 # "tem-"
    mov ecx, ebp
    sub edx, 10
montar:
    inc edx
    mov [rsp + 0x20], rax               # std::string curta, sem memória alocada
    cmp edx, ecx
    sete r8b
    add edx, 0x60
    mov [rsp + 0x24], dl
    push 5
    pop rax
    mov [rsp + 0x30], rax
    push 15
    pop rax
    mov [rsp + 0x38], rax
    mov rcx, rdi
    lea rdx, [rsp + 0x20]
    .byte 0xe8, 0, 0, 0, 0              # Element::SetClass(tela, classe, é a de agora)
    inc esi
    cmp esi, 20
    jb classe
    jmp fim
saldo:
    .byte 0xe8, 0, 0, 0, 0              # CSystem::GetInstance()
    mov rdi, rax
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
    add rsp, 0x48
    pop rdi
    pop rsi
    pop rbp
    pop rbx
    ret
