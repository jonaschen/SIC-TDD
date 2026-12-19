ARRAY    START   1000
FIRST    LDA     ZERO
         STA     INDEX
         STA     TOTAL
LOOP     LDX     INDEX           X <- 位移
         LDA     TOTAL
         ADD     TABLE,X         加上 TABLE[位移]
         STA     TOTAL
         LDA     INDEX           位移 += 3
         ADD     THREE
         STA     INDEX
         COMP    K15
         JLT     LOOP
         J       *
TABLE    WORD    4
         WORD    8
         WORD    15
         WORD    16
         WORD    23
INDEX    RESW    1
TOTAL    RESW    1
ZERO     WORD    0
THREE    WORD    3
K15      WORD    15
         END     FIRST
