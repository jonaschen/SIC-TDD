AVERAGE  START   1000
FIRST    LDA     X
         ADD     Y
         ADD     Z
         DIV     THREE
         STA     AVG
         J       *
X        WORD    3
Y        WORD    4
Z        WORD    5
THREE    WORD    3
AVG      RESW    1
         END     FIRST
