DEMO     START   1000
FIRST    LDA     FIVE            A <- 記憶體中 FIVE 的字組
         STA     COPY            記憶體中 COPY 的字組 <- A
         J       *               跳到自己：程式停在這裡
FIVE     WORD    5
COPY     RESW    1
         END     FIRST
