# Fonte do ABAS de launcher/programa.py. Para refazer os bytes, veja contador.s. Os endereços saem zerados; programa.py preenche.
#
# Entra no começo do clique do botão de baú expandido (rcx, rdx, r8 e r9 = argumentos que a tela mandou). O original não olha os
# argumentos, então a tela pode usar o mesmo clique: storage_expand_click(1) a (10) pedem o baú, (11) pede o saldo, (12) organiza o baú. Sem argumento,
# segue o original. Quem faz a troca é o servidor; aqui só sai a mesma mensagem que o jogador digitaria.
.intel_syntax noprefix
.text
abas:
    sub rsp, 0x38
    mov rcx, [r9]
    mov rax, [r9 + 8]
    sub rax, rcx
    cmp rax, 0x28                       # um argumento (Rml::Variant tem 0x28 bytes)
    jne antigo
    lea rdx, [rsp + 0x20]
    and dword ptr [rdx], 0
    .byte 0xe8, 0, 0, 0, 0              # Variant::GetInto<int>(argumento, número)
    mov eax, [rsp + 0x20]
    dec eax
    cmp eax, 12
    jae fim
    shl eax, 4                          # cada texto tem 8 letras de 16 bits, com o zero
    lea r8, [rip + textos]
    add r8, rax
    .byte 0x48, 0x8b, 0x0d, 0, 0, 0, 0  # mov rcx, [conexão]
    test rcx, rcx
    je fim
    mov rcx, [rcx + 0x10]
    .byte 0x48, 0x8b, 0x15, 0, 0, 0, 0  # mov rdx, [herói]
    add rdx, 0x5e
    .byte 0xe8, 0, 0, 0, 0              # SendPublicChatMessage(jogo, nome, texto)
fim:
    add rsp, 0x38
    ret
antigo:
    add rsp, 0x38
    sub rsp, 0x28                       # as duas primeiras instruções do original
    .byte 0x48, 0x8b, 0x05, 0, 0, 0, 0  # mov rax, [atributos do personagem]
    .byte 0xe9, 0, 0, 0, 0              # volta para depois delas
textos:
    .short '/', 'b', 'a', 'u', ' ', '1', 0, 0
    .short '/', 'b', 'a', 'u', ' ', '2', 0, 0
    .short '/', 'b', 'a', 'u', ' ', '3', 0, 0
    .short '/', 'b', 'a', 'u', ' ', '4', 0, 0
    .short '/', 'b', 'a', 'u', ' ', '5', 0, 0
    .short '/', 'b', 'a', 'u', ' ', '6', 0, 0
    .short '/', 'b', 'a', 'u', ' ', '7', 0, 0
    .short '/', 'b', 'a', 'u', ' ', '8', 0, 0
    .short '/', 'b', 'a', 'u', ' ', '9', 0, 0
    .short '/', 'b', 'a', 'u', ' ', '1', '0', 0
    .short '/', 's', 'a', 'l', 'd', 'o', 0, 0
    .short '/', 'o', 'r', 'g', 'a', 'n', 'i', 'z', 'a', 'r', ' ', 'b', 'a', 'u', 0, 0  # a última pode passar das 8 letras
