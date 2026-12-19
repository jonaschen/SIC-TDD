TRIPLE3  START   1000
.        主程式：R1 = 3 * X1，R2 = 3 * X2
FIRST    LDA     X1
         JSUB    TRIPLE
         STA     R1
         LDA     X2
         JSUB    TRIPLE
         STA     R2
         J       *
.
.        副程式 TRIPLE：A <- 3 * A
.
TRIPLE   RSUB                    ← 在 RSUB 之前完成它
X1       WORD    7
X2       WORD    -4
THREE    WORD    3
R1       RESW    1
R2       RESW    1
         END     FIRST
