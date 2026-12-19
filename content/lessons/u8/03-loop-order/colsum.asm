# 8×8 的字組矩陣（逐列存放），一欄一欄加總
        .data
m:      .word    1,  2,  3,  4,  5,  6,  7,  8
        .word    9, 10, 11, 12, 13, 14, 15, 16
        .word   17, 18, 19, 20, 21, 22, 23, 24
        .word   25, 26, 27, 28, 29, 30, 31, 32
        .word   33, 34, 35, 36, 37, 38, 39, 40
        .word   41, 42, 43, 44, 45, 46, 47, 48
        .word   49, 50, 51, 52, 53, 54, 55, 56
        .word   57, 58, 59, 60, 61, 62, 63, 64
sum:    .word   0
        .text
main:   la      s0, m
        li      a0, 0
        li      t0, 0           # j：第幾欄（外層）
col:    li      t1, 0           # i：第幾列（內層）
row:    slli    t2, t1, 5       # i × 32（一列 32 位元組）
        slli    t3, t0, 2       # j × 4
        add     t2, t2, t3
        add     t2, t2, s0
        lw      t4, 0(t2)       # m[i][j]
        add     a0, a0, t4
        addi    t1, t1, 1
        li      t5, 8
        blt     t1, t5, row
        addi    t0, t0, 1
        blt     t0, t5, col
        la      t6, sum
        sw      a0, 0(t6)
        ebreak
