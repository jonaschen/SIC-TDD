# COPY: copy input to output until a 00 byte or the end of input,
# like Beck's SIC COPY program (compare them side by side).
        .text
main:   li      a7, 12          # service 12: read a character into a0
loop:   ecall
        blez    a0, done        # 0 = end of record, -1 = end of input
        li      a7, 11          # service 11: print the character in a0
        ecall
        li      a7, 12
        j       loop
done:   li      a7, 10
        ecall
