SUMR     START   1000
.        TOTAL = 1 + 2 + ... + N，迴圈只能用暫存器指令（不能用 ADD）
FIRST    CLEAR   X
         CLEAR   A
         LDT     N               T <- N
.        ↓ 在這裡寫迴圈
         STA     TOTAL
         J       *
N        WORD    10
TOTAL    RESW    1
         END     FIRST
