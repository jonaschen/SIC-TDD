"""
SIC instruction semantics: what each instruction does to the machine state.

Each handler takes the machine state and the decoded instruction. Timing is
not modelled here; see ``cpusim.microarch``.
"""

from __future__ import annotations

from collections.abc import Callable

from ..base import DecodedInst, MachineState, Trap
from .registers import Registers

# Interrupt codes stored in the saved SW
PRIVILEGED_INSTRUCTION = 1
MEMORY_PROTECTION = 2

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


def effective_address(st: MachineState, inst: DecodedInst) -> int:
    """Target address, adding X for indexed addressing; checks memory protection."""
    address = inst.fields["address"]
    if inst.fields["x"]:
        address += st.registers.X
    check_memory_protection(st.registers, address)
    return address


def _operand(st: MachineState, inst: DecodedInst) -> int:
    return st.memory.read_word(effective_address(st, inst))


def _set_cc(regs: Registers, left: int, right: int) -> None:
    if left < right:
        regs.SW = ord("<")
    elif left == right:
        regs.SW = ord("=")
    else:
        regs.SW = ord(">")


# --- Handlers ---


def lda(st: MachineState, inst: DecodedInst) -> None:
    st.registers.A = _operand(st, inst)


def sta(st: MachineState, inst: DecodedInst) -> None:
    st.memory.write_word(effective_address(st, inst), st.registers.A)


def add(st: MachineState, inst: DecodedInst) -> None:
    st.registers.A += _operand(st, inst)


def sub(st: MachineState, inst: DecodedInst) -> None:
    st.registers.A -= _operand(st, inst)


def comp(st: MachineState, inst: DecodedInst) -> None:
    """Compare A with a memory word and set the condition code in SW."""
    _set_cc(st.registers, st.registers.A, _operand(st, inst))


def j(st: MachineState, inst: DecodedInst) -> None:
    st.registers.PC = effective_address(st, inst)


def jeq(st: MachineState, inst: DecodedInst) -> None:
    if st.registers.SW == ord("="):
        st.registers.PC = effective_address(st, inst)


def _device_id(st: MachineState, inst: DecodedInst) -> int:
    # TODO(P1): Beck's SIC takes the device number from the byte *at* the
    # target address (e.g. ``TD INPUT`` with ``INPUT BYTE X'F1'``), not from
    # the address itself.
    return effective_address(st, inst) & 0xFF


def td(st: MachineState, inst: DecodedInst) -> None:
    """Test device: CC '<' if ready, '=' if busy."""
    st.registers.SW = ord("<") if st.devices.test(_device_id(st, inst)) else ord("=")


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


HANDLERS: dict[str, Callable[[MachineState, DecodedInst], None]] = {
    "LDA": lda,
    "STA": sta,
    "ADD": add,
    "SUB": sub,
    "COMP": comp,
    "J": j,
    "JEQ": jeq,
    "TD": td,
    "RD": rd,
    "WD": wd,
    "SVC": svc,
    "LPS": lps,
}
