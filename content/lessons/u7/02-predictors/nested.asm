# 外層 4 次 × 內層 3 次：內層的 bnez 每 3 次就有一次不跳
        .text
main:   li      s0, 4           # 外層計數
outer:  li      t0, 3           # 內層計數
inner:  addi    t0, t0, -1
        bnez    t0, inner       # 內層分支
        addi    s0, s0, -1
        bnez    s0, outer       # 外層分支
        ebreak
