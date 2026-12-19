# 只改 .space 的大小，讓 a[i] 和 b[i] 不再搶同一組快取行
        .data
a:      .word   1, 2, 3, 4, 5, 6, 7, 8
        .space  224             # 補到 256 位元組：改這裡
b:      .word   10, 20, 30, 40, 50, 60, 70, 80
        .text
main:   la      t0, a
        la      t1, b
        li      t2, 8
        li      a0, 0
loop:   lw      t3, 0(t0)       # a[i]
        lw      t4, 0(t1)       # b[i]：和 a[i] 落在同一組！
        add     a0, a0, t3
        add     a0, a0, t4
        addi    t0, t0, 4
        addi    t1, t1, 4
        addi    t2, t2, -1
        bnez    t2, loop
        ebreak
