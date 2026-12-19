SUM      START   1000
FIRST    LDA     ALPHA
         ADD     BETA
         ADD     GAMMA
         STA     TOTAL
         J       *
ALPHA    WORD    10
BETA     WORD    20
GAMMA    WORD    30
TOTAL    RESW    1
         END     FIRST
