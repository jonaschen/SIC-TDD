SUM      START   1000
FIRST    LDA     ALPHA           A <- ALPHA
.        ↓ 在這裡繼續：加上 BETA 和 GAMMA，再把結果存到 TOTAL
         J       *
ALPHA    WORD    10
BETA     WORD    20
GAMMA    WORD    30
TOTAL    RESW    1
         END     FIRST
