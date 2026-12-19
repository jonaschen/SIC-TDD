        .text
main:   lui     t0, 0xDEADC
        addi    t0, t0, -273    # 0xEEF 當成 12 位元有號數是 -273
        ret
