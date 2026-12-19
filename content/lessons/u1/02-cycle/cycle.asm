CYCLE    START   2000
FIRST    LDA     ONE             A <- 1
         ADD     ONE             A <- A + 1
         ADD     ONE             A <- A + 1
         STA     RESULT          RESULT <- A
         J       *
ONE      WORD    1
RESULT   RESW    1
         END     FIRST
