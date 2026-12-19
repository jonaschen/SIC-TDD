PRINT    START   1000
.        把 MSG 的 4 個字元依序寫到輸出裝置 05
FIRST    LDX     ZERO
         J       *
MSG      BYTE    C'SIC!'
LEN      WORD    4
ZERO     WORD    0
OUTDEV   BYTE    X'05'           輸出裝置編號
         END     FIRST
