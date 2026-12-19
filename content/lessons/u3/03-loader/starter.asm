SUM      START   1000
.        讓這個程式不論被載入到哪裡都能正確執行
FIRST    LDA     A
         ADD     B
         STA     TOTAL
         J       *
A        WORD    10
B        WORD    20
TOTAL    RESW    1
         END     FIRST
