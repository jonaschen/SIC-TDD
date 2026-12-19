CHAR     START   1000
FIRST    LDX     ONE             X <- 1
         LDCH    STR,X           A 最右邊的位元組 <- STR[1]
         J       *
STR      BYTE    C'SIC'
ONE      WORD    1
         END     FIRST
