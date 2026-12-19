DEMO     START   2000
FIRST    LDA     ALPHA           ALPHA 在後面才定義
         ADD     BETA
         STA     GAMMA
         J       *
ALPHA    WORD    7
BETA     WORD    8
MSG      BYTE    C'HELLO'
GAMMA    RESW    1
BUFFER   RESB    10
LAST     BYTE    X'FF'
         END     FIRST
