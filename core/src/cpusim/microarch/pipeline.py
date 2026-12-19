"""
A classic 5-stage in-order pipeline (IF ID EX MEM WB), as in Patterson &
Hennessy, as a *timing* model on top of the functional model.

Instructions still execute one at a time through the ISA, so the
architectural state is exactly the functional model's. For every retired
instruction the model works out the cycle it occupies each stage from the
ISA-independent metadata in ``DecodedInst`` (registers read and written,
memory reads, control transfers):

* data hazards: a value is ready for a consumer's EX one cycle after the
  producer's EX (forwarding from EX/MEM), or after its MEM for loads (and SIC
  instructions that read memory): the load-use stall. Without forwarding the
  consumer reads the register file in ID no earlier than the producer's WB.
* control hazards: branches and jumps resolve in EX; when the predicted next
  PC was wrong, the two instructions fetched behind it are flushed.
* branch prediction: not taken, taken (with a BTB), 1-bit or 2-bit counters.
* with a data cache, a miss keeps the instruction in MEM for the miss penalty
  and the whole pipeline behind it waits.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..isa.base import OpClass
from .functional import FunctionalModel

STAGES = ("IF", "ID", "EX", "MEM", "WB")
PREDICTORS = ("not_taken", "taken", "1bit", "2bit")


@dataclass
class Predictor:
    """Per-branch tables (no aliasing, so students can read them): direction state and BTB."""

    kind: str = "not_taken"
    state: dict[int, int] = field(default_factory=dict)  # pc -> bit (1-bit) or counter 0..3
    btb: dict[int, int] = field(default_factory=dict)  # pc -> last taken target

    def predict(self, pc: int) -> tuple[bool, int | None]:
        target = self.btb.get(pc)
        if self.kind == "not_taken" or target is None:
            return False, None
        if self.kind == "taken":
            return True, target
        if self.kind == "1bit":
            return self.state.get(pc, 0) == 1, target
        return self.state.get(pc, 1) >= 2, target

    def update(self, pc: int, taken: bool, target: int | None) -> None:
        if taken and target is not None:
            self.btb[pc] = target
        if self.kind == "1bit":
            self.state[pc] = int(taken)
        elif self.kind == "2bit":
            counter = self.state.get(pc, 1)
            self.state[pc] = min(3, counter + 1) if taken else max(0, counter - 1)

    def snapshot(self) -> tuple[dict[int, int], dict[int, int]]:
        return dict(self.state), dict(self.btb)

    def restore(self, snapshot: tuple[dict[int, int], dict[int, int]]) -> None:
        self.state, self.btb = dict(snapshot[0]), dict(snapshot[1])

    def table(self) -> list[dict[str, Any]]:
        pcs = sorted(set(self.state) | set(self.btb))
        return [{"pc": pc, "state": self.state.get(pc), "target": self.btb.get(pc)} for pc in pcs]


class PipelineModel(FunctionalModel):
    id = "pipe5"
    name = "5-stage pipeline"
    MAX_RECORDS = 4000  # kept for the timing diagram

    def __init__(self, *args, forwarding: bool = True, predictor: str = "not_taken", **kwargs):
        super().__init__(*args, **kwargs)
        if predictor not in PREDICTORS:
            raise ValueError(f"Unknown predictor {predictor!r}; choose from {PREDICTORS}")
        self.forwarding = forwarding
        self.predictor = Predictor(predictor)
        self.records: list[dict[str, Any]] = []
        self._reset_timing()

    def _reset_timing(self) -> None:
        self.next_if = 1
        self.prev = dict.fromkeys(STAGES, 0)
        self.producers: dict[str, dict[str, Any]] = {}
        self.seq = 0
        self.counters = {"stall_cycles": 0, "data_hazards": 0, "forwards": 0, "branches": 0,
                         "mispredicts": 0, "flushed": 0, "mem_stall_cycles": 0}

    def reset_counters(self) -> None:
        super().reset_counters()
        self.records.clear()
        self.predictor = Predictor(self.predictor.kind)
        self._reset_timing()

    # --- Stepping ---

    def run_untraced(self, max_steps, breakpoints):
        # The timing model needs every instruction, so use the generic stepping loop.
        return super(FunctionalModel, self).run_untraced(max_steps, breakpoints)

    def step_instruction(self):
        snapshot = self._snapshot()
        pc = self.state.pc
        cycles_before = self.cycles
        result = super().step_instruction()
        added = self._schedule(result.inst, pc, result.trap is not None)
        self.cycles = self.prev["WB"]
        record = self.trace.last()
        if record is not None:
            record.meta["cycles"] = self.cycles - cycles_before
            record.meta["pipe"] = snapshot
            record.meta["pipe_added"] = added
        return result

    def _undo_extra(self, record) -> None:
        added = min(record.meta.get("pipe_added", 0), len(self.records))
        del self.records[len(self.records) - added :]
        if "pipe" in record.meta:
            self._restore(record.meta["pipe"])

    def _snapshot(self) -> dict[str, Any]:
        return {
            "next_if": self.next_if, "prev": dict(self.prev), "seq": self.seq,
            "producers": {r: dict(p) for r, p in self.producers.items()},
            "counters": dict(self.counters), "predictor": self.predictor.snapshot(),
        }

    def _restore(self, s: dict[str, Any]) -> None:
        self.next_if, self.prev, self.seq = s["next_if"], dict(s["prev"]), s["seq"]
        self.producers = {r: dict(p) for r, p in s["producers"].items()}
        self.counters = dict(s["counters"])
        self.predictor.restore(s["predictor"])

    # --- Timing ---

    def _schedule(self, inst, pc: int, trapped: bool) -> int:
        prev, counters = self.prev, self.counters
        IF = max(self.next_if, prev["ID"])  # noqa: N806 - stage names
        ID = max(IF + 1, prev["EX"])  # noqa: N806
        EX = max(ID + 1, prev["MEM"])  # noqa: N806
        hazard, waits = None, []
        sources = inst.src_regs if inst is not None and not trapped else ()
        for reg in sources:
            p = self.producers.get(reg)
            if p is None:
                continue
            if self.forwarding:
                ready = p["mem"] + 1 if p["load"] else p["ex"] + 1
            else:
                ready = p["wb"] + 1
            if ready > EX:
                EX = ready  # noqa: N806
                hazard = "load-use" if self.forwarding and p["load"] else "raw"
            waits.append((reg, p))
        forwards = []
        for reg, p in waits:
            if ID < p["wb"] and self.forwarding:  # the register file was read too early
                path = "EX/MEM" if EX == p["ex"] + 1 else "MEM/WB"
                forwards.append({"reg": reg, "from": p["seq"], "path": path})
        if hazard:
            counters["data_hazards"] += 1
        counters["stall_cycles"] += EX - ID - 1
        counters["forwards"] += len(forwards)
        MEM = EX + 1  # noqa: N806
        misses = sum(1 for a in self.last_accesses if not a.hit and a.way is not None)
        mem_stall = misses * self.cache.config.miss_penalty if self.cache is not None else 0
        MEM_END = MEM + mem_stall  # noqa: N806 - the last cycle in MEM
        WB = MEM_END + 1  # noqa: N806
        counters["mem_stall_cycles"] += mem_stall

        self.seq += 1
        text = self._text(inst) if inst is not None and inst.mnemonic else "?"
        rec: dict[str, Any] = {
            "seq": self.seq, "pc": pc, "text": text,
            "cycles": {"IF": IF, "ID": ID, "EX": EX, "MEM": MEM, "WB": WB},
            "stall_if": ID - IF - 1, "stall_id": EX - ID - 1, "hazard": hazard,
            "forwards": forwards, "control": None, "flushed": False, "mem_stall": mem_stall,
            "cache": [{"address": a.address, "write": a.write, "hit": a.hit, "miss": a.miss}
                      for a in self.last_accesses],
        }
        added = [rec]
        self.next_if = IF + 1

        if inst is not None and not trapped and inst.op_class in (OpClass.BRANCH, OpClass.JUMP):
            counters["branches"] += 1
            sequential = (pc + inst.length) & 0xFFFFFFFF
            actual = self.state.pc
            taken = actual != sequential
            predicted_taken, target = self.predictor.predict(pc)
            predicted = target if predicted_taken and target is not None else sequential
            mispredict = predicted != actual
            rec["control"] = {"taken": taken, "predicted_taken": predicted_taken,
                              "mispredict": mispredict, "target": actual if taken else None}
            self.predictor.update(pc, taken, actual if taken else None)
            if mispredict:
                counters["mispredicts"] += 1
                added += self._flush(rec, predicted)
                self.next_if = EX + 1

        for reg in (inst.dst_regs if inst is not None and not trapped else ()):
            self.producers[reg] = {"seq": self.seq, "ex": EX, "mem": MEM_END, "wb": WB,
                                   "load": bool(inst.mem_read)}
        # The next instruction may enter EX (and later MEM) once this one leaves MEM.
        self.prev = {"IF": IF, "ID": ID, "EX": EX, "MEM": MEM_END, "WB": WB}
        self.records.extend(added)
        if len(self.records) > self.MAX_RECORDS:
            del self.records[: len(self.records) - self.MAX_RECORDS]
        return len(added)

    def _flush(self, branch: dict[str, Any], wrong_pc: int) -> list[dict[str, Any]]:
        """The two wrong-path instructions fetched behind a mispredicted branch."""
        c = branch["cycles"]
        rows = []
        address = wrong_pc
        for k, (fetch, decode) in enumerate(((c["IF"] + 1, c["EX"]), (c["EX"], None))):
            info = None
            try:
                info = self.isa.explain(self.state, address)
            except Exception:  # noqa: BLE001 - wrong-path bytes may be anything
                info = None
            text = (info or {}).get("text") or "?"
            cycles = {"IF": fetch} | ({"ID": decode} if decode else {})
            rows.append({"seq": None, "pc": address, "text": text, "cycles": cycles,
                         "stall_if": max(0, (decode or fetch + 1) - fetch - 1), "stall_id": 0,
                         "hazard": None, "forwards": [], "control": None, "flushed": True,
                         "flushed_at": c["EX"], "after": branch["seq"], "slot": k})
            address += (info or {}).get("length") or 4
        self.counters["flushed"] += len(rows)
        return rows

    # --- Views ---

    def stats(self) -> dict[str, Any]:
        return {**super().stats(), **self.counters}

    def view(self, last: int = 14) -> dict[str, Any]:
        return {
            "stages": list(STAGES),
            "cycle": self.cycles,
            "forwarding": self.forwarding,
            "predictor": self.predictor.kind,
            "records": self.records[-last:],
            "table": self.predictor.table(),
            "counters": dict(self.counters),
        }

    def describe(self) -> dict[str, Any]:
        return {"id": self.id, "name": self.name, "stages": list(STAGES),
                "cache": self.cache is not None,
                "options": {"forwarding": [True, False], "predictor": list(PREDICTORS)}}
