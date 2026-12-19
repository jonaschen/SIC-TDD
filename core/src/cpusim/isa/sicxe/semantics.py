"""
SIC/XE instruction semantics. The SIC handlers already understand the XE
addressing modes (see ``cpusim.isa.sic.semantics``); this module adds the
XE registers, register-to-register instructions and floating point.
"""

from __future__ import annotations

from collections.abc import Callable

from ...common.bits import to_signed
from ..base import DecodedInst, MachineState, Trap
from ..sic import semantics as sic
from ..sic.semantics import (
    ARITHMETIC,
    IMMEDIATE,
    SIMPLE,
    _operand,
    _set_cc,
    effective_address,
    set_cc,
    store_address,
    target_address,
)
from . import floats
from .opcodes import REGISTER_NAMES

Handler = Callable[[MachineState, DecodedInst], None]


def _load(register: str) -> Handler:
    def handler(st: MachineState, inst: DecodedInst) -> None:
        st.registers.write(register, _operand(st, inst))

    return handler


def _store(register: str) -> Handler:
    def handler(st: MachineState, inst: DecodedInst) -> None:
        st.memory.write_word(store_address(st, inst), st.registers.read(register))

    return handler


# --- Floating point (F is 48 bits; memory operands are 6 bytes) ---


def _float_operand(st: MachineState, inst: DecodedInst) -> float:
    if inst.fields.get("mode", SIMPLE) == IMMEDIATE:
        return float(target_address(st, inst))
    data = st.memory.read_bytes(effective_address(st, inst), 6)
    return floats.decode(int.from_bytes(data, "big"))


def _f(st: MachineState) -> float:
    return floats.decode(st.registers.F)


def _set_f(st: MachineState, value: float) -> None:
    st.registers.F = floats.encode(value)


def ldf(st: MachineState, inst: DecodedInst) -> None:
    data = st.memory.read_bytes(effective_address(st, inst), 6)
    st.registers.F = int.from_bytes(data, "big")


def stf(st: MachineState, inst: DecodedInst) -> None:
    st.memory.write_bytes(store_address(st, inst), st.registers.F.to_bytes(6, "big"))


def addf(st: MachineState, inst: DecodedInst) -> None:
    _set_f(st, _f(st) + _float_operand(st, inst))


def subf(st: MachineState, inst: DecodedInst) -> None:
    _set_f(st, _f(st) - _float_operand(st, inst))


def mulf(st: MachineState, inst: DecodedInst) -> None:
    _set_f(st, _f(st) * _float_operand(st, inst))


def divf(st: MachineState, inst: DecodedInst) -> None:
    divisor = _float_operand(st, inst)
    if divisor == 0:
        raise Trap(ARITHMETIC, "floating-point division by zero")
    _set_f(st, _f(st) / divisor)


def compf(st: MachineState, inst: DecodedInst) -> None:
    left, right = _f(st), _float_operand(st, inst)
    set_cc(st.registers, "<" if left < right else "=" if left == right else ">")


def fix(st: MachineState, inst: DecodedInst) -> None:
    """A <- F converted to an integer (truncated toward zero)."""
    st.registers.A = int(_f(st))


def float_(st: MachineState, inst: DecodedInst) -> None:
    """F <- A converted to floating point."""
    _set_f(st, float(to_signed(st.registers.A, 24)))


def norm(st: MachineState, inst: DecodedInst) -> None:
    """F is always kept normalized here, so NORM re-encodes it."""
    _set_f(st, _f(st))


# --- Register-to-register (format 2): r1, r2 are register numbers ---


def _reg(inst: DecodedInst, which: str) -> str:
    number = inst.fields[which]
    if number not in REGISTER_NAMES:
        raise Trap(ARITHMETIC, f"no register number {number}")
    return REGISTER_NAMES[number]


def _rr(op: Callable[[int, int], int]) -> Handler:
    """r2 <- op(r2, r1), on signed 24-bit values."""

    def handler(st: MachineState, inst: DecodedInst) -> None:
        r1, r2 = _reg(inst, "r1"), _reg(inst, "r2")
        regs = st.registers
        regs.write(r2, op(to_signed(regs.read(r2), 24), to_signed(regs.read(r1), 24)))

    return handler


def _divide(dividend: int, divisor: int) -> int:
    if divisor == 0:
        raise Trap(ARITHMETIC, "division by zero")
    quotient = abs(dividend) // abs(divisor)
    return quotient if (dividend < 0) == (divisor < 0) else -quotient


def compr(st: MachineState, inst: DecodedInst) -> None:
    regs = st.registers
    _set_cc(regs, regs.read(_reg(inst, "r1")), regs.read(_reg(inst, "r2")))


def rmo(st: MachineState, inst: DecodedInst) -> None:
    st.registers.write(_reg(inst, "r2"), st.registers.read(_reg(inst, "r1")))


def clear(st: MachineState, inst: DecodedInst) -> None:
    st.registers.write(_reg(inst, "r1"), 0)


def tixr(st: MachineState, inst: DecodedInst) -> None:
    regs = st.registers
    regs.X += 1
    _set_cc(regs, regs.X, regs.read(_reg(inst, "r1")))


def shiftl(st: MachineState, inst: DecodedInst) -> None:
    """Circular left shift of r1 by n bits (n is stored as n - 1 in r2)."""
    name, n = _reg(inst, "r1"), inst.fields["r2"] + 1
    value = st.registers.read(name)
    st.registers.write(name, ((value << n) | (value >> (24 - n))) & 0xFFFFFF)


def shiftr(st: MachineState, inst: DecodedInst) -> None:
    """Arithmetic right shift of r1 by n bits: vacated bits copy the sign bit."""
    name, n = _reg(inst, "r1"), inst.fields["r2"] + 1
    st.registers.write(name, to_signed(st.registers.read(name), 24) >> n)


HANDLERS: dict[str, Handler] = {
    **sic.HANDLERS,
    "LDB": _load("B"), "LDS": _load("S"), "LDT": _load("T"),
    "STB": _store("B"), "STS": _store("S"), "STT": _store("T"),
    "LDF": ldf, "STF": stf, "ADDF": addf, "SUBF": subf, "MULF": mulf, "DIVF": divf,
    "COMPF": compf, "FIX": fix, "FLOAT": float_, "NORM": norm,
    "ADDR": _rr(lambda a, b: a + b), "SUBR": _rr(lambda a, b: a - b),
    "MULR": _rr(lambda a, b: a * b), "DIVR": _rr(_divide),
    "COMPR": compr, "RMO": rmo, "CLEAR": clear, "TIXR": tixr,
    "SHIFTL": shiftl, "SHIFTR": shiftr,
}
