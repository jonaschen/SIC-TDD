SUMX     START   1000
.        同樣的工作，SIC/XE：可以用暫存器運算，但 ADD 仍然讀記憶體
FIRST    CLEAR   X
         CLEAR   A
         LDT     #15
         LDS     #3
LOOP     ADD     TABLE,X
         ADDR    S,X
         COMPR   X,T
         JLT     LOOP
         STA     TOTAL
         RSUB
TOTAL    RESW    1
TABLE    WORD    10
         WORD    20
         WORD    30
         WORD    40
         WORD    50
         END     FIRST
