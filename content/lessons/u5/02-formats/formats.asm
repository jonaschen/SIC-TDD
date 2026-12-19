        .text
main:   add     a0, a1, a2      # R 格式：三個暫存器
        addi    a0, a0, -1      # I 格式：暫存器 + 12 位元立即值
        lw      t0, -8(sp)      # I 格式（load）
        sw      t0, -4(sp)      # S 格式（store）
        beq     a0, zero, main  # B 格式（條件分支）
        lui     t1, 0x12345     # U 格式（高 20 位元）
        li      t2, 0x800       # 虛擬指令：變成 lui + addi
        jal     ra, main        # J 格式（跳躍並連結）
