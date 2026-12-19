"""
A two-pass RV32I assembler with the common pseudo-instructions.

Programs have a ``.text`` section (code, from address 0) and a ``.data``
section (from ``DATA_BASE``). The result uses the same ``AssemblyResult`` and
H / T / E object program as the SIC assemblers, so the listing, the assembler
animation and the loader work unchanged. Execution starts at ``main`` (or
``_start``) if defined, otherwise at the first instruction.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..sic.assembler import AssemblyResult, ListingLine
from ..sic.assembler.pass_one import AssemblyError
from ..sic.assembler.pass_two import PassTwoStep, TextRecordWriter
from . import encoding as enc
from .opcodes import BY_MNEMONIC
from .registers import register_number

TEXT_BASE = 0x0000
DATA_BASE = 0x2000

# Pseudo-instructions: name -> size in bytes (li and la are decided per use)
PSEUDO = {
    "nop": 4, "mv": 4, "not": 4, "neg": 4, "seqz": 4, "snez": 4, "sltz": 4, "sgtz": 4,
    "beqz": 4, "bnez": 4, "blez": 4, "bgez": 4, "bltz": 4, "bgtz": 4,
    "bgt": 4, "ble": 4, "bgtu": 4, "bleu": 4,
    "j": 4, "jr": 4, "ret": 4, "call": 4, "tail": 4, "li": 8, "la": 8,
}  # fmt: skip
DIRECTIVES = {".text", ".data", ".word", ".half", ".byte", ".ascii", ".asciz", ".string",
              ".space", ".zero", ".align", ".globl", ".global", ".equ", ".set", ".section"}

_LABEL = re.compile(r"^\s*([A-Za-z_.$][\w.$]*)\s*:")
_MEMORY = re.compile(r"^(.*)\(\s*([A-Za-z0-9]+)\s*\)$")


@dataclass
class Statement:
    lineno: int
    text: str
    labels: list[str]
    mnemonic: str | None
    operands: list[str]
    section: str = ".text"
    address: int = 0
    size: int = 0
    code: bytes = b""
    reserve: bool = False  # .space / .align: memory without object code
    symbols_added: list[str] = field(default_factory=list)


def _split_operands(text: str) -> list[str]:
    parts, current, quote, depth = [], [], None, 0
    for ch in text:
        if quote:
            current.append(ch)
            if ch == quote and (len(current) < 2 or current[-2] != "\\"):
                quote = None
        elif ch in "\"'":
            quote = ch
            current.append(ch)
        elif ch == "(":
            depth += 1
            current.append(ch)
        elif ch == ")":
            depth -= 1
            current.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(current).strip())
            current = []
        else:
            current.append(ch)
    if "".join(current).strip():
        parts.append("".join(current).strip())
    return parts


def _strip_comment(line: str) -> str:
    quote = None
    for i, ch in enumerate(line):
        if quote:
            if ch == quote and line[i - 1] != "\\":
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch in "#;":
            return line[:i]
    return line


def _unescape(body: str) -> bytes:
    return body.encode("latin-1").decode("unicode_escape").encode("latin-1")


def parse(source: str) -> list[Statement]:
    statements = []
    for lineno, raw in enumerate(source.splitlines(), start=1):
        text = _strip_comment(raw)
        labels = []
        while match := _LABEL.match(text):
            labels.append(match.group(1))
            text = text[match.end():]
        text = text.strip()
        if not text and not labels:
            continue
        parts = text.split(None, 1)
        mnemonic = parts[0] if parts else ""
        rest = parts[1] if len(parts) > 1 else ""
        statements.append(
            Statement(lineno, raw, labels, mnemonic.lower() or None, _split_operands(rest))
        )
    return statements


class Assembler:
    def __init__(self):
        self.errors: list[AssemblyError] = []
        self.symbols: dict[str, int] = {}
        self.constants: set[str] = set()

    # --- Values ---

    def value(self, text: str, st: Statement, allow_undefined: bool = False) -> int:
        """A number, character, symbol, ``%hi(x)`` / ``%lo(x)`` or a sum of these."""
        text = text.strip()
        low = text.lower()
        for fn, pick in (("%hi(", 0), ("%lo(", 1)):
            if low.startswith(fn) and text.endswith(")"):
                return enc.hi_lo(self.value(text[4:-1], st, allow_undefined) & 0xFFFFFFFF)[pick]
        if len(text) >= 3 and text[0] == "'" and text[-1] == "'":
            data = _unescape(text[1:-1])
            if len(data) != 1:
                raise AssemblyError(st.lineno, f"Invalid character constant {text}")
            return data[0]
        total, sign, pos = 0, 1, 0
        tokens = re.findall(r"[+-]|[^+\-\s]+", text)
        if not tokens:
            raise AssemblyError(st.lineno, "Missing operand")
        expect_term = True
        for token in tokens:
            if token in "+-" and expect_term:
                sign = -sign if token == "-" else sign
                continue
            if token in "+-":
                sign, expect_term = (1 if token == "+" else -1), True
                continue
            total += sign * self._term(token, st, allow_undefined)
            sign, expect_term = 1, False
            pos += 1
        if expect_term:
            raise AssemblyError(st.lineno, f"Incomplete expression: {text}")
        return total

    def _term(self, token: str, st: Statement, allow_undefined: bool) -> int:
        try:
            return int(token, 0)
        except ValueError:
            pass
        if token in self.symbols:
            return self.symbols[token]
        if allow_undefined:
            return 0
        raise AssemblyError(st.lineno, f"Undefined symbol: {token}")

    def reg(self, text: str, st: Statement) -> int:
        number = register_number(text)
        if number is None:
            raise AssemblyError(st.lineno, f"Not a register: {text}")
        return number

    def memory_operand(self, text: str, st: Statement) -> tuple[int, int]:
        """``imm(reg)`` or ``(reg)`` -> (imm, reg)."""
        match = _MEMORY.match(text.strip())
        if not match:
            raise AssemblyError(st.lineno, f"Expected offset(register), not {text}")
        offset = match.group(1).strip()
        return (self.value(offset, st) if offset else 0), self.reg(match.group(2), st)

    # --- Pass 1 ---

    def pass_one(self, statements: list[Statement]) -> None:
        location = {".text": TEXT_BASE, ".data": DATA_BASE}
        section = ".text"
        for st in statements:
            m = st.mnemonic
            if m in (".text", ".data"):
                section = m
            elif m == ".section" and st.operands:
                section = ".data" if "data" in st.operands[0] else ".text"
            st.section = section
            st.address = location[section]
            for label in st.labels:
                if label in self.symbols:
                    self.errors.append(AssemblyError(st.lineno, f"Duplicate symbol found: {label}"))
                else:
                    self.symbols[label] = st.address
                    st.symbols_added.append(label)
            try:
                st.size = self._size(st)
            except AssemblyError as e:
                self.errors.append(e)
                continue
            location[section] += st.size
            if section == ".text" and location[".text"] > DATA_BASE:
                message = "Code does not fit below the data section"
                self.errors.append(AssemblyError(st.lineno, message))
                location[".text"] = TEXT_BASE  # avoid repeating the error

    def _size(self, st: Statement) -> int:
        m, ops = st.mnemonic, st.operands
        if m is None:
            return 0
        if m in (".equ", ".set"):
            if len(ops) != 2:
                raise AssemblyError(st.lineno, f"{m} needs a name and a value")
            self.symbols[ops[0]] = self.value(ops[1], st)
            self.constants.add(ops[0])
            return 0
        if m == ".word":
            return 4 * len(ops)
        if m == ".half":
            return 2 * len(ops)
        if m == ".byte":
            return len(ops)
        if m in (".ascii", ".asciz", ".string"):
            total = 0
            for op in ops:
                if len(op) < 2 or op[0] != '"' or op[-1] != '"':
                    raise AssemblyError(st.lineno, f"{m} needs a quoted string, not {op}")
                total += len(_unescape(op[1:-1])) + (m != ".ascii")
            return total
        if m in (".space", ".zero"):
            st.reserve = True
            return self.value(ops[0], st) if ops else 0
        if m == ".align":
            st.reserve = True
            boundary = 1 << (self.value(ops[0], st) if ops else 2)
            return -st.address % boundary
        if m in DIRECTIVES:
            return 0
        if m in BY_MNEMONIC:
            return 4
        if m == "li":
            if len(ops) == 2:
                try:
                    v = self.value(ops[1], st)
                    return 4 if -2048 <= v <= 2047 else 8
                except AssemblyError:
                    return 8
            return 8
        if m in PSEUDO:
            return PSEUDO[m]
        if m.startswith("."):
            raise AssemblyError(st.lineno, f"Unknown directive: {m}")
        raise AssemblyError(st.lineno, f"Unknown instruction: {m}")

    # --- Pass 2 ---

    def pass_two(self, st: Statement) -> bytes:
        m, ops = st.mnemonic, st.operands
        if m is None or st.reserve or m in DIRECTIVES and m not in (
            ".word", ".half", ".byte", ".ascii", ".asciz", ".string"
        ):
            return b""
        if m in (".word", ".half", ".byte"):
            width = {".word": 4, ".half": 2, ".byte": 1}[m]
            out = bytearray()
            for op in ops:
                v = self.value(op, st)
                if not -(1 << (8 * width - 1)) <= v < (1 << 8 * width):
                    raise AssemblyError(st.lineno, f"{op} does not fit in {width} byte(s)")
                out += (v & ((1 << 8 * width) - 1)).to_bytes(width, "little")
            return bytes(out)
        if m in (".ascii", ".asciz", ".string"):
            out = bytearray()
            for op in ops:
                out += _unescape(op[1:-1]) + (b"" if m == ".ascii" else b"\0")
            return bytes(out)
        words = self.instructions(st)
        return b"".join(w.to_bytes(4, "little") for w in words)

    def instructions(self, st: Statement) -> list[int]:
        m, ops = st.mnemonic, st.operands
        r, v = (lambda t: self.reg(t, st)), (lambda t: self.value(t, st))

        def need(n: int) -> None:
            if len(ops) != n:
                raise AssemblyError(st.lineno, f"{m} takes {n} operand(s), got {len(ops)}")

        def target(text: str, at: int = 0) -> int:
            return v(text) - (st.address + at)

        if m in PSEUDO:
            return self._pseudo(st, m, ops, r, v, need, target)
        spec = BY_MNEMONIC[m]
        fmt = spec.fmt
        if m in ("ecall", "ebreak"):
            return [0x00000073 if m == "ecall" else 0x00100073]
        if m == "fence":
            return [0x0FF0000F]
        if fmt == "R":
            need(3)
            return [self.r(spec, r(ops[0]), r(ops[1]), r(ops[2]), st)]
        if fmt == "U":
            need(2)
            imm = v(ops[1])
            if not -(1 << 19) <= imm < (1 << 20):
                raise AssemblyError(st.lineno, f"{m} immediate {imm} does not fit in 20 bits")
            return [enc.encode_u(spec.opcode, r(ops[0]), imm)]
        if fmt == "J":  # jal rd, label | jal label
            if len(ops) == 1:
                return [self.j(r("ra"), target(ops[0]), st)]
            need(2)
            return [self.j(r(ops[0]), target(ops[1]), st)]
        if fmt == "B":
            need(3)
            return [self.b(spec, r(ops[0]), r(ops[1]), target(ops[2]), st)]
        if fmt == "S":
            need(2)
            imm, base = self.memory_operand(ops[1], st)
            return [enc.encode_s(spec.opcode, spec.funct3, base, r(ops[0]), self.imm12(imm, st))]
        # I format
        if m == "jalr":
            if len(ops) == 1:
                return [self.i(spec, r("ra"), r(ops[0]), 0, st)]  # jalr rs = jalr ra, 0(rs)
            if len(ops) == 2:
                imm, base = self.memory_operand(ops[1], st)
                return [self.i(spec, r(ops[0]), base, imm, st)]
            need(3)
            return [self.i(spec, r(ops[0]), r(ops[1]), v(ops[2]), st)]
        if spec.op_class.value == "load":
            need(2)
            if not _MEMORY.match(ops[1].strip()):
                raise AssemblyError(
                    st.lineno, f"{m} needs offset(register); load an address with la first"
                )
            imm, base = self.memory_operand(ops[1], st)
            return [self.i(spec, r(ops[0]), base, imm, st)]
        need(3)
        imm = v(ops[2])
        if m in ("slli", "srli", "srai"):
            if not 0 <= imm <= 31:
                raise AssemblyError(st.lineno, f"Shift amount {imm} must be 0-31")
            return [enc.encode_r(spec.opcode, r(ops[0]), spec.funct3, r(ops[1]), imm, spec.funct7)]
        return [self.i(spec, r(ops[0]), r(ops[1]), imm, st)]

    def _pseudo(self, st, m, ops, r, v, need, target) -> list[int]:
        I = BY_MNEMONIC  # noqa: N806, E741
        if m == "nop":
            return [self.i(I["addi"], 0, 0, 0, st)]
        if m == "li":
            need(2)
            value = v(ops[1])
            if not -(1 << 31) <= value < (1 << 32):
                raise AssemblyError(st.lineno, f"{value} does not fit in 32 bits")
            rd = r(ops[0])
            if st.size == 4:
                return [self.i(I["addi"], rd, 0, value, st)]
            hi, lo = enc.hi_lo(value & 0xFFFFFFFF)
            return [enc.encode_u(0x37, rd, hi), self.i(I["addi"], rd, rd, lo, st)]
        if m == "la":
            need(2)
            rd = r(ops[0])
            hi, lo = enc.hi_lo((v(ops[1]) - st.address) & 0xFFFFFFFF)
            return [enc.encode_u(0x17, rd, hi), self.i(I["addi"], rd, rd, lo, st)]
        if m in ("mv", "not", "neg", "seqz", "snez", "sltz", "sgtz"):
            need(2)
            rd, rs = r(ops[0]), r(ops[1])
            return [{
                "mv": lambda: self.i(I["addi"], rd, rs, 0, st),
                "not": lambda: self.i(I["xori"], rd, rs, -1, st),
                "neg": lambda: self.r(I["sub"], rd, 0, rs, st),
                "seqz": lambda: self.i(I["sltiu"], rd, rs, 1, st),
                "snez": lambda: self.r(I["sltu"], rd, 0, rs, st),
                "sltz": lambda: self.r(I["slt"], rd, rs, 0, st),
                "sgtz": lambda: self.r(I["slt"], rd, 0, rs, st),
            }[m]()]
        if m in ("beqz", "bnez", "blez", "bgez", "bltz", "bgtz"):
            need(2)
            rs, off = r(ops[0]), target(ops[1])
            name, a, b = {"beqz": ("beq", rs, 0), "bnez": ("bne", rs, 0), "blez": ("bge", 0, rs),
                          "bgez": ("bge", rs, 0), "bltz": ("blt", rs, 0), "bgtz": ("blt", 0, rs)}[m]
            return [self.b(I[name], a, b, off, st)]
        if m in ("bgt", "ble", "bgtu", "bleu"):
            need(3)
            name = {"bgt": "blt", "ble": "bge", "bgtu": "bltu", "bleu": "bgeu"}[m]
            return [self.b(I[name], r(ops[1]), r(ops[0]), target(ops[2]), st)]
        if m in ("j", "tail"):
            need(1)
            return [self.j(0, target(ops[0]), st)]
        if m == "call":
            need(1)
            return [self.j(1, target(ops[0]), st)]
        if m == "jr":
            need(1)
            return [self.i(I["jalr"], 0, r(ops[0]), 0, st)]
        if m == "ret":
            return [self.i(I["jalr"], 0, 1, 0, st)]
        raise AssemblyError(st.lineno, f"Unknown instruction: {m}")

    # --- Encoders with range checks ---

    def imm12(self, imm: int, st: Statement) -> int:
        if not -2048 <= imm <= 2047:
            raise AssemblyError(st.lineno, f"Immediate {imm} does not fit in 12 bits (-2048..2047)")
        return imm

    def r(self, spec, rd, rs1, rs2, st) -> int:
        return enc.encode_r(spec.opcode, rd, spec.funct3, rs1, rs2, spec.funct7)

    def i(self, spec, rd, rs1, imm, st) -> int:
        return enc.encode_i(spec.opcode, rd, spec.funct3, rs1, self.imm12(imm, st))

    def b(self, spec, rs1, rs2, offset, st) -> int:
        if offset % 2 or not -4096 <= offset <= 4094:
            raise AssemblyError(st.lineno, f"Branch target out of range ({offset} bytes)")
        return enc.encode_b(spec.opcode, spec.funct3, rs1, rs2, offset)

    def j(self, rd, offset, st) -> int:
        if offset % 2 or not -(1 << 20) <= offset < (1 << 20):
            raise AssemblyError(st.lineno, f"Jump target out of range ({offset} bytes)")
        return enc.encode_j(0x6F, rd, offset)


def _listing_code(st: Statement) -> str:
    """Instructions as 32-bit words (as the spec writes them); data as bytes in memory order."""
    if st.mnemonic and not st.mnemonic.startswith(".") and len(st.code) % 4 == 0:
        words = [int.from_bytes(st.code[i:i + 4], "little") for i in range(0, len(st.code), 4)]
        return " ".join(f"{w:08X}" for w in words)
    return st.code.hex().upper()


def assemble(source: str) -> AssemblyResult:
    asm = Assembler()
    statements = parse(source)
    asm.pass_one(statements)
    writer = TextRecordWriter()
    steps: list[PassTwoStep] = []
    listing: list[ListingLine] = []
    end = TEXT_BASE
    for st in statements:
        step = PassTwoStep(st.lineno, "")
        steps.append(step)
        if not any(e.line == st.lineno for e in asm.errors):
            try:
                st.code = asm.pass_two(st)
            except AssemblyError as e:
                asm.errors.append(e)
                step.error = e.message
        if st.code:
            step.code = st.code.hex().upper()
            step.pieces = writer.add_unit(st.address, st.code)
        elif st.reserve or st.mnemonic in (".text", ".data", ".section"):
            writer.flush()
            step.flush = True
        if st.size:
            end = max(end, st.address + st.size)
        listing.append(ListingLine(
            lineno=st.lineno, address=st.address,
            label=st.labels[0] if st.labels else None,
            mnemonic=st.mnemonic, operand=", ".join(st.operands) or None,
            object_code=_listing_code(st), source=st.text,
            symbol_added=bool(st.symbols_added), size=st.size,
        ))
    writer.flush()
    entry = asm.symbols.get("main", asm.symbols.get("_start", TEXT_BASE))
    if "main" in asm.constants or "_start" in asm.constants:
        entry = TEXT_BASE
    asm.errors.sort(key=lambda e: e.line)
    header = f"H{'RV32I':<6}{TEXT_BASE:06X}{end - TEXT_BASE:06X}"
    program = "\n".join([header, *writer.records, f"E{entry:06X}"])
    return AssemblyResult(
        object_code="" if asm.errors else program,
        listing=listing,
        symbols={k: v for k, v in asm.symbols.items()},
        errors=asm.errors,
        program_name="RV32I",
        start=TEXT_BASE,
        length=end - TEXT_BASE,
        entry=entry,
        relocatable=False,
        pass_two=steps,
    )
