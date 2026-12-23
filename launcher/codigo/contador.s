# Fonte do CONTADOR de launcher/programa.py. Para refazer os bytes: clang --target=x86_64-w64-mingw32 -c contador.s -o contador.o
# e llvm-objcopy -O binary -j .text contador.o contador.bin. Os quatro "call" saem zerados; programa.py preenche.
#
# Entra no lugar de BuildIconDecorator(retorno, efeito), dentro de CBuffStrip::SyncRmlModel. A original devolve
# image(atlas1-55); esta acrescenta "></i><b class="n4">0:08</b>, e o buff_strip.rml do tema monta o ícone e o tempo com isso.
# n4 e n5 são o número de letras, para o tema escolher o tamanho. Com hora são duas linhas: <b class="nh">1h<br/>05:30</b>.
# Efeito sem tempo ganha só o fecho "></i>.
.intel_syntax noprefix
.text
contador:
    push rbx
    push rsi
    push rdi
    sub rsp, 0x70
    mov rbx, rcx
    mov esi, edx
    .byte 0xe8, 0, 0, 0, 0              # BuildIconDecorator(retorno, efeito)
    .byte 0xe8, 0, 0, 0, 0              # TheBuffTimeControl()
    mov rcx, rax
    lea rdx, [rsp + 0x20]
    mov r8d, esi
    .byte 0xe8, 0, 0, 0, 0              # GetRemainingMilliseconds(controle, opcional, efeito)
    cmp byte ptr [rsp + 0x28], 0
    je sem_tempo
    mov rax, [rsp + 0x20]
    test rax, rax
    je sem_tempo
    add rax, 999                        # arredonda para cima, como a dica do jogo
    xor edx, edx
    mov ecx, 1000
    div rcx
    lea rdi, [rsp + 0x60]               # escreve de trás para a frente, a partir daqui
    mov r9, rdi
    mov dword ptr [rdi], 0x3e622f3c     # </b>
    mov r11d, 10
    push 2
    pop r10                             # segundos e depois minutos, com dois dígitos
campo:
    xor edx, edx
    push 60
    pop rcx
    div rcx
    mov r8, rax
    mov eax, edx
    xor edx, edx
    div r11d
    add al, '0'
    add dl, '0'
    sub rdi, 3
    mov byte ptr [rdi], ':'
    mov [rdi + 1], al
    mov [rdi + 2], dl
    mov rax, r8
    dec r10d
    jne campo
    test rax, rax
    jne hora
    inc rdi                             # sem hora: tira os dois-pontos e o zero da frente do minuto
    cmp byte ptr [rdi], '0'
    jne pronto
    inc rdi
    jmp pronto
hora:                                   # com hora: "h", quebra de linha e o resto; o minuto fica com dois dígitos
    sub rdi, 5
    mov dword ptr [rdi], 0x72623c68     # h<br
    mov word ptr [rdi + 4], 0x3e2f      # />
digito:
    xor edx, edx
    div r11
    add dl, '0'
    dec rdi
    mov [rdi], dl
    test rax, rax
    jne digito
    mov al, 'h'
    jmp montar
pronto:
    mov eax, r9d
    sub eax, edi
    add al, '0'
montar:
    movups xmm0, [rip + inicio]
    mov ecx, [rip + inicio + 16]
    sub rdi, 20
    movups [rdi], xmm0
    mov [rdi + 16], ecx
    mov [rdi + 17], al
    mov rdx, rdi
    lea r8, [r9 + 4]
    sub r8, rdi
    jmp juntar
sem_tempo:
    lea rdx, [rip + inicio]
    push 6
    pop r8
juntar:
    mov rcx, rbx
    .byte 0xe8, 0, 0, 0, 0              # std::string::append(texto, tamanho)
    mov rax, rbx
    add rsp, 0x70
    pop rdi
    pop rsi
    pop rbx
    ret
inicio:
    .ascii "\"></i><b class=\"n0\">"
