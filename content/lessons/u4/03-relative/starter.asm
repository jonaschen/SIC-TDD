FAR      START   1000
FIRST    LDA     #7
         STA     RESULT          RESULT 太遠了：組譯錯誤
         J       *
BIG      RESB    4000
RESULT   RESW    1
         END     FIRST
