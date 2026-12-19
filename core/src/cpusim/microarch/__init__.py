"""Microarchitecture registry."""

from collections.abc import Callable

from ..common.trace import Trace
from ..isa.base import ISA, MachineState
from .base import Microarch, StepResult
from .functional import FunctionalModel
from .pipeline import PipelineModel

MicroarchFactory = Callable[[ISA, MachineState, Trace], Microarch]

_REGISTRY: dict[str, MicroarchFactory] = {"functional": FunctionalModel, "pipe5": PipelineModel}


def register_microarch(microarch_id: str, factory: MicroarchFactory) -> None:
    _REGISTRY[microarch_id] = factory


def get_microarch(microarch_id: str) -> MicroarchFactory:
    try:
        return _REGISTRY[microarch_id]
    except KeyError:
        raise KeyError(
            f"Unknown microarchitecture {microarch_id!r}; available: {sorted(_REGISTRY)}"
        ) from None


def available_microarchs() -> list[str]:
    return sorted(_REGISTRY)


__all__ = [
    "FunctionalModel",
    "Microarch",
    "PipelineModel",
    "StepResult",
    "available_microarchs",
    "get_microarch",
    "register_microarch",
]
