FILL     START   1000
FIRST    CLEAR   X
        +LDT     #MAXLEN
         LDCH    =C'Z'
LOOP     STCH    BUF,X
         TIXR    T
         JLT     LOOP
         J       *
         LTORG
BUF      RESB    20
BUFEND   EQU     *
MAXLEN   EQU     BUFEND-BUF
         END     FIRST
