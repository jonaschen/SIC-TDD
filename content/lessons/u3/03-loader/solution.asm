SUM      START   0
FIRST    LDA     A
         ADD     B
         STA     TOTAL
         J       *
A        WORD    10
B        WORD    20
TOTAL    RESW    1
         END     FIRST
