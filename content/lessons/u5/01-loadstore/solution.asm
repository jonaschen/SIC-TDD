        .data
alpha:  .word   7
beta:   .word   12
gamma:  .word   23
total:  .word   0
        .text
main:   la      t0, alpha
        lw      t1, 0(t0)
        lw      t2, 4(t0)
        lw      t3, 8(t0)
        add     t1, t1, t2
        add     t1, t1, t3
        sw      t1, 12(t0)
        ret
