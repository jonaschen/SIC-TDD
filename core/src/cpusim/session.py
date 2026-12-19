"""
Session: the single entry point for UIs, lessons and tests.

It wires an ISA, a microarchitecture, the machine state and the trace
together, and offers run control (step, run, breakpoints, undo) plus
JSON-friendly views of the state. The web front end talks only to this class.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .common.trace import Trace
from .isa import get_isa
from .microarch import get_microarch


@dataclass(slots=True)
class RunResult:
    reason: str  # "halted" | "breakpoint" | "max_steps"
    steps: int


class Session:
    def __init__(self, isa: str = "sic", microarch: str = "functional", **microarch_options: Any):
        self.isa_id = isa
        self.microarch_id = microarch
        self.microarch_options = microarch_options
        self.breakpoints: set[int] = set()
        self._build()

    def _build(self) -> None:
        self.isa = get_isa(self.isa_id)
        self.state = self.isa.create_state()
        self.trace = Trace()
        self.state.attach_trace(self.trace)
        self.microarch = get_microarch(self.microarch_id)(
            self.isa, self.state, self.trace, **self.microarch_options
        )

    # --- Convenient access to the machine state ---

    @property
    def registers(self):
        return self.state.registers

    @property
    def memory(self):
        return self.state.memory

    @property
    def devices(self):
        return self.state.devices

    # Kept for code written against the old SICMachine API.
    device_manager = devices

    @property
    def halted(self) -> bool:
        return self.microarch.halted

    # --- Lifecycle ---

    def reset(self) -> None:
        """Back to power-on state: clears memory, registers, devices and history."""
        self._build()

    def load_program(self, words: list[int], start_address: int) -> None:
        """Write machine words consecutively from ``start_address`` (does not change the PC)."""
        address = start_address
        for word in words:
            self.memory.write_word(address, word)
            address += self.memory.word_size

    def load_object_code(self, object_code: str, load_address: int | None = None):
        """
        Load H/T/M/E object code (relocated to ``load_address`` if given); sets
        the PC from the E record. Returns the loader's step-by-step ``LoadResult``.
        """
        return self.isa.loader(self.state).load(object_code, load_address)

    def assemble(self, source: str, load: bool = True):
        """
        Assemble ``source`` for this session's ISA. If it assembles without
        errors and ``load`` is true, the machine is reset and the program loaded.
        """
        result = self.isa.assemble(source)
        if result.ok and load:
            self.reset()
            self.load_object_code(result.object_code)
        return result

    # --- Run control ---

    def step(self, n: int = 1) -> int:
        """Execute up to ``n`` instructions; stops early if the program halts."""
        executed = 0
        for _ in range(n):
            self.microarch.step_instruction()
            executed += 1
            if self.microarch.halted:
                break
        return executed

    def run(self, max_steps: int = 100_000, fast: bool = False) -> RunResult:
        """
        Run until the program halts, the PC reaches a breakpoint (checked
        before each instruction except the first) or ``max_steps`` instructions.

        ``fast=True`` skips event recording (several times faster) and clears
        the undo history, since the skipped steps cannot be reversed.
        """
        if fast and getattr(self.microarch, "needs_events", False):
            # A cache needs the memory events: record them, then drop the undo history.
            try:
                return self.run(max_steps)
            finally:
                self.trace.clear()
                self.microarch.forget_undo()
        if fast:
            self.state.attach_trace(None)
            try:
                reason, steps = self.microarch.run_untraced(max_steps, self.breakpoints)
            finally:
                self.state.attach_trace(self.trace)
                self.trace.clear()
            return RunResult(reason, steps)
        for steps in range(max_steps):
            if steps and self.state.pc in self.breakpoints:
                return RunResult("breakpoint", steps)
            self.microarch.step_instruction()
            if self.microarch.halted:
                return RunResult("halted", steps + 1)
        return RunResult("max_steps", max_steps)

    def undo(self, n: int = 1) -> int:
        """Reverse the last ``n`` steps; returns how many were undone."""
        return self.microarch.undo(n)

    @property
    def can_undo(self) -> bool:
        return self.trace.depth > 0

    # --- Views for UIs ---

    def snapshot(self) -> dict[str, Any]:
        """JSON-friendly summary of the state (memory is fetched separately)."""
        return {
            "isa": self.isa_id,
            "microarch": self.microarch_id,
            "pc": self.state.pc,
            "registers": self.registers.snapshot(),
            "halted": self.halted,
            "can_undo": self.can_undo,
            "stats": self.microarch.stats(),
        }

    def read_memory(self, address: int, length: int) -> bytes:
        return self.memory.peek(address, length)

    def drain_events(self) -> list[dict[str, Any]]:
        return [event.to_dict() for event in self.trace.drain()]

    def describe(self) -> dict[str, Any]:
        return {"isa": self.isa.describe(), "microarch": self.microarch.describe()}
