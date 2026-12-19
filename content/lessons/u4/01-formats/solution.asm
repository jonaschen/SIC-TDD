SUMR     START   1000
FIRST    CLEAR   X
         CLEAR   A
         LDT     N
LOOP     TIXR    T               X <- X + 1，比較 X 與 T
         ADDR    X,A             A <- A + X（不改變 CC）
         JLT     LOOP
         STA     TOTAL
         J       *
N        WORD    10
TOTAL    RESW    1
         END     FIRST
