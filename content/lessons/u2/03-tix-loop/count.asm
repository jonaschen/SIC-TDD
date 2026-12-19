COUNT    START   1000
FIRST    LDX     ZERO            X <- 0
LOOP     TIX     THREE           X <- X + 1，再比較 X 與 3
         JLT     LOOP            X < 3 就再繞一圈
         J       *
ZERO     WORD    0
THREE    WORD    3
         END     FIRST
