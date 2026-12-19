COPYSTR  START   1000
FIRST    LDX     ZERO
MOVECH   LDCH    STR1,X          A <- STR1[X]
         STCH    STR2,X          STR2[X] <- A
         TIX     FIVE            X <- X + 1，與 5 比較
         JLT     MOVECH
         J       *
STR1     BYTE    C'HELLO'
STR2     RESB    5
FIVE     WORD    5
ZERO     WORD    0
         END     FIRST
