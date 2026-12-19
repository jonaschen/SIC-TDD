"""
The functional model: one instruction per cycle, no pipeline.

It is the reference that every other microarchitecture is compared against.
"""

from __future__ import annotations

from ..common.events import Retire, TrapTaken
from ..isa.base import DecodedInst, Trap
from .base import Microarch, StepResult


class FunctionalModel(Microarch):
    id = "functional"
    name = "Functional (single-cycle)"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._text_cache: dict[tuple[int, int, int], str] = {}

    def _text(self, inst: DecodedInst) -> str:
        key = (inst.pc, inst.raw, inst.length)
        text = self._text_cache.get(key)
        if text is None:
            text = self._text_cache[key] = self.isa.disassemble(inst)
        return text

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
            record.meta["cycles"] = 1
            record.meta["retired"] = 1
        finally:
            trace.commit()

        self.cycles += 1
        self.retired += 1
        self.halted = trap is None and inst is not None and isa.is_halt(state, inst, pc)
        return StepResult(inst, trap, self.halted)
