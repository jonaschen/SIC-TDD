ECHO     START   1000
.        從輸入裝置 F1 讀字元並寫到輸出裝置 05，讀到位元組 00 就停
FIRST    TD      INDEV
         J       *
INDEV    BYTE    X'F1'
OUTDEV   BYTE    X'05'
ZERO     WORD    0
         END     FIRST
