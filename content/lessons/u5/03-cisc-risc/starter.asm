# big = table 中最大的數（n 個字組）
        .data
n:      .word   6
table:  .word   31, 7, 58, 12, 44, 9
big:    .word   0
        .text
main:   la      t0, table
        la      t1, n
        lw      t1, 0(t1)       # t1 = n
        lw      a0, 0(t0)       # a0 = 目前最大 = table[0]
        # ↓ 走過其餘的元素，遇到更大的就更新 a0
        la      t3, big
        sw      a0, 0(t3)
        ret
