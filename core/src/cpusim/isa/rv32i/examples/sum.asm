# Sum 1 + 2 + ... + n, the same job as the SIC loop in unit U2.
        .data
n:      .word   10
total:  .word   0

        .text
main:   la      t0, n
        lw      t1, 0(t0)       # t1 = n (load/store: only lw/sw touch memory)
        li      t2, 0           # t2 = i
        li      a0, 0           # a0 = running total
loop:   addi    t2, t2, 1       # i = i + 1
        add     a0, a0, t2      # total = total + i (registers only)
        blt     t2, t1, loop    # compare and branch in one instruction
        sw      a0, 4(t0)       # total = a0
        li      a7, 1           # print the total
        ecall
        ret                     # back to the monitor
