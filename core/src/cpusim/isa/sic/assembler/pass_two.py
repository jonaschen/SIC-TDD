"""
Pass Two of the SIC assembler: object code, listing and the object program
(H / T / M / E records, in the column format read by ``cpusim.isa.sic.Loader``).

A program that starts at address 0 is treated as relocatable: every instruction
or WORD whose operand is an address (a relative value) gets an M record, so the
loader can move it. Constants (``EQU`` absolute values, numbers) are not relocated.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .expressions import ExpressionError, Value, evaluate
from .optab import OpcodeTable
from .pass_one import AssemblyError, PassOneResult, SourceLine, literal_key
from .symtab import SymbolTable

MAX_TEXT_BYTES = 30  # a T record holds at most 30 bytes (60 hex digits)
NO_OPERAND = {"RSUB"}


def encode_byte_operand(operand: str) -> bytes:
    """``C'EOF'`` -> b'EOF'; ``X'F1'`` -> b'\\xf1'."""
    kind, body = operand[:1].upper(), operand[2:-1]
    if len(operand) < 3 or operand[1] != "'" or operand[-1] != "'" or "'" in body:
        raise ValueError(f"Invalid BYTE operand format: {operand}")
    if kind == "C":
        return body.encode("latin-1")
    if kind == "X":
        try:
            return bytes.fromhex(body)
        except ValueError:
            raise ValueError(f"Invalid hex constant: {operand}") from None
    raise ValueError(f"Invalid BYTE operand format: {operand}")


def encode_word_operand(operand: str) -> bytes:
    value = int(operand, 10)
    if not -(1 << 23) <= value < (1 << 24):
        raise ValueError(f"WORD value out of range: {operand}")
    return (value & 0xFFFFFF).to_bytes(3, "big")


class TextRecordWriter:
    """Packs object bytes into T records, starting a new one at gaps or when full."""

    def __init__(self):
        self.records: list[str] = []
        self._start: int | None = None
        self._data = bytearray()

    def add(self, address: int, data: bytes) -> list[tuple[int, int]]:
        """Add bytes; returns ``(record index, byte count)`` for each record they went into."""
        pieces: list[tuple[int, int]] = []
        for offset in range(len(data)):
            if self._start is None or len(self._data) == MAX_TEXT_BYTES or (
                self._start + len(self._data) != address + offset
            ):
                self.flush()
                self._start = address + offset
            self._data.append(data[offset])
            index = len(self.records)  # the record being built
            if pieces and pieces[-1][0] == index:
                pieces[-1] = (index, pieces[-1][1] + 1)
            else:
                pieces.append((index, 1))
        return pieces

    def add_unit(self, address: int, data: bytes) -> list[tuple[int, int]]:
        """Add bytes that should not be split across records if they fit in one."""
        if self._data and len(self._data) + len(data) > MAX_TEXT_BYTES >= len(data):
            self.flush()
        return self.add(address, data)

    def flush(self) -> None:
        if self._data:
            self.records.append(f"T{self._start:06X}{len(self._data):02X}{self._data.hex().upper()}")
        self._start = None
        self._data = bytearray()


@dataclass
class PassTwoStep:
    """What Pass Two did with one source line (for the assembler animation)."""

    line: int
    code: str  # object code in hex
    pieces: list[tuple[int, int]] = field(default_factory=list)  # (T record, bytes)
    modification: str | None = None  # M record added for this line
    flush: bool = False  # RESW / RESB ended the current T record
    error: str | None = None


@dataclass
class PassTwoResult:
    code: dict[int, bytes]  # statement index (in PassOneResult.lines) -> object code
    object_program: str
    steps: list[PassTwoStep]
    relocatable: bool


class PassTwo:
    def __init__(self, optab: OpcodeTable | None = None):
        self.optab = optab or OpcodeTable()
        self.relocatable = False
        self._pending_m: str | None = None  # M record requested by the statement just encoded
        self.literals: dict[str, int] = {}

    def run(
        self, symtab: SymbolTable, pass_one: PassOneResult, errors: list[AssemblyError]
    ) -> PassTwoResult:
        """
        Encodes every statement and builds the object program. Errors are
        appended to ``errors``.
        """
        code: dict[int, bytes] = {}
        steps: list[PassTwoStep] = []
        modifications: list[str] = []
        writer = TextRecordWriter()
        relocatable = self.relocatable = pass_one.start_address == 0
        self.literals = pass_one.literals

        for index, line in enumerate(pass_one.lines):
            mnemonic = (line.mnemonic or "").upper()
            step = PassTwoStep(line.lineno, "")
            steps.append(step)
            try:
                data = self._encode(line, mnemonic, symtab)
            except AssemblyError as e:
                errors.append(e)
                step.error = e.message
                continue
            if data:
                code[index] = data
                step.code = data.hex().upper()
                step.pieces = writer.add_unit(line.address, data)
                step.modification = self._modification(line, mnemonic)
                if step.modification:
                    modifications.append(step.modification)
            elif mnemonic in ("RESW", "RESB"):
                writer.flush()
                step.flush = True

        writer.flush()
        if pass_one.end_operand and not symtab.has_symbol(pass_one.end_operand):
            try:
                int(pass_one.end_operand, 16)
            except ValueError:
                end_line = pass_one.lines[-1].lineno
                errors.append(AssemblyError(end_line, f"Undefined symbol: {pass_one.end_operand}"))

        name = pass_one.program_name[:6]
        header = f"H{name:<6}{pass_one.start_address:06X}{pass_one.program_length:06X}"
        end = f"E{pass_one.execution_start_address:06X}"
        program = "\n".join([header, *writer.records, *modifications, end])
        return PassTwoResult(code, program, steps, relocatable)

    def _modification(self, line: SourceLine, mnemonic: str) -> str | None:
        """
        The M record for this statement, if the loader must relocate it: in a
        relocatable SIC program, an instruction whose 15-bit address field holds
        an address (the 4 half-bytes after the opcode), or a WORD holding one.
        """
        record, self._pending_m = self._pending_m, None
        return record

    def _encode(self, line: SourceLine, mnemonic: str, symtab: SymbolTable) -> bytes:
        operand = line.operand
        self._pending_m = None
        try:
            if self.optab.is_mnemonic(mnemonic):
                opcode = self.optab.get_opcode(mnemonic)
                address, indexed, relative = self._address(line, operand, symtab, mnemonic)
                if relative and self.relocatable:
                    self._pending_m = f"M{line.address + 1:06X}04"
                word = (opcode << 16) | (0x8000 if indexed else 0) | address
                return word.to_bytes(3, "big")
            if mnemonic == "BYTE":
                return encode_byte_operand(operand or "")
            if mnemonic == "WORD":
                if operand and not operand.lstrip("-").isdigit():
                    # An expression: a pointer (relocated like any address) or a computed constant.
                    value = self.value(line, operand, symtab)
                    if value.is_address and self.relocatable:
                        self._pending_m = f"M{line.address:06X}06"
                    return encode_word_operand(str(value.value))
                return encode_word_operand(operand or "")
        except AssemblyError:
            raise
        except ValueError as e:
            raise AssemblyError(line.lineno, str(e)) from None
        return b""

    def value(self, line: SourceLine, text: str, symtab: SymbolTable) -> Value:
        """An operand's value: a literal (its address in the pool) or an expression."""
        key = literal_key(text)
        if key is not None:
            if key not in self.literals:
                raise AssemblyError(line.lineno, f"Unknown literal: {text}")
            return Value(self.literals[key], 1)
        try:
            return evaluate(text, symtab, line.address)
        except ExpressionError as e:
            raise AssemblyError(line.lineno, str(e)) from None

    def _address(
        self, line: SourceLine, operand: str | None, symtab: SymbolTable, mnemonic: str
    ) -> tuple[int, bool, bool]:
        """(address, indexed, relative) of a SIC instruction's operand."""
        if mnemonic in NO_OPERAND:
            return 0, False, False  # anything after the mnemonic is a comment
        if operand is None:
            raise AssemblyError(line.lineno, f"{mnemonic} requires an operand")
        text, indexed = operand, False
        if operand.upper().endswith(",X"):
            text, indexed = operand[:-2], True
        value = self.value(line, text, symtab)
        if not 0 <= value.value <= 0x7FFF:
            raise AssemblyError(line.lineno, f"Address {value.value:X} does not fit in 15 bits")
        return value.value, indexed, value.is_address
