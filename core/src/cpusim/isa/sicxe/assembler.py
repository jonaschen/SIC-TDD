"""
The SIC/XE assembler: the SIC two-pass assembler with XE instruction formats.

Operand syntax: ``#`` immediate, ``@`` indirect, ``,X`` indexed and a ``+``
before the mnemonic for format 4. Format 3 operands are encoded PC-relative
when the displacement fits in -2048..2047, otherwise base-relative (after a
``BASE`` directive) when it fits in 0..4095; constants up to 4095 are encoded
directly. In a relocatable program (START 0) each format 4 instruction with
a symbolic operand gets an M record for its 20-bit address (Beck Fig. 2.8).
"""

from __future__ import annotations

from ..sic.assembler import AssemblyResult, assemble_with
from ..sic.assembler.optab import OpcodeTable
from ..sic.assembler.pass_one import AssemblyError, PassOne, SourceLine
from ..sic.assembler.pass_two import PassTwo
from ..sic.assembler.symtab import SymbolTable
from .opcodes import BY_MNEMONIC, INSTRUCTIONS, REGISTER_NUMBERS

ZERO_SIZE_DIRECTIVES = frozenset({"BASE", "NOBASE"})
NO_OPERAND = {"RSUB"}


class XEOpcodeTable(OpcodeTable):
    def __init__(self):
        self._opcodes = {spec.mnemonic: spec.opcode for spec in INSTRUCTIONS}

    @staticmethod
    def _split(mnemonic: str) -> tuple[bool, str]:
        extended = mnemonic.startswith("+")
        return extended, mnemonic[1:].upper() if extended else mnemonic.upper()

    def is_mnemonic(self, mnemonic: str) -> bool:
        # "+ADDR" counts as a mnemonic so that Pass 2 can say it has no format 4.
        return self._split(mnemonic)[1] in BY_MNEMONIC

    def get_opcode(self, mnemonic: str) -> int:
        return self._opcodes[self._split(mnemonic)[1]]

    def size(self, mnemonic: str) -> int:
        extended, name = self._split(mnemonic)
        spec = BY_MNEMONIC[name]
        return 4 if extended and spec.format == 3 else spec.format


class XEPassTwo(PassTwo):
    def __init__(self):
        super().__init__(XEOpcodeTable())
        self.base: int | None = None
        self._pending_m: str | None = None

    def run(self, symtab, pass_one, errors):
        self.base = None
        return super().run(symtab, pass_one, errors)

    def _modification(self, line: SourceLine, mnemonic: str) -> str | None:
        record, self._pending_m = self._pending_m, None
        return record

    def _encode(self, line: SourceLine, mnemonic: str, symtab: SymbolTable) -> bytes:
        self._pending_m = None
        if mnemonic in ("BASE", "NOBASE"):
            self.base = None if mnemonic == "NOBASE" else self._value(line, line.operand, symtab)[0]
            return b""
        if not self.optab.is_mnemonic(mnemonic):
            return super()._encode(line, mnemonic, symtab)  # BYTE / WORD / reservations

        name = mnemonic.lstrip("+")
        spec = BY_MNEMONIC[name]
        if mnemonic.startswith("+") and spec.format != 3:
            raise AssemblyError(line.lineno, f"{name} has no format 4")
        opcode = spec.opcode
        if spec.format == 1:
            return bytes([opcode])
        if spec.format == 2:
            return bytes([opcode, self._registers(line, name)])
        return self._format34(line, name, opcode, mnemonic.startswith("+"), symtab)

    # --- Format 2 ---

    def _registers(self, line: SourceLine, name: str) -> int:
        parts = [p.strip().upper() for p in (line.operand or "").split(",") if p.strip()]

        def reg(text: str) -> int:
            if text not in REGISTER_NUMBERS:
                raise AssemblyError(line.lineno, f"Unknown register: {text}")
            return REGISTER_NUMBERS[text]

        def number(text: str, low: int, high: int) -> int:
            if not text.isdigit() or not low <= int(text) <= high:
                raise AssemblyError(line.lineno, f"{name} needs a number {low}-{high}, not {text}")
            return int(text)

        expected = 1 if name in ("CLEAR", "TIXR", "SVC") else 2
        if len(parts) != expected:
            raise AssemblyError(line.lineno, f"{name} takes {expected} operand(s)")
        if name == "SVC":
            return number(parts[0], 0, 15) << 4
        if name in ("CLEAR", "TIXR"):
            return reg(parts[0]) << 4
        if name in ("SHIFTL", "SHIFTR"):
            return reg(parts[0]) << 4 | (number(parts[1], 1, 16) - 1)
        return reg(parts[0]) << 4 | reg(parts[1])

    # --- Formats 3 and 4 ---

    def _value(self, line: SourceLine, text: str | None, symtab: SymbolTable) -> tuple[int, bool]:
        """(value, is_address): a decimal constant, ``*`` or a symbol."""
        if not text:
            raise AssemblyError(line.lineno, "Missing operand")
        if text.isdigit():
            return int(text), False
        if text == "*":
            return line.address, True
        if symtab.has_symbol(text):
            return symtab.get_address(text), True
        raise AssemblyError(line.lineno, f"Undefined symbol: {text}")

    def _format34(self, line, name, opcode, extended, symtab) -> bytes:
        if name in NO_OPERAND:
            return (bytes([opcode | 3, 0x10, 0, 0]) if extended else bytes([opcode | 3, 0, 0]))
        operand = (line.operand or "").strip()
        n, i = 1, 1
        if operand.startswith("#"):
            n, i, operand = 0, 1, operand[1:]
        elif operand.startswith("@"):
            n, i, operand = 1, 0, operand[1:]
        x = 0
        if operand.upper().endswith(",X"):
            x, operand = 1, operand[:-2]
            if not (n and i):
                raise AssemblyError(line.lineno, "Indexing cannot be combined with # or @")
        value, is_address = self._value(line, operand, symtab)
        first = opcode | n << 1 | i

        if extended:
            if not 0 <= value <= 0xFFFFF:
                raise AssemblyError(line.lineno, f"Address {value:X} does not fit in 20 bits")
            if is_address and self.relocatable:
                self._pending_m = f"M{line.address + 1:06X}05"
            word = first << 24 | x << 23 | 1 << 20 | value
            return word.to_bytes(4, "big")

        if not is_address:
            if not 0 <= value <= 0xFFF:
                raise AssemblyError(line.lineno, f"Constant {value} needs format 4 (+{name})")
            b = p = 0
            disp = value
        else:
            disp = value - (line.address + 3)
            if -2048 <= disp <= 2047:
                b, p, disp = 0, 1, disp & 0xFFF
            elif self.base is not None and 0 <= value - self.base <= 4095:
                b, p, disp = 1, 0, value - self.base
            else:
                raise AssemblyError(
                    line.lineno,
                    f"{operand} is out of PC-relative range and not reachable from BASE: "
                    f"use format 4 (+{name})",
                )
        word = first << 16 | x << 15 | b << 14 | p << 13 | disp
        return word.to_bytes(3, "big")


def assemble(source: str) -> AssemblyResult:
    """Assemble SIC/XE source; errors are collected like the SIC assembler does."""
    return assemble_with(source, PassOne(XEOpcodeTable(), ZERO_SIZE_DIRECTIVES), XEPassTwo())
