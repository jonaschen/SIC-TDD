"""RV32I register file: x0-x31 under their ABI names, plus the PC."""

from ...common.registers import RegisterFile, RegisterSpec

ABI_NAMES = (
    "zero", "ra", "sp", "gp", "tp", "t0", "t1", "t2",
    "s0", "s1", "a0", "a1", "a2", "a3", "a4", "a5",
    "a6", "a7", "s2", "s3", "s4", "s5", "s6", "s7",
    "s8", "s9", "s10", "s11", "t3", "t4", "t5", "t6",
)  # fmt: skip

_ROLES = {
    "zero": "always 0",
    "ra": "return address",
    "sp": "stack pointer",
    "gp": "global pointer",
    "tp": "thread pointer",
    "s0": "saved / frame pointer",
}


def _role(name: str) -> str:
    if name in _ROLES:
        return _ROLES[name]
    return {"t": "temporary", "s": "saved", "a": "argument / return value"}[name[0]]


def register_number(text: str) -> int | None:
    """``a0`` / ``x10`` / ``fp`` -> 10; None if ``text`` is not a register."""
    name = text.strip().lower()
    if name == "fp":
        return 8
    if name in ABI_NAMES:
        return ABI_NAMES.index(name)
    if name.startswith("x") and name[1:].isdigit() and int(name[1:]) < 32:
        return int(name[1:])
    return None


class Registers(RegisterFile):
    SPECS = tuple(
        RegisterSpec(name, 32, f"x{i}: {_role(name)}") for i, name in enumerate(ABI_NAMES)
    ) + (RegisterSpec("PC", 32, "Program counter"),)
    __slots__ = ()
