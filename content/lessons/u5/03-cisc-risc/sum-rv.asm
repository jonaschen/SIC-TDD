# 同樣的工作，RISC-V：只有 lw / sw 碰記憶體，其餘都在暫存器
        .data
table:  .word   10, 20, 30, 40, 50
total:  .word   0
        .text
main:   la      t0, table       # t0 = 指標
        li      t1, 5           # t1 = 剩幾個
        li      a0, 0           # a0 = 總和（放在暫存器）
loop:   lw      t2, 0(t0)
        add     a0, a0, t2
        addi    t0, t0, 4
        addi    t1, t1, -1
        bnez    t1, loop
        la      t3, total
        sw      a0, 0(t3)
        ret
