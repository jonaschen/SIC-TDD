AVERAGE  START   1000
.        計算 AVG = (X + Y + Z) / 3
FIRST    LDA     X
         J       *
X        WORD    3
Y        WORD    4
Z        WORD    5
THREE    WORD    3
AVG      RESW    1
         END     FIRST
