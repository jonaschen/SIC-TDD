FILL     START   1000
.        把 BUF 的每個位元組都填成 'Z'
FIRST    CLEAR   X
        +LDT     #20             ← 改成用 MAXLEN（不要寫死 20）
         LDCH    ZCHAR           ← 改成 literal，然後刪掉 ZCHAR
LOOP     STCH    BUF,X
         TIXR    T
         JLT     LOOP
         J       *
ZCHAR    BYTE    C'Z'
BUF      RESB    20
BUFEND   EQU     *
         END     FIRST
