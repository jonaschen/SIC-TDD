        .data
x:      .word   7
y:      .word   8
z:      .word   9
sum:    .word   0
        .text
main:   la      t0, x
        lw      a0, 0(t0)
        lw      a1, 4(t0)
        lw      a2, 8(t0)
        add     a0, a0, a1
        add     a0, a0, a2
        sw      a0, 12(t0)
        ebreak
