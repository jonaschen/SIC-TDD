"""
The microarchitecture plug-in interface.

A microarchitecture decides *when* things happen (cycles, stages, stalls). It
drives an ISA, which decides *what* happens. Every model must leave the
architectural state exactly as the functional model would; only timing and
the events it emits differ.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from ..common.trace import Trace
from ..isa.base import ISA, DecodedInst, MachineState, Trap


@dataclass(slots=True)
class StepResult:
    inst: DecodedInst | None
    trap: Trap | None
    halted: bool


class Microarch(ABC):
    id: str
    name: str

    def __init__(self, isa: ISA, state: MachineState, trace: Trace, **options: Any):
        if options:
            raise TypeError(f"{type(self).__name__} has no options {sorted(options)}")
        self.isa = isa
        self.state = state
        self.trace = trace
        self.cycles = 0
        self.retired = 0
        self.halted = False

    @abstractmethod
    def step_instruction(self) -> StepResult:
        """Advance until the next instruction retires."""

    def run_untraced(self, max_steps: int, breakpoints: set[int]) -> tuple[str, int]:
        """
        Run without recording events (no undo). Stops like ``Session.run``.
        Models may override this with a faster loop; the default just steps.
        Returns ``(reason, steps)``.
        """
        for steps in range(max_steps):
            if steps and self.state.pc in breakpoints:
                return "breakpoint", steps
            self.step_instruction()
            if self.halted:
                return "halted", steps + 1
        return "max_steps", max_steps

    def tick(self) -> StepResult:
        """Advance one clock cycle. Models with one cycle per instruction just step."""
        return self.step_instruction()

    def undo(self, n: int = 1) -> int:
        """Revert the last ``n`` steps; returns how many were reverted."""
        records = self.trace.undo(self.state, n)
        for record in records:
            self.cycles -= record.meta.get("cycles", 0)
            self.retired -= record.meta.get("retired", 0)
        if records:
            self.halted = False
        return len(records)

    def reset_counters(self) -> None:
        self.cycles = 0
        self.retired = 0
        self.halted = False

    def stats(self) -> dict[str, Any]:
        cpi = self.cycles / self.retired if self.retired else None
        return {"cycles": self.cycles, "retired": self.retired, "cpi": cpi}

    def describe(self) -> dict[str, Any]:
        return {"id": self.id, "name": self.name, "stages": []}
