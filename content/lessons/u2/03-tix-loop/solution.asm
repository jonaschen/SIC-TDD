SUMN     START   1000
FIRST    LDX     ZERO
         LDA     ZERO
LOOP     TIX     N               X <- X + 1，與 N 比較
         STX     TEMP            ADD 只能加記憶體，先把 X 存起來
         ADD     TEMP            A <- A + X（ADD 不改變 CC）
         JLT     LOOP            X < N 就繼續
         STA     TOTAL
         J       *
N        WORD    10
ZERO     WORD    0
TEMP     RESW    1
TOTAL    RESW    1
         END     FIRST
