# 迴圈跑 5 次：bnez 前 4 次會跳回去，最後一次不跳
        .text
main:   li      t0, 5
        li      a0, 0
loop:   add     a0, a0, t0
        addi    t0, t0, -1
        bnez    t0, loop
        ebreak
