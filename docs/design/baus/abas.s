.intel_syntax noprefix
.globl abas
# Clique do baú expandido (rcx, rdx, r8, r9 = lista de argumentos da tela). Sem argumento segue o original; com 1 a 5 manda "/bau n".
abas:
  sub rsp, 0x38
  mov rcx, [r9]
  mov rax, [r9+8]
  sub rax, rcx
  cmp rax, 0x28
  jne antigo
  lea rdx, [rsp+0x20]
  and dword ptr [rdx], 0
  call inteiro
  mov eax, [rsp+0x20]
  lea ecx, [rax-1]
  cmp ecx, 5
  jae fim
  add eax, 0x30
  shl eax, 16
  or eax, 0x20
  mov [rsp+0x28], rax
  movabs rax, 0x007500610062002f
  mov [rsp+0x20], rax
  mov rcx, [rip+conexao]
  test rcx, rcx
  je fim
  mov rcx, [rcx+0x10]
  mov rdx, [rip+heroi]
  add rdx, 0x5e
  lea r8, [rsp+0x20]
  call enviar
fim:
  add rsp, 0x38
  ret
antigo:
  add rsp, 0x38
  sub rsp, 0x28
  mov rax, [rip+atributos]
  jmp volta
fim_do_bloco:
