CMP      START   1000
FIRST    LDA     SEVEN           A <- 7
         COMP    NINE            比較 A 與 9
         JLT     LESS            A < 9 就跳到 LESS
         J       *
LESS     J       *
SEVEN    WORD    7
NINE     WORD    9
         END     FIRST
