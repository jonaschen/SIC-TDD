"""
SIC instruction semantics: what each instruction does to the machine state.

Each handler takes the machine state and the decoded instruction. Timing is
not modelled here; see ``cpusim.microarch``.
"""

from __future__ import annotations

from collections.abc import Callable

from ...common.bits import to_signed
from ..base import DecodedInst, IllegalInstruction, MachineState, Trap
from .registers import Registers

# Interrupt codes stored in the saved SW
PRIVILEGED_INSTRUCTION = 1
MEMORY_PROTECTION = 2
ARITHMETIC = 4  # e.g. division by zero

# User-mode programs may not touch addresses below this boundary.
PROTECTED_LIMIT = 0x1000


class ProtectionError(Trap):
    """A memory protection or privileged instruction violation."""

    def __init__(self, interrupt_code: int, reason: str = ""):
        super().__init__(interrupt_code, reason)
        self.interrupt_code = interrupt_code


def check_memory_protection(regs: Registers, address: int) -> None:
    if regs.mode == Registers.USER and address < PROTECTED_LIMIT:
        raise ProtectionError(MEMORY_PROTECTION, f"user-mode access to {address:04X}")


# --- Addressing ---
#
# Decoded fields: ``address`` and ``x`` always; SIC/XE adds ``mode`` (n i bits:
# 3 simple, 1 immediate, 2 indirect), ``base`` (0 direct, 1 PC-relative,
# 2 base-relative) and ``mask`` (address width). Plain SIC has none of them,
# which means simple, direct addressing.

SIMPLE, IMMEDIATE, INDIRECT = 3, 1, 2
DIRECT, PC_RELATIVE, BASE_RELATIVE = 0, 1, 2


def target_address(st: MachineState, inst: DecodedInst) -> int:
    """TA: the address field plus PC or B (relative modes) plus X (indexed)."""
    fields = inst.fields
    address = fields["address"]
    base = fields.get("base", DIRECT)
    if base == PC_RELATIVE:
        address += st.registers.PC  # already past the instruction while it executes
    elif base == BASE_RELATIVE:
        address += st.registers.B
    if fields["x"]:
        address += st.registers.X
    mask = fields.get("mask")
    return address & mask if mask else address


def effective_address(st: MachineState, inst: DecodedInst) -> int:
    """
    Address of the operand in memory: TA, or the word stored at TA for
    indirect addressing. Checks memory protection.
    """
    address = target_address(st, inst)
    if inst.fields.get("mode", SIMPLE) == INDIRECT:
        address = st.memory.read_word(address) & inst.fields.get("mask", 0xFFFFFF)
    check_memory_protection(st.registers, address)
    return address


def store_address(st: MachineState, inst: DecodedInst) -> int:
    if inst.fields.get("mode", SIMPLE) == IMMEDIATE:
        raise IllegalInstruction(f"{inst.mnemonic} cannot use an immediate operand")
    return effective_address(st, inst)


def _operand(st: MachineState, inst: DecodedInst) -> int:
    """The operand word; with immediate addressing the operand is TA itself."""
    if inst.fields.get("mode", SIMPLE) == IMMEDIATE:
        return target_address(st, inst)
    return st.memory.read_word(effective_address(st, inst))


def _operand_byte(st: MachineState, inst: DecodedInst) -> int:
    if inst.fields.get("mode", SIMPLE) == IMMEDIATE:
        return target_address(st, inst) & 0xFF
    return st.memory.read_byte(effective_address(st, inst))


# The condition code is kept in the low 6 bits of SW as the ASCII code of
# '<', '=' or '>' (0x3C-0x3E); bit 6 is the mode bit and must be preserved.
CC_MASK = 0x3F


def set_cc(regs: Registers, cc: str) -> None:
    regs.SW = (regs.SW & ~CC_MASK) | (ord(cc) & CC_MASK)


def get_cc(regs: Registers) -> str:
    """The current condition code as '<', '=' or '>' (empty if none is set)."""
    return chr(regs.SW & CC_MASK) if regs.SW & CC_MASK else ""


def _set_cc(regs: Registers, left: int, right: int) -> None:
    """Set the condition code from a signed (24-bit two's complement) comparison."""
    left, right = to_signed(left, 24), to_signed(right, 24)
    set_cc(regs, "<" if left < right else "=" if left == right else ">")


# --- Handlers ---


def lda(st: MachineState, inst: DecodedInst) -> None:
    st.registers.A = _operand(st, inst)


def sta(st: MachineState, inst: DecodedInst) -> None:
    st.memory.write_word(store_address(st, inst), st.registers.A)


def add(st: MachineState, inst: DecodedInst) -> None:
    st.registers.A += _operand(st, inst)


def sub(st: MachineState, inst: DecodedInst) -> None:
    st.registers.A -= _operand(st, inst)


def comp(st: MachineState, inst: DecodedInst) -> None:
    """Compare A with a memory word and set the condition code in SW."""
    _set_cc(st.registers, st.registers.A, _operand(st, inst))


def ldx(st: MachineState, inst: DecodedInst) -> None:
    st.registers.X = _operand(st, inst)


def ldl(st: MachineState, inst: DecodedInst) -> None:
    st.registers.L = _operand(st, inst)


def ldch(st: MachineState, inst: DecodedInst) -> None:
    """Load a byte into the rightmost 8 bits of A."""
    st.registers.A = (st.registers.A & 0xFFFF00) | _operand_byte(st, inst)


def stx(st: MachineState, inst: DecodedInst) -> None:
    st.memory.write_word(store_address(st, inst), st.registers.X)


def stl(st: MachineState, inst: DecodedInst) -> None:
    st.memory.write_word(store_address(st, inst), st.registers.L)


def stsw(st: MachineState, inst: DecodedInst) -> None:
    st.memory.write_word(store_address(st, inst), st.registers.SW)


def stch(st: MachineState, inst: DecodedInst) -> None:
    """Store the rightmost 8 bits of A."""
    st.memory.write_byte(store_address(st, inst), st.registers.A & 0xFF)


def mul(st: MachineState, inst: DecodedInst) -> None:
    st.registers.A = to_signed(st.registers.A, 24) * to_signed(_operand(st, inst), 24)


def div(st: MachineState, inst: DecodedInst) -> None:
    """Signed division, truncating toward zero."""
    divisor = to_signed(_operand(st, inst), 24)
    if divisor == 0:
        raise Trap(ARITHMETIC, "division by zero")
    dividend = to_signed(st.registers.A, 24)
    quotient = abs(dividend) // abs(divisor)
    st.registers.A = quotient if (dividend < 0) == (divisor < 0) else -quotient


def and_(st: MachineState, inst: DecodedInst) -> None:
    st.registers.A &= _operand(st, inst)


def or_(st: MachineState, inst: DecodedInst) -> None:
    st.registers.A |= _operand(st, inst)


def tix(st: MachineState, inst: DecodedInst) -> None:
    """Increment X, then compare it with a memory word."""
    st.registers.X += 1
    _set_cc(st.registers, st.registers.X, _operand(st, inst))


def j(st: MachineState, inst: DecodedInst) -> None:
    st.registers.PC = effective_address(st, inst)


def _jump_if(cc: str) -> Callable[[MachineState, DecodedInst], None]:
    code = ord(cc) & CC_MASK

    def handler(st: MachineState, inst: DecodedInst) -> None:
        if st.registers.SW & CC_MASK == code:
            st.registers.PC = effective_address(st, inst)

    return handler


jeq, jgt, jlt = _jump_if("="), _jump_if(">"), _jump_if("<")


def jsub(st: MachineState, inst: DecodedInst) -> None:
    """Jump to subroutine: L <- return address."""
    target = effective_address(st, inst)
    st.registers.L = st.registers.PC
    st.registers.PC = target


def rsub(st: MachineState, inst: DecodedInst) -> None:
    st.registers.PC = st.registers.L


def _device_id(st: MachineState, inst: DecodedInst) -> int:
    """The device number is the byte stored at the target address (e.g. INPUT BYTE X'F1')."""
    return _operand_byte(st, inst)


def td(st: MachineState, inst: DecodedInst) -> None:
    """Test device: CC '<' if ready, '=' if busy."""
    set_cc(st.registers, "<" if st.devices.test(_device_id(st, inst)) else "=")


def rd(st: MachineState, inst: DecodedInst) -> None:
    """Read a byte from the device into the rightmost 8 bits of A."""
    byte = st.devices.read(_device_id(st, inst))
    st.registers.A = (st.registers.A & 0xFFFF00) | byte


def wd(st: MachineState, inst: DecodedInst) -> None:
    """Write the rightmost 8 bits of A to the device."""
    st.devices.write(_device_id(st, inst), st.registers.A & 0xFF)


def svc(st: MachineState, inst: DecodedInst) -> None:
    """Supervisor call: raise an interrupt whose code is r1."""
    raise Trap(inst.fields["r1"], "SVC")


def lps(st: MachineState, inst: DecodedInst) -> None:
    """Load program status: SW and PC from two consecutive words."""
    address = effective_address(st, inst)
    st.registers.SW = st.memory.read_word(address)
    st.registers.PC = st.memory.read_word(address + 3)


def explain(st: MachineState, inst: DecodedInst, text: str) -> dict:
    """
    Describe, without side effects, how ``inst`` finds its operand with the
    current register values: the address field, what is added to it (PC, B,
    X), the target address and, unless immediate, the operand found there.
    Used by the effective-address panel.
    """
    fields = inst.fields
    info: dict = {
        "pc": inst.pc, "length": inst.length, "raw": f"{inst.raw:0{inst.length * 2}X}",
        "mnemonic": inst.mnemonic, "text": text, "fields": dict(fields),
    }
    if inst.mnemonic is None or "address" not in fields:
        return info
    regs, memory = st.registers, st.memory
    mode = fields.get("mode", SIMPLE)
    base = fields.get("base", DIRECT)
    mask = fields.get("mask") or 0xFFFFFF
    terms = [{"name": "disp" if base else "address", "value": fields["address"]}]
    if base == PC_RELATIVE:
        terms.append({"name": "PC", "value": inst.pc + inst.length})
    elif base == BASE_RELATIVE:
        terms.append({"name": "B", "value": regs.B})
    if fields["x"]:
        terms.append({"name": "X", "value": regs.X})
    ta = sum(t["value"] for t in terms) & mask
    info.update(mode={SIMPLE: "simple", IMMEDIATE: "immediate", INDIRECT: "indirect"}[mode],
                base={DIRECT: "direct", PC_RELATIVE: "pc", BASE_RELATIVE: "base"}[base],
                sic="mode" not in fields or fields.get("sic", 0) == 1,
                terms=terms, ta=ta)
    try:
        if mode == IMMEDIATE:
            info["value"] = ta
        else:
            address = ta
            if mode == INDIRECT:
                address = int.from_bytes(memory.peek(ta, 3), "big") & mask
                info["indirect_address"] = address
            info["operand_address"] = address
            info["value"] = int.from_bytes(memory.peek(address, 3), "big")
    except IndexError:
        info["out_of_range"] = True
    return info


HANDLERS: dict[str, Callable[[MachineState, DecodedInst], None]] = {
    "LDA": lda, "LDX": ldx, "LDL": ldl, "LDCH": ldch,
    "STA": sta, "STX": stx, "STL": stl, "STCH": stch, "STSW": stsw,
    "ADD": add, "SUB": sub, "MUL": mul, "DIV": div, "AND": and_, "OR": or_,
    "COMP": comp, "TIX": tix,
    "J": j, "JEQ": jeq, "JGT": jgt, "JLT": jlt, "JSUB": jsub, "RSUB": rsub,
    "TD": td, "RD": rd, "WD": wd,
    "SVC": svc, "LPS": lps,
}
