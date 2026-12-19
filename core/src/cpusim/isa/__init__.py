"""ISA registry: look ISAs up by id so sessions and UIs can switch between them."""

from collections.abc import Callable

from .base import ISA, DecodedInst, IllegalInstruction, MachineState, OpClass, Trap

_REGISTRY: dict[str, Callable[[], ISA]] = {}


def register_isa(isa_id: str, factory: Callable[[], ISA]) -> None:
    _REGISTRY[isa_id] = factory


def get_isa(isa_id: str) -> ISA:
    _load_builtins()
    try:
        return _REGISTRY[isa_id]()
    except KeyError:
        raise KeyError(f"Unknown ISA {isa_id!r}; available: {sorted(_REGISTRY)}") from None


def available_isas() -> list[str]:
    _load_builtins()
    return sorted(_REGISTRY)


def _load_builtins() -> None:
    if "sic" not in _REGISTRY:
        from .rv32i import RV32I
        from .sic import SIC
        from .sicxe import SICXE

        register_isa("sic", SIC)
        register_isa("sicxe", SICXE)
        register_isa("rv32i", RV32I)


__all__ = [
    "ISA",
    "DecodedInst",
    "IllegalInstruction",
    "MachineState",
    "OpClass",
    "Trap",
    "available_isas",
    "get_isa",
    "register_isa",
]
