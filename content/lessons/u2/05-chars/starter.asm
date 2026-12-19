COPYSTR  START   1000
.        把 STR1 的 5 個字元複製到 STR2
FIRST    LDX     ZERO
.        ↓ 在這裡寫迴圈
         J       *
STR1     BYTE    C'HELLO'
STR2     RESB    5
FIVE     WORD    5
ZERO     WORD    0
         END     FIRST
