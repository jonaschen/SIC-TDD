DEREF    START   1000
FIRST    LDA     @PTR
         STA     DEST
         J       *
PTR      WORD    VALX
DEST     RESW    1
VALX     WORD    11
VALY     WORD    22
         END     FIRST
