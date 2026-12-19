ARRAY    START   1000
.        TOTAL = TABLE 中 5 個字組的總和
FIRST    LDA     ZERO
         STA     INDEX           INDEX：目前的位元組位移（0, 3, 6, ...）
         STA     TOTAL
.        ↓ 在這裡寫迴圈
         J       *
TABLE    WORD    4
         WORD    8
         WORD    15
         WORD    16
         WORD    23
INDEX    RESW    1
TOTAL    RESW    1
ZERO     WORD    0
THREE    WORD    3
K15      WORD    15              5 個字組 × 3 個位元組
         END     FIRST
