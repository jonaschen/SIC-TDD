"""
The functional model: one instruction per cycle, no pipeline.

It is the reference that every other microarchitecture is compared against.
"""

from __future__ import annotations

from typing import Any

from ..cache import Cache, CacheConfig
from ..common.events import MemRead, MemWrite, Retire, TrapTaken
from ..isa.base import DecodedInst, Trap
from .base import Microarch, StepResult


def data_accesses(record) -> list[tuple[int, int, bool]]:
    """(address, length, write) of a step's data accesses: its events minus the fetch at the PC."""
    pc = record.meta.get("pc")
    out, fetching = [], True
    for event in record.events:
        if isinstance(event, MemRead):
            if fetching and event.addr == pc:
                continue  # the instruction fetch (SIC may read the PC twice)
            out.append((event.addr, len(event.data), False))
        elif isinstance(event, MemWrite):
            out.append((event.addr, len(event.new), True))
        else:
            continue
        fetching = False
    return out


class FunctionalModel(Microarch):
    id = "functional"
    name = "Functional (single-cycle)"

    def __init__(self, *args, cache: dict[str, Any] | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self._text_cache: dict[tuple[int, int, int], str] = {}
        # An optional data cache: misses cost ``miss_penalty`` extra cycles.
        self.cache = Cache(CacheConfig(**cache)) if cache else None
        self.last_accesses: list = []  # the cache accesses of the last step

    @property
    def needs_events(self) -> bool:
        """The cache sees data addresses through the memory events."""
        return self.cache is not None

    def _cache_step(self, record) -> int:
        """Run the step's data accesses through the cache; returns the stall cycles."""
        self.last_accesses = []
        if self.cache is None or record is None:
            return 0
        record.meta["cache_mark"] = self.cache.mark()
        for address, length, write in data_accesses(record):
            self.last_accesses += self.cache.access_range(address, length, write)
        misses = sum(1 for a in self.last_accesses if not a.hit and a.way is not None)
        return misses * self.cache.config.miss_penalty

    def undo(self, n: int = 1) -> int:
        records = self.trace.undo(self.state, n)
        for record in records:  # newest first
            self.cycles -= record.meta.get("cycles", 0)
            self.retired -= record.meta.get("retired", 0)
            if self.cache is not None and "cache_mark" in record.meta:
                self.cache.rollback(record.meta["cache_mark"])
            self._undo_extra(record)
        if records:
            self.halted = False
            self.last_accesses = []
        return len(records)

    def _undo_extra(self, record) -> None:
        """Hook for models with more state to restore."""

    def forget_undo(self) -> None:
        if self.cache is not None:
            self.cache.forget_journal()

    def reset_counters(self) -> None:
        super().reset_counters()
        if self.cache is not None:
            self.cache = Cache(self.cache.config)
        self.last_accesses = []

    def stats(self) -> dict[str, Any]:
        stats = super().stats()
        if self.cache is not None:
            stats |= self.cache.stats()
        return stats

    def cache_view(self) -> dict[str, Any] | None:
        if self.cache is None:
            return None
        return self.cache.view() | {"last": [a.to_dict() for a in self.last_accesses]}

    def describe(self) -> dict[str, Any]:
        return super().describe() | {"cache": self.cache is not None}

    def _text(self, inst: DecodedInst) -> str:
        key = (inst.pc, inst.raw, inst.length)
        text = self._text_cache.get(key)
        if text is None:
            text = self._text_cache[key] = self.isa.disassemble(inst)
        return text

    def run_untraced(self, max_steps: int, breakpoints: set[int]) -> tuple[str, int]:
        if self.cache is not None:
            return super().run_untraced(max_steps, breakpoints)
        isa, state = self.isa, self.state
        regs, pc_name = state.registers, state.pc_register
        decode, execute = isa.decode, isa.execute
        reason, steps = "max_steps", max_steps
        for i in range(max_steps):
            pc = regs.read(pc_name)
            if i and pc in breakpoints:
                reason, steps = "breakpoint", i
                break
            try:
                inst = decode(state, pc)
                execute(state, inst)
            except Trap as t:
                isa.take_trap(state, t)
                self.cycles += 1
                self.retired += 1
                continue
            self.cycles += 1
            self.retired += 1
            if isa.is_halt(state, inst, pc):
                self.halted = True
                reason, steps = "halted", i + 1
                break
        return reason, steps

    def step_instruction(self) -> StepResult:
        isa, state, trace = self.isa, self.state, self.trace
        pc = state.pc
        inst: DecodedInst | None = None
        trap: Trap | None = None

        # An IllegalInstruction propagates out; the step is still committed so
        # its partial effects (e.g. the PC update) can be undone.
        record = trace.begin(pc=pc)
        try:
            try:
                inst = isa.decode(state, pc)
                isa.execute(state, inst)
            except Trap as t:
                trap = t
                trace.record(TrapTaken(t.code, t.reason))
                isa.take_trap(state, t)
            if inst is None:
                trace.record(Retire(pc, 0, None, ""))
            else:
                trace.record(Retire(pc, inst.length, inst.mnemonic, self._text(inst)))
            stall = self._cache_step(record)
            record.meta["cycles"] = 1 + stall
            record.meta["retired"] = 1
        finally:
            trace.commit()

        self.cycles += 1 + stall
        self.retired += 1
        self.halted = trap is None and inst is not None and isa.is_halt(state, inst, pc)
        return StepResult(inst, trap, self.halted)
