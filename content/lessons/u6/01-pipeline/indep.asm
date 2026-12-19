# 五條互不相依的指令：管線可以每個週期完成一條
        .text
main:   addi    a0, zero, 1
        addi    a1, zero, 2
        addi    a2, zero, 3
        addi    a3, zero, 4
        ebreak                  # 停止
