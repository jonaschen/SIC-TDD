"""Bit-level encoding and decoding of the six RV32I instruction formats."""

from __future__ import annotations


def sext(value: int, bits: int) -> int:
    """Sign-extend the low ``bits`` bits of ``value``."""
    value &= (1 << bits) - 1
    return value - (1 << bits) if value >> (bits - 1) else value


def imm_i(word: int) -> int:
    return sext(word >> 20, 12)


def imm_s(word: int) -> int:
    return sext((word >> 25) << 5 | (word >> 7) & 0x1F, 12)


def imm_b(word: int) -> int:
    value = (
        (word >> 31) << 12 | ((word >> 7) & 1) << 11 | ((word >> 25) & 0x3F) << 5
        | ((word >> 8) & 0xF) << 1
    )
    return sext(value, 13)


def imm_u(word: int) -> int:
    return word >> 12  # the 20-bit upper immediate


def imm_j(word: int) -> int:
    value = (
        (word >> 31) << 20 | ((word >> 12) & 0xFF) << 12 | ((word >> 20) & 1) << 11
        | ((word >> 21) & 0x3FF) << 1
    )
    return sext(value, 21)


def encode_r(opcode, rd, f3, rs1, rs2, f7) -> int:
    return f7 << 25 | rs2 << 20 | rs1 << 15 | f3 << 12 | rd << 7 | opcode


def encode_i(opcode, rd, f3, rs1, imm) -> int:
    return (imm & 0xFFF) << 20 | rs1 << 15 | f3 << 12 | rd << 7 | opcode


def encode_s(opcode, f3, rs1, rs2, imm) -> int:
    imm &= 0xFFF
    return (imm >> 5) << 25 | rs2 << 20 | rs1 << 15 | f3 << 12 | (imm & 0x1F) << 7 | opcode


def encode_b(opcode, f3, rs1, rs2, imm) -> int:
    imm &= 0x1FFF
    return (
        (imm >> 12) << 31 | ((imm >> 5) & 0x3F) << 25 | rs2 << 20 | rs1 << 15 | f3 << 12
        | ((imm >> 1) & 0xF) << 8 | ((imm >> 11) & 1) << 7 | opcode
    )


def encode_u(opcode, rd, imm20) -> int:
    return (imm20 & 0xFFFFF) << 12 | rd << 7 | opcode


def encode_j(opcode, rd, imm) -> int:
    imm &= 0x1FFFFF
    return (
        (imm >> 20) << 31 | ((imm >> 1) & 0x3FF) << 21 | ((imm >> 11) & 1) << 20
        | ((imm >> 12) & 0xFF) << 12 | rd << 7 | opcode
    )


def hi_lo(value: int) -> tuple[int, int]:
    """Split a 32-bit value for ``lui``/``auipc`` + ``addi``: (upper 20 bits, signed low 12)."""
    lo = sext(value, 12)
    hi = ((value - lo) >> 12) & 0xFFFFF
    return hi, lo
