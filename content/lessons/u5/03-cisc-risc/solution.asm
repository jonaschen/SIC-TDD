        .data
n:      .word   6
table:  .word   31, 7, 58, 12, 44, 9
big:    .word   0
        .text
main:   la      t0, table
        la      t1, n
        lw      t1, 0(t1)
        lw      a0, 0(t0)
loop:   addi    t1, t1, -1
        beqz    t1, done
        addi    t0, t0, 4
        lw      t2, 0(t0)
        ble     t2, a0, loop
        mv      a0, t2
        j       loop
done:   la      t3, big
        sw      a0, 0(t3)
        ret
