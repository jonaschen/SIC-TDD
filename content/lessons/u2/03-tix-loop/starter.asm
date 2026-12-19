SUMN     START   1000
.        TOTAL = 1 + 2 + ... + N
FIRST    LDX     ZERO            X 當計數器
         LDA     ZERO            A 累加總和
.        ↓ 在這裡寫迴圈
         STA     TOTAL
         J       *
N        WORD    10
ZERO     WORD    0
TEMP     RESW    1
TOTAL    RESW    1
         END     FIRST
