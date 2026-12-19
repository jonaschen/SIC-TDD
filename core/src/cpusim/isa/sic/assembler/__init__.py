"""The SIC two-pass assembler."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .pass_one import AssemblyError, PassOne, SourceLine
from .pass_two import PassTwo


@dataclass
class ListingLine:
    lineno: int
    address: int | None
    label: str | None
    mnemonic: str | None
    operand: str | None
    object_code: str  # hex, empty if the statement generates no code
    source: str
    symbol_added: bool = False


@dataclass
class AssemblyResult:
    object_code: str = ""
    listing: list[ListingLine] = field(default_factory=list)
    symbols: dict[str, int] = field(default_factory=dict)
    errors: list[AssemblyError] = field(default_factory=list)
    program_name: str = ""
    start: int = 0
    length: int = 0
    entry: int = 0

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "object_code": self.object_code,
            "listing": [asdict(line) for line in self.listing],
            "symbols": self.symbols,
            "errors": [{"line": e.line, "message": e.message} for e in self.errors],
            "program_name": self.program_name,
            "start": self.start,
            "length": self.length,
            "entry": self.entry,
        }


def assemble(source: str) -> AssemblyResult:
    """
    Assemble SIC source. Never raises for errors in the source: they are
    collected in ``result.errors`` (sorted by line) and ``object_code`` is empty.
    """
    errors: list[AssemblyError] = []
    symtab, pass_one = PassOne().run(source.splitlines(), errors=errors)
    code, object_program = PassTwo().run(symtab, pass_one, errors)

    listing = [_listing_line(line, code.get(line.lineno, b"")) for line in pass_one.lines]
    errors.sort(key=lambda e: e.line)
    return AssemblyResult(
        object_code="" if errors else object_program,
        listing=listing,
        symbols=symtab.as_dict(),
        errors=errors,
        program_name=pass_one.program_name,
        start=pass_one.start_address,
        length=pass_one.program_length,
        entry=pass_one.execution_start_address,
    )


def _listing_line(line: SourceLine, data: bytes) -> ListingLine:
    return ListingLine(
        lineno=line.lineno,
        address=line.address,
        label=line.label,
        mnemonic=line.mnemonic,
        operand=line.operand,
        object_code=data.hex().upper(),
        source=line.text,
        symbol_added=line.symbol_added,
    )


__all__ = ["AssemblyError", "AssemblyResult", "ListingLine", "assemble"]
