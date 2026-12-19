ECHO     START   1000
FIRST    TD      INDEV
         JEQ     FIRST
         RD      INDEV           A 最右位元組 <- 輸入
         COMP    ZERO            讀到 00 嗎？
         JEQ     DONE
WAIT     TD      OUTDEV
         JEQ     WAIT
         WD      OUTDEV
         J       FIRST
DONE     J       *
INDEV    BYTE    X'F1'
OUTDEV   BYTE    X'05'
ZERO     WORD    0
         END     FIRST
