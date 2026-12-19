# 每條指令都用到前一條的結果
        .text
main:   addi    a0, zero, 5     # a0 = 5
        add     a1, a0, a0      # 需要剛算出的 a0
        sub     a2, a1, a0      # 需要 a1（和 a0）
        add     a3, a2, a2      # 需要 a2
        ebreak
