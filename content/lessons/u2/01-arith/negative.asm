NEG      START   1000
FIRST    LDA     THREE           A <- 3
         SUB     FIVE            A <- A - 5
         J       *
THREE    WORD    3
FIVE     WORD    5
         END     FIRST
