# sum = x + y + z。結果正確，但每個 add 都緊跟在 lw 後面，管線會停頓。
# 重新排列指令（不要增減指令），讓它在 5 級管線上不用停頓。
        .data
x:      .word   7
y:      .word   8
z:      .word   9
sum:    .word   0
        .text
main:   la      t0, x
        lw      a0, 0(t0)
        lw      a1, 4(t0)
        add     a0, a0, a1
        lw      a2, 8(t0)
        add     a0, a0, a2
        sw      a0, 12(t0)
        ebreak
