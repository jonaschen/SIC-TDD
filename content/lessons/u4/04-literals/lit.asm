LIT      START   1000
FIRST    LDA     =C'ABC'         literal：組譯器幫你產生常數
         COMP    =C'ABC'         同一個 literal 只放一份
        +LDT     #MAXLEN         MAXLEN 是 EQU 定義的常數
         J       *
         LTORG                   literal 池放在這裡
BUF      RESB    20
BUFEND   EQU     *
MAXLEN   EQU     BUFEND-BUF      位址相減 = 長度（絕對值）
         END     FIRST
