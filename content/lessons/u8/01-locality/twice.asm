# 同一個陣列加總兩次
        .data
arr:    .word   1, 2, 3, 4, 5, 6, 7, 8
        .word   9, 10, 11, 12, 13, 14, 15, 16
        .text
main:   li      s0, 2           # 做兩遍
        li      a0, 0
again:  la      t0, arr
        li      t1, 16
loop:   lw      t2, 0(t0)
        add     a0, a0, t2
        addi    t0, t0, 4
        addi    t1, t1, -1
        bnez    t1, loop
        addi    s0, s0, -1
        bnez    s0, again
        ebreak
