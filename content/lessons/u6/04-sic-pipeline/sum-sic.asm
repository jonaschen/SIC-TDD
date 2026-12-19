SUMA     START   1000
.        TOTAL = 陣列 TABLE 五個字組的和（SIC：累加器 + 記憶體運算元）
FIRST    LDA     ZERO
         STA     TOTAL
         STA     INDEX
LOOP     LDX     INDEX
         LDA     TOTAL
         ADD     TABLE,X
         STA     TOTAL
         LDA     INDEX
         ADD     THREE
         STA     INDEX
         COMP    LEN
         JLT     LOOP
         RSUB
ZERO     WORD    0
THREE    WORD    3
LEN      WORD    15
INDEX    RESW    1
TOTAL    RESW    1
TABLE    WORD    10
         WORD    20
         WORD    30
         WORD    40
         WORD    50
         END     FIRST
