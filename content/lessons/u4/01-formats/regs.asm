REGS     START   1000
FIRST    LDA     #10             A <- 10（# 是立即定址，下一課說明）
         LDS     #32             S <- 32
         ADDR    S,A             A <- A + S
         RMO     A,T             T <- A
         CLEAR   X               X <- 0
         COMPR   A,S             比較 A 與 S
         J       *
         END     FIRST
