PROG     START   1000
FIRST    LDA     ALPHA
         ADD     BETA
         STCH    BUF,X
         J       *
ALPHA    WORD    5
BETA     WORD    -1
MSG      BYTE    C'EOF'
DEV      BYTE    X'F1'
BUF      RESB    4
TAIL     WORD    1
         END     FIRST
