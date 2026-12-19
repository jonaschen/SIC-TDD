"""
Pass Two of the SIC assembler: object code, listing and the object program
(H / T / E records, in the column format read by ``cpusim.isa.sic.Loader``).
"""

from __future__ import annotations

from .optab import OpcodeTable
from .pass_one import AssemblyError, PassOneResult, SourceLine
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

    def add(self, address: int, data: bytes) -> None:
        for offset in range(len(data)):
            if self._start is None or len(self._data) == MAX_TEXT_BYTES or (
                self._start + len(self._data) != address + offset
            ):
                self.flush()
                self._start = address + offset
            self._data.append(data[offset])

    def add_unit(self, address: int, data: bytes) -> None:
        """Add bytes that should not be split across records if they fit in one."""
        if self._data and len(self._data) + len(data) > MAX_TEXT_BYTES >= len(data):
            self.flush()
        self.add(address, data)

    def flush(self) -> None:
        if self._data:
            self.records.append(f"T{self._start:06X}{len(self._data):02X}{self._data.hex().upper()}")
        self._start = None
        self._data = bytearray()


class PassTwo:
    def __init__(self):
        self.optab = OpcodeTable()

    def run(
        self, symtab: SymbolTable, pass_one: PassOneResult, errors: list[AssemblyError]
    ) -> tuple[dict[int, bytes], str]:
        """
        Returns the object bytes of every statement (by line number) and the
        object program text. Errors are appended to ``errors``.
        """
        code: dict[int, bytes] = {}
        writer = TextRecordWriter()

        for line in pass_one.lines:
            mnemonic = (line.mnemonic or "").upper()
            try:
                data = self._encode(line, mnemonic, symtab)
            except AssemblyError as e:
                errors.append(e)
                continue
            if data:
                code[line.lineno] = data
                writer.add_unit(line.address, data)
            elif mnemonic in ("RESW", "RESB"):
                writer.flush()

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
        return code, "\n".join([header, *writer.records, end])

    def _encode(self, line: SourceLine, mnemonic: str, symtab: SymbolTable) -> bytes:
        operand = line.operand
        try:
            if self.optab.is_mnemonic(mnemonic):
                opcode = self.optab.get_opcode(mnemonic)
                address, indexed = self._address(line, operand, symtab, mnemonic)
                word = (opcode << 16) | (0x8000 if indexed else 0) | address
                return word.to_bytes(3, "big")
            if mnemonic == "BYTE":
                return encode_byte_operand(operand or "")
            if mnemonic == "WORD":
                return encode_word_operand(operand or "")
        except AssemblyError:
            raise
        except ValueError as e:
            raise AssemblyError(line.lineno, str(e)) from None
        return b""

    @staticmethod
    def _address(
        line: SourceLine, operand: str | None, symtab: SymbolTable, mnemonic: str
    ) -> tuple[int, bool]:
        if mnemonic in NO_OPERAND:
            return 0, False  # anything after the mnemonic is a comment
        if operand is None:
            raise AssemblyError(line.lineno, f"{mnemonic} requires an operand")
        symbol, indexed = operand, False
        if operand.upper().endswith(",X"):
            symbol, indexed = operand[:-2], True
        if symbol == "*":
            address = line.address
        elif symtab.has_symbol(symbol):
            address = symtab.get_address(symbol)
        else:
            raise AssemblyError(line.lineno, f"Undefined symbol: {symbol}")
        if address > 0x7FFF:
            raise AssemblyError(line.lineno, f"Address {address:X} does not fit in 15 bits")
        return address, indexed
