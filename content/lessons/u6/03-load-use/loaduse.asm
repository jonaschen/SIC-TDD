# load 之後馬上使用：即使有 forwarding 也要停一個週期
        .data
x:      .word   7
y:      .word   8
        .text
main:   la      t0, x
        lw      a0, 0(t0)       # 從記憶體讀 x
        add     a2, a0, a0      # 馬上用 a0：load-use 停頓
        lw      a1, 4(t0)       # 讀 y
        add     a3, a1, a1      # 又是 load-use
        ebreak
