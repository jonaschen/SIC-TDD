REL      START   0
FIRST    LDX     #0
         LDT     #2
LOOP     LDCH    STR,X           PC 相對 + 索引
         TIXR    T
         JLT     LOOP            往回跳：disp 是負數
        +LDB     #BUF            BUF 太遠，連 B 都要用格式 4 載入
         BASE    BUF             告訴組譯器 B 的內容
         STCH    BUF,X           BUF 太遠：用基底相對
        +JSUB    SUB             格式 4：20 位元位址
         J       *
STR      BYTE    C'XE'
FILL     RESB    3000
BUF      RESB    10
SUB      RSUB
         END     FIRST
