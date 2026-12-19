from __future__ import annotations

from dataclasses import dataclass, field

from .directive_handlers import (
    ByteDirectiveHandler,
    ResbDirectiveHandler,
    ReswDirectiveHandler,
    WordDirectiveHandler,
)
from .optab import OpcodeTable
from .parser import LineParser
from .symtab import SymbolTable


class AssemblyError(ValueError):
    """An error in the source program, tied to a line number (1-based)."""

    def __init__(self, line: int, message: str):
        super().__init__(f"Line {line}: {message}")
        self.line = line
        self.message = message


@dataclass
class SourceLine:
    """One statement after Pass 1 (comments and blank lines are not included)."""

    lineno: int  # 1-based line number in the source
    text: str
    label: str | None
    mnemonic: str | None
    operand: str | None
    address: int  # LOCCTR value at this statement
    size: int = 0  # bytes this statement occupies
    symbol_added: bool = False  # whether Pass 1 added the label to SYMTAB


@dataclass
class PassOneResult:
    program_length: int
    execution_start_address: int
    start_address: int = 0
    program_name: str = ""
    lines: list[SourceLine] = field(default_factory=list)
    end_operand: str | None = None


class PassOne:
    """
    Implements Pass One of the SIC assembler.
    This pass reads the source code, assigns an address to every statement,
    builds the symbol table (SYMTAB) and calculates the program length.
    """

    def __init__(self, optab: OpcodeTable | None = None, zero_size: frozenset[str] = frozenset()):
        """
        ``optab`` gives instruction sizes (SIC/XE has formats 1-4);
        ``zero_size`` lists directives that occupy no memory (e.g. ``BASE``).
        """
        self.parser = LineParser()
        self.optab = optab or OpcodeTable()
        self.zero_size = zero_size
        self.directive_handlers = {
            "WORD": WordDirectiveHandler(),
            "RESW": ReswDirectiveHandler(),
            "RESB": ResbDirectiveHandler(),
            "BYTE": ByteDirectiveHandler(),
        }

    def run(
        self, source_lines: list[str], errors: list[AssemblyError] | None = None
    ) -> tuple[SymbolTable, PassOneResult]:
        """
        Executes Pass One of the assembler.

        Args:
            source_lines: A list of strings, where each string is a line of source code.
            errors: If given, errors are appended here and assembly continues;
                otherwise the first error is raised as ``AssemblyError``.

        Returns:
            A tuple containing the populated SymbolTable and the Pass 1 result.
        """

        def fail(lineno: int, message: str) -> None:
            error = AssemblyError(lineno, message)
            if errors is None:
                raise error
            errors.append(error)

        symtab = SymbolTable()
        statements = [
            (n, line)
            for n, line in enumerate(source_lines, start=1)
            if line.strip() and not line.strip().startswith(".")
        ]
        result = PassOneResult(program_length=0, execution_start_address=0)
        if not statements:
            return symtab, result

        locctr = 0
        lineno, text = statements[0]
        label, mnemonic, operand = self.parser.parse(text)
        if mnemonic == "START":
            try:
                locctr = int(operand, 16) if operand else 0
            except ValueError:
                fail(lineno, f"Invalid START address: {operand}")
            result.program_name = label or ""
            line = SourceLine(lineno, text, label, mnemonic, operand, locctr)
            if label:
                symtab.add_symbol(label, locctr)
                line.symbol_added = True
            result.lines.append(line)
            statements = statements[1:]
        result.start_address = locctr
        result.execution_start_address = locctr

        for lineno, text in statements:
            label, mnemonic, operand = self.parser.parse(text)
            line = SourceLine(lineno, text, label, mnemonic, operand, locctr)
            result.lines.append(line)

            if mnemonic == "END":
                result.end_operand = operand
                if operand:
                    if symtab.has_symbol(operand):
                        result.execution_start_address = symtab.get_address(operand)
                    else:
                        try:
                            result.execution_start_address = int(operand, 16)
                        except ValueError:
                            pass  # Pass 2 reports the undefined symbol
                break

            if label:
                if symtab.has_symbol(label):
                    fail(lineno, f"Duplicate symbol found: {label}")
                else:
                    symtab.add_symbol(label, locctr)
                    line.symbol_added = True

            if not mnemonic:
                continue

            if self.optab.is_mnemonic(mnemonic):
                line.size = self.optab.size(mnemonic)
            elif mnemonic.upper() in self.zero_size:
                line.size = 0
            elif mnemonic.upper() in self.directive_handlers:
                try:
                    line.size = self.directive_handlers[mnemonic.upper()].handle(operand)
                except ValueError as e:
                    fail(lineno, str(e))
            else:
                fail(lineno, f"Invalid operation code: {mnemonic}")
            locctr += line.size

        result.program_length = locctr - result.start_address
        return symtab, result
