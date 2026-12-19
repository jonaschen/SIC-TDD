CALL     START   1000
FIRST    JSUB    SUB             L <- 返回位址，跳到 SUB
         J       *               SUB 返回後回到這裡
SUB      LDA     ONE
         RSUB                    PC <- L
ONE      WORD    1
         END     FIRST
