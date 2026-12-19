RELOC    START   0
FIRST    LDA     FIVE
         ADD     FIVE
         STA     RESULT
         J       *
FIVE     WORD    5
RESULT   RESW    1
         END     FIRST
