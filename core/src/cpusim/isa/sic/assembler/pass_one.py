from __future__ import annotations

from dataclasses import dataclass, field

from .directive_handlers import (
    ByteDirectiveHandler,
    ResbDirectiveHandler,
    ReswDirectiveHandler,
    WordDirectiveHandler,
)
from .expressions import ExpressionError, evaluate
from .optab import OpcodeTable
from .parser import LineParser
from .symtab import SymbolTable

# Statements that take no operand: whatever follows the mnemonic is a comment.
NO_OPERAND = frozenset({"RSUB", "LTORG", "NOBASE", "FIX", "FLOAT", "NORM", "SIO", "HIO", "TIO"})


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
    literal: str | None = None  # for a literal-pool entry: the literal, e.g. "=C'EOF'"


@dataclass
class PassOneResult:
    program_length: int
    execution_start_address: int
    start_address: int = 0
    program_name: str = ""
    lines: list[SourceLine] = field(default_factory=list)
    end_operand: str | None = None
    literals: dict[str, int] = field(default_factory=dict)  # LITTAB: literal -> address


def literal_key(operand: str) -> str | None:
    """The LITTAB key of a literal operand (``=C'EOF'``, ``=X'05'``, ``=3``), or None."""
    if not operand.startswith("="):
        return None
    body = operand[1:]
    if body[:2].upper() == "X'":
        return "=" + body.upper()
    if body[:2].upper() == "C'":
        return "=C" + body[1:]
    return operand


def literal_constant(key: str) -> tuple[str, str]:
    """The constant a literal stands for: ``("BYTE", "C'EOF'")`` or ``("WORD", "3")``."""
    body = key[1:]
    return ("BYTE", body) if body[:2].upper() in ("C'", "X'") else ("WORD", body)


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

        pool: list[str] = []  # literals waiting for LTORG or END
        saved_locctr: int | None = None  # LOCCTR before ORG moved it
        highest = locctr

        def place_literals(lineno: int) -> None:
            nonlocal locctr
            for key in pool:
                directive, constant = literal_constant(key)
                line = SourceLine(
                    lineno, f"*        {key}", "*", directive, constant, locctr, literal=key
                )
                try:
                    line.size = self.directive_handlers[directive].handle(constant)
                except ValueError as e:
                    fail(lineno, f"Invalid literal {key}: {e}")
                result.literals[key] = locctr
                result.lines.append(line)
                locctr += line.size
            pool.clear()

        for lineno, text in statements:
            label, mnemonic, operand = self.parser.parse(text)
            upper = (mnemonic or "").upper()
            if upper.lstrip("+") in NO_OPERAND:
                operand = None
            line = SourceLine(lineno, text, label, mnemonic, operand, locctr)
            result.lines.append(line)

            key = literal_key((operand or "").lstrip("+"))
            if key and key not in pool and key not in result.literals:
                pool.append(key)

            if upper == "EQU":
                if not label:
                    fail(lineno, "EQU needs a label")
                    continue
                try:
                    value = evaluate(operand or "", symtab, locctr)
                except ExpressionError as e:
                    fail(lineno, f"EQU {operand}: {e} (symbols must be defined before EQU)")
                    continue
                if symtab.has_symbol(label):
                    fail(lineno, f"Duplicate symbol found: {label}")
                else:
                    symtab.add_symbol(label, value.value, absolute=not value.is_address)
                    line.symbol_added = True
                continue

            if upper == "ORG":
                if operand:
                    try:
                        value = evaluate(operand, symtab, locctr)
                    except ExpressionError as e:
                        fail(lineno, f"ORG {operand}: {e}")
                        continue
                    if saved_locctr is None:
                        saved_locctr = locctr
                    locctr = value.value
                elif saved_locctr is not None:
                    locctr, saved_locctr = saved_locctr, None
                else:
                    fail(lineno, "ORG without an operand must follow an ORG with one")
                if label:
                    fail(lineno, "ORG cannot have a label")
                highest = max(highest, locctr)
                continue

            if upper == "LTORG":
                place_literals(lineno)
                highest = max(highest, locctr)
                continue

            if mnemonic == "END":
                result.end_operand = operand
                place_literals(lineno)
                highest = max(highest, locctr)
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
            highest = max(highest, locctr)
        else:
            place_literals(statements[-1][0] if statements else 0)  # no END
            highest = max(highest, locctr)

        result.program_length = highest - result.start_address
        return symtab, result
