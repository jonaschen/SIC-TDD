"""RV32I (+ M extension) instruction table: encoding fields and metadata."""

from __future__ import annotations

from dataclasses import dataclass

from ..base import OpClass


@dataclass(frozen=True, slots=True)
class Spec:
    mnemonic: str
    fmt: str  # R, I, S, B, U, J
    opcode: int
    funct3: int = 0
    funct7: int = 0
    op_class: OpClass = OpClass.ALU
    description: str = ""


def _r(m, f3, f7, d):
    return Spec(m, "R", 0x33, f3, f7, OpClass.ALU, d)


def _i(m, f3, d, f7=0):
    return Spec(m, "I", 0x13, f3, f7, OpClass.ALU, d)


INSTRUCTIONS: tuple[Spec, ...] = (
    Spec("lui", "U", 0x37, description="rd = imm << 12"),
    Spec("auipc", "U", 0x17, description="rd = PC + (imm << 12)"),
    Spec("jal", "J", 0x6F, op_class=OpClass.JUMP, description="rd = PC+4; PC += imm"),
    Spec("jalr", "I", 0x67, 0, op_class=OpClass.JUMP, description="rd = PC+4; PC = rs1+imm"),
    Spec("beq", "B", 0x63, 0, op_class=OpClass.BRANCH, description="if rs1 == rs2: PC += imm"),
    Spec("bne", "B", 0x63, 1, op_class=OpClass.BRANCH, description="if rs1 != rs2: PC += imm"),
    Spec("blt", "B", 0x63, 4, op_class=OpClass.BRANCH, description="if rs1 < rs2 (signed)"),
    Spec("bge", "B", 0x63, 5, op_class=OpClass.BRANCH, description="if rs1 >= rs2 (signed)"),
    Spec("bltu", "B", 0x63, 6, op_class=OpClass.BRANCH, description="if rs1 < rs2 (unsigned)"),
    Spec("bgeu", "B", 0x63, 7, op_class=OpClass.BRANCH, description="if rs1 >= rs2 (unsigned)"),
    Spec("lb", "I", 0x03, 0, op_class=OpClass.LOAD, description="rd = sext(M[rs1+imm][7:0])"),
    Spec("lh", "I", 0x03, 1, op_class=OpClass.LOAD, description="rd = sext(M[rs1+imm][15:0])"),
    Spec("lw", "I", 0x03, 2, op_class=OpClass.LOAD, description="rd = M[rs1+imm][31:0]"),
    Spec("lbu", "I", 0x03, 4, op_class=OpClass.LOAD, description="rd = zext(M[rs1+imm][7:0])"),
    Spec("lhu", "I", 0x03, 5, op_class=OpClass.LOAD, description="rd = zext(M[rs1+imm][15:0])"),
    Spec("sb", "S", 0x23, 0, op_class=OpClass.STORE, description="M[rs1+imm] = rs2[7:0]"),
    Spec("sh", "S", 0x23, 1, op_class=OpClass.STORE, description="M[rs1+imm] = rs2[15:0]"),
    Spec("sw", "S", 0x23, 2, op_class=OpClass.STORE, description="M[rs1+imm] = rs2"),
    _i("addi", 0, "rd = rs1 + imm"),
    _i("slti", 2, "rd = rs1 < imm (signed)"),
    _i("sltiu", 3, "rd = rs1 < imm (unsigned)"),
    _i("xori", 4, "rd = rs1 ^ imm"),
    _i("ori", 6, "rd = rs1 | imm"),
    _i("andi", 7, "rd = rs1 & imm"),
    _i("slli", 1, "rd = rs1 << shamt"),
    _i("srli", 5, "rd = rs1 >> shamt (logical)"),
    _i("srai", 5, "rd = rs1 >> shamt (arithmetic)", 0x20),
    _r("add", 0, 0, "rd = rs1 + rs2"),
    _r("sub", 0, 0x20, "rd = rs1 - rs2"),
    _r("sll", 1, 0, "rd = rs1 << rs2"),
    _r("slt", 2, 0, "rd = rs1 < rs2 (signed)"),
    _r("sltu", 3, 0, "rd = rs1 < rs2 (unsigned)"),
    _r("xor", 4, 0, "rd = rs1 ^ rs2"),
    _r("srl", 5, 0, "rd = rs1 >> rs2 (logical)"),
    _r("sra", 5, 0x20, "rd = rs1 >> rs2 (arithmetic)"),
    _r("or", 6, 0, "rd = rs1 | rs2"),
    _r("and", 7, 0, "rd = rs1 & rs2"),
    Spec("fence", "I", 0x0F, 0, op_class=OpClass.SYS, description="memory ordering (no-op here)"),
    Spec("ecall", "I", 0x73, 0, op_class=OpClass.SYS, description="environment call (I/O, exit)"),
    Spec("ebreak", "I", 0x73, 0, op_class=OpClass.SYS, description="breakpoint (stops)"),
    # M extension
    _r("mul", 0, 1, "rd = (rs1 * rs2)[31:0]"),
    _r("mulh", 1, 1, "rd = (rs1 * rs2)[63:32] signed"),
    _r("mulhsu", 2, 1, "rd = (rs1 * rs2)[63:32] signed x unsigned"),
    _r("mulhu", 3, 1, "rd = (rs1 * rs2)[63:32] unsigned"),
    _r("div", 4, 1, "rd = rs1 / rs2 (signed)"),
    _r("divu", 5, 1, "rd = rs1 / rs2 (unsigned)"),
    _r("rem", 6, 1, "rd = rs1 % rs2 (signed)"),
    _r("remu", 7, 1, "rd = rs1 % rs2 (unsigned)"),
)

BY_MNEMONIC = {s.mnemonic: s for s in INSTRUCTIONS}
