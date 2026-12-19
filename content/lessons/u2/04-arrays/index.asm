INDEX    START   1000
FIRST    LDX     SIX             X <- 6
         LDA     TABLE,X         A <- 位址 TABLE + 6 的字組
         J       *
TABLE    WORD    100             TABLE + 0
         WORD    200             TABLE + 3
         WORD    300             TABLE + 6
SIX      WORD    6
         END     FIRST
