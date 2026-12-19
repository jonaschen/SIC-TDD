MODES    START   1000
FIRST    LDA     FIVE            簡單定址：A <- M[FIVE]
         LDA     #FIVE           立即定址：A <- FIVE 的位址
         LDA     #7              立即定址：A <- 7
         LDA     @PTR            間接定址：A <- M[M[PTR]]
         J       *
FIVE     WORD    5
PTR      WORD    FIVE            PTR 存著 FIVE 的位址
         END     FIRST
