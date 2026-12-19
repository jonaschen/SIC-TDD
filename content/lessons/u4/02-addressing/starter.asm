DEREF    START   1000
.        DEST <- PTR 指到的那個字組的值
FIRST    LDA     PTR             ← 這樣只拿到 PTR 本身（一個位址）
         STA     DEST
         J       *
PTR      WORD    VALX
DEST     RESW    1
VALX     WORD    11
VALY     WORD    22
         END     FIRST
