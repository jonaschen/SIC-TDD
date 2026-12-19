        .data
alpha:  .word   7
beta:   .word   12
gamma:  .word   23
total:  .word   0
        .text
main:   la      t0, alpha       # t0 指向資料區的開頭
        # ↓ 用 lw 讀出三個字組，相加，再用 sw 存到 total
        ret
