MAX      START   1000
FIRST    LDA     P
         COMP    Q
         JGT     STORE           P > Q：A 已經是較大的
         LDA     Q               否則改用 Q
STORE    STA     BIG
         J       *
P        WORD    3
Q        WORD    8
BIG      RESW    1
         END     FIRST
