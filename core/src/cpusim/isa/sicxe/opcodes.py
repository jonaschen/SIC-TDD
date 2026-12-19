"""
SIC/XE instruction table: every SIC instruction plus the XE additions.

``format`` is 1 or 2 for those formats, and 3 for instructions that can be
written in format 3 or (with a ``+`` prefix) format 4.
"""

from ..base import OpClass
from ..sic.opcodes import INSTRUCTIONS as SIC_INSTRUCTIONS
from ..sic.opcodes import InstrSpec

_A = OpClass
_F = ("F",)

XE_ONLY: tuple[InstrSpec, ...] = (
    # Load / store of the XE registers
    InstrSpec("LDB", 0x68, 3, _A.LOAD, writes=("B",), mem_read=True),
    InstrSpec("LDS", 0x6C, 3, _A.LOAD, writes=("S",), mem_read=True),
    InstrSpec("LDT", 0x74, 3, _A.LOAD, writes=("T",), mem_read=True),
    InstrSpec("LDF", 0x70, 3, _A.LOAD, writes=_F, mem_read=True),
    InstrSpec("STB", 0x78, 3, _A.STORE, reads=("B",), mem_write=True),
    InstrSpec("STS", 0x7C, 3, _A.STORE, reads=("S",), mem_write=True),
    InstrSpec("STT", 0x84, 3, _A.STORE, reads=("T",), mem_write=True),
    InstrSpec("STF", 0x80, 3, _A.STORE, reads=_F, mem_write=True),
    # Floating point
    InstrSpec("ADDF", 0x58, 3, _A.ALU, reads=_F, writes=_F, mem_read=True),
    InstrSpec("SUBF", 0x5C, 3, _A.ALU, reads=_F, writes=_F, mem_read=True),
    InstrSpec("MULF", 0x60, 3, _A.ALU, reads=_F, writes=_F, mem_read=True),
    InstrSpec("DIVF", 0x64, 3, _A.ALU, reads=_F, writes=_F, mem_read=True),
    InstrSpec("COMPF", 0x88, 3, _A.ALU, reads=_F, writes=("SW",), mem_read=True),
    InstrSpec("FIX", 0xC4, 1, _A.ALU, reads=_F, writes=("A",)),
    InstrSpec("FLOAT", 0xC0, 1, _A.ALU, reads=("A",), writes=_F),
    InstrSpec("NORM", 0xC8, 1, _A.ALU, reads=_F, writes=_F),
    # Register-to-register (format 2)
    InstrSpec("ADDR", 0x90, 2, _A.ALU),
    InstrSpec("SUBR", 0x94, 2, _A.ALU),
    InstrSpec("MULR", 0x98, 2, _A.ALU),
    InstrSpec("DIVR", 0x9C, 2, _A.ALU),
    InstrSpec("COMPR", 0xA0, 2, _A.ALU, writes=("SW",)),
    InstrSpec("SHIFTL", 0xA4, 2, _A.ALU),
    InstrSpec("SHIFTR", 0xA8, 2, _A.ALU),
    InstrSpec("RMO", 0xAC, 2, _A.ALU),
    InstrSpec("CLEAR", 0xB4, 2, _A.ALU),
    InstrSpec("TIXR", 0xB8, 2, _A.ALU, reads=("X",), writes=("X", "SW")),
    InstrSpec("SVC", 0xB0, 2, _A.SYS),
    # System / I/O channels (privileged; not simulated)
    InstrSpec("LPS", 0xD0, 3, _A.SYS, writes=("SW",), mem_read=True, privileged=True),
    InstrSpec("STI", 0xD4, 3, _A.SYS, mem_read=True, privileged=True),
    InstrSpec("SSK", 0xEC, 3, _A.SYS, reads=("A",), privileged=True),
    InstrSpec("SIO", 0xF0, 1, _A.IO, privileged=True),
    InstrSpec("HIO", 0xF4, 1, _A.IO, privileged=True),
    InstrSpec("TIO", 0xF8, 1, _A.IO, writes=("SW",), privileged=True),
)

INSTRUCTIONS: tuple[InstrSpec, ...] = (
    *(spec for spec in SIC_INSTRUCTIONS if not spec.xe_only),
    *XE_ONLY,
)

# All opcodes are multiples of 4: in formats 3/4 the low 2 bits of the first byte are n and i.
BY_OPCODE: dict[int, InstrSpec] = {spec.opcode: spec for spec in INSTRUCTIONS}
BY_MNEMONIC: dict[str, InstrSpec] = {spec.mnemonic: spec for spec in INSTRUCTIONS}

# Register numbers used in format 2 instructions
REGISTER_NUMBERS: dict[str, int] = {"A": 0, "X": 1, "L": 2, "B": 3, "S": 4, "T": 5, "F": 6,
                                    "PC": 8, "SW": 9}
REGISTER_NAMES: dict[int, str] = {n: name for name, n in REGISTER_NUMBERS.items()}
