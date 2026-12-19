        .data
x:      .word   5
y:      .word   7
        .text
main:   la      t0, x           # t0 = x 的位址（la 是兩條指令）
        lw      a0, 0(t0)       # a0 = x：load 從記憶體讀
        lw      a1, 4(t0)       # a1 = y：y 在 x 後面 4 個位元組
        add     a2, a0, a1      # a2 = a0 + a1：只用暫存器
        sw      a2, 4(t0)       # y = a2：store 寫回記憶體
        addi    zero, a2, 1     # 寫到 zero（x0）會被忽略
        ret                     # 回到監控程式
