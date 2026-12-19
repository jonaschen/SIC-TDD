FAR      START   1000
FIRST    LDA     #7
        +STA     RESULT
         J       *
BIG      RESB    4000
RESULT   RESW    1
         END     FIRST
