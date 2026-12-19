"""
The single source of truth for SIC instructions.

Both the CPU decoder and the assembler's OPTAB are built from this table, so
an instruction is declared once with its opcode, format and the metadata that
microarchitecture models need (operand registers, memory access, class).
"""

from dataclasses import dataclass

from ..base import OpClass


@dataclass(frozen=True, slots=True)
class InstrSpec:
    mnemonic: str
    opcode: int
    format: int  # length in bytes
    op_class: OpClass
    reads: tuple[str, ...] = ()  # registers read (besides X for indexed addressing)
    writes: tuple[str, ...] = ()  # registers written (PC excluded)
    mem_read: bool = False
    mem_write: bool = False
    privileged: bool = False
    xe_only: bool = False  # not part of the standard SIC instruction set


_A = OpClass  # short alias for the table below

INSTRUCTIONS: tuple[InstrSpec, ...] = (
    # Load / store
    InstrSpec("LDA", 0x00, 3, _A.LOAD, writes=("A",), mem_read=True),
    InstrSpec("LDX", 0x04, 3, _A.LOAD, writes=("X",), mem_read=True),
    InstrSpec("LDL", 0x08, 3, _A.LOAD, writes=("L",), mem_read=True),
    InstrSpec("LDCH", 0x50, 3, _A.LOAD, reads=("A",), writes=("A",), mem_read=True),
    InstrSpec("STA", 0x0C, 3, _A.STORE, reads=("A",), mem_write=True),
    InstrSpec("STX", 0x10, 3, _A.STORE, reads=("X",), mem_write=True),
    InstrSpec("STL", 0x14, 3, _A.STORE, reads=("L",), mem_write=True),
    InstrSpec("STCH", 0x54, 3, _A.STORE, reads=("A",), mem_write=True),
    InstrSpec("STSW", 0xE8, 3, _A.STORE, reads=("SW",), mem_write=True),
    # Arithmetic / logic
    InstrSpec("ADD", 0x18, 3, _A.ALU, reads=("A",), writes=("A",), mem_read=True),
    InstrSpec("SUB", 0x1C, 3, _A.ALU, reads=("A",), writes=("A",), mem_read=True),
    InstrSpec("MUL", 0x20, 3, _A.ALU, reads=("A",), writes=("A",), mem_read=True),
    InstrSpec("DIV", 0x24, 3, _A.ALU, reads=("A",), writes=("A",), mem_read=True),
    InstrSpec("AND", 0x40, 3, _A.ALU, reads=("A",), writes=("A",), mem_read=True),
    InstrSpec("OR", 0x44, 3, _A.ALU, reads=("A",), writes=("A",), mem_read=True),
    InstrSpec("COMP", 0x28, 3, _A.ALU, reads=("A",), writes=("SW",), mem_read=True),
    InstrSpec("TIX", 0x2C, 3, _A.ALU, reads=("X",), writes=("X", "SW"), mem_read=True),
    # Control transfer
    InstrSpec("J", 0x3C, 3, _A.JUMP),
    InstrSpec("JEQ", 0x30, 3, _A.BRANCH, reads=("SW",)),
    InstrSpec("JGT", 0x34, 3, _A.BRANCH, reads=("SW",)),
    InstrSpec("JLT", 0x38, 3, _A.BRANCH, reads=("SW",)),
    InstrSpec("JSUB", 0x48, 3, _A.JUMP, writes=("L",)),
    InstrSpec("RSUB", 0x4C, 3, _A.JUMP, reads=("L",)),
    # I/O (device number taken from the operand)
    InstrSpec("TD", 0xE0, 3, _A.IO, writes=("SW",), privileged=True),
    InstrSpec("RD", 0xD8, 3, _A.IO, reads=("A",), writes=("A",), privileged=True),
    InstrSpec("WD", 0xDC, 3, _A.IO, reads=("A",), privileged=True),
    # System (SIC/XE instructions used for interrupts and supervisor mode)
    InstrSpec("LPS", 0xD0, 3, _A.SYS, writes=("SW",), mem_read=True, privileged=True, xe_only=True),
    InstrSpec("SVC", 0xB0, 2, _A.SYS, xe_only=True),
)

BY_OPCODE: dict[int, InstrSpec] = {spec.opcode: spec for spec in INSTRUCTIONS}
BY_MNEMONIC: dict[str, InstrSpec] = {spec.mnemonic: spec for spec in INSTRUCTIONS}
