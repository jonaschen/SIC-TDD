MAX      START   1000
.        BIG = P 與 Q 中較大的那個
FIRST    LDA     P
         STA     BIG
         J       *
P        WORD    3
Q        WORD    8
BIG      RESW    1
         END     FIRST
