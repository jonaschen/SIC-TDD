# 把 16 個字組加起來，連續存取陣列
        .data
arr:    .word   1, 2, 3, 4, 5, 6, 7, 8
        .word   9, 10, 11, 12, 13, 14, 15, 16
        .text
main:   la      t0, arr         # t0 指向目前的元素
        li      t1, 16          # 剩下幾個
        li      a0, 0           # 總和
loop:   lw      t2, 0(t0)       # 讀 arr[i]
        add     a0, a0, t2
        addi    t0, t0, 4       # 下一個字組（相鄰位址）
        addi    t1, t1, -1
        bnez    t1, loop
        ebreak
