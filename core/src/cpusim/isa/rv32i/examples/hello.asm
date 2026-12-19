# Hello, RISC-V: print a string with an environment call.
        .data
msg:    .asciz  "Hello, RISC-V!\n"

        .text
main:   la      a0, msg         # a0 = address of the string
        li      a7, 4           # service 4: print string
        ecall
        li      a7, 10          # service 10: exit
        ecall
