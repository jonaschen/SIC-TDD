PRINT    START   1000
FIRST    LDX     ZERO
WAIT     TD      OUTDEV          裝置就緒了嗎？
         JEQ     WAIT            CC '=' 表示忙碌，再等
         LDCH    MSG,X
         WD      OUTDEV          寫出一個字元
         TIX     LEN
         JLT     WAIT
         J       *
MSG      BYTE    C'SIC!'
LEN      WORD    4
ZERO     WORD    0
OUTDEV   BYTE    X'05'
         END     FIRST
