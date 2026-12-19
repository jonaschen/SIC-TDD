"""The SIC two-pass assembler."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .pass_one import AssemblyError, PassOne, SourceLine
from .pass_two import PassTwo, PassTwoStep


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
    size: int = 0  # bytes the statement occupies (LOCCTR increment)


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
    relocatable: bool = False
    pass_two: list[PassTwoStep] = field(default_factory=list)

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
            "relocatable": self.relocatable,
        }

    def process(self) -> dict[str, Any]:
        """
        Step-by-step record of both passes, for the assembler animation: Pass 1
        assigns addresses (LOCCTR) and grows SYMTAB, Pass 2 emits object code
        into T records (``pieces``: record index and byte count) and M records.
        """
        pass_one = [
            {
                "line": line.lineno,
                "locctr": line.address,
                "size": line.size,
                "symbol": line.label if line.symbol_added else None,
            }
            for line in self.listing
        ]
        pass_two = [
            {
                "line": step.line,
                "code": step.code,
                "pieces": [list(piece) for piece in step.pieces],
                "modification": step.modification,
                "flush": step.flush,
                "error": step.error,
            }
            for step in self.pass_two
        ]
        records = self.object_code.splitlines()
        return {"pass1": pass_one, "pass2": pass_two, "records": records}


def assemble(source: str) -> AssemblyResult:
    """
    Assemble SIC source. Never raises for errors in the source: they are
    collected in ``result.errors`` (sorted by line) and ``object_code`` is empty.
    """
    return assemble_with(source, PassOne(), PassTwo())


def assemble_with(source: str, first: PassOne, second: PassTwo) -> AssemblyResult:
    """Run the two passes (SIC/XE plugs in its own) and collect the result."""
    errors: list[AssemblyError] = []
    symtab, pass_one = first.run(source.splitlines(), errors=errors)
    two = second.run(symtab, pass_one, errors)

    listing = [_listing_line(line, two.code.get(i, b"")) for i, line in enumerate(pass_one.lines)]
    errors.sort(key=lambda e: e.line)
    return AssemblyResult(
        object_code="" if errors else two.object_program,
        listing=listing,
        symbols=symtab.as_dict(),
        errors=errors,
        program_name=pass_one.program_name,
        start=pass_one.start_address,
        length=pass_one.program_length,
        entry=pass_one.execution_start_address,
        relocatable=two.relocatable,
        pass_two=two.steps,
    )


def _listing_line(line: SourceLine, data: bytes) -> ListingLine:
    return ListingLine(
        lineno=line.lineno,
        address=line.address,
        label=line.label,
        mnemonic=None if line.literal else line.mnemonic,
        operand=line.literal or line.operand,
        object_code=data.hex().upper(),
        source=line.text,
        symbol_added=line.symbol_added,
        size=line.size,
    )


__all__ = ["AssemblyError", "AssemblyResult", "ListingLine", "assemble", "assemble_with"]
