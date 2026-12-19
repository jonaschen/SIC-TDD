"""
Execution trace: groups events into steps and supports reverse execution.

State components (memory, register file, devices) report events to the trace
they are attached to. Events are only recorded while a step is open, so
loading a program or a UI edit does not end up in the undo history.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from .events import Event

if TYPE_CHECKING:
    from ..isa.base import MachineState


@dataclass(slots=True)
class StepRecord:
    """All events of one step, plus counters the microarchitecture wants restored on undo."""

    events: list[Event] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)


class Trace:
    def __init__(self, max_history: int = 100_000, max_pending: int = 10_000):
        self._history: deque[StepRecord] = deque(maxlen=max_history)
        self._pending: deque[Event] = deque(maxlen=max_pending)
        self._current: StepRecord | None = None
        # True if events were dropped from the pending queue since the last drain.
        self.overflowed = False

    @property
    def active(self) -> bool:
        """True while a step is open; state components only report events then."""
        return self._current is not None

    def record(self, event: Event) -> None:
        if self._current is not None:
            self._current.events.append(event)

    def begin(self, **meta: Any) -> StepRecord:
        """Open a step; pair with ``commit()`` in a ``finally`` block (hot-path ``step``)."""
        if self._current is not None:
            raise RuntimeError("Steps cannot be nested.")
        record = StepRecord(meta=meta)
        self._current = record
        return record

    def commit(self) -> None:
        record = self._current
        if record is None:
            raise RuntimeError("No step is open.")
        self._current = None
        self._history.append(record)
        if len(self._pending) + len(record.events) > (self._pending.maxlen or 0):
            self.overflowed = True
        self._pending.extend(record.events)

    @contextmanager
    def step(self, **meta: Any) -> Iterator[StepRecord]:
        """
        Open a step. The step is committed even if the body raises, so that the
        partial effects of a faulting instruction can still be undone.
        """
        record = self.begin(**meta)
        try:
            yield record
        finally:
            self.commit()

    @property
    def depth(self) -> int:
        """Number of steps that can be undone."""
        return len(self._history)

    def undo(self, state: MachineState, n: int = 1) -> list[StepRecord]:
        """Revert the last ``n`` steps (fewer if history is shorter); returns them newest first."""
        if self._current is not None:
            raise RuntimeError("Cannot undo while a step is open.")
        reverted = []
        for _ in range(min(n, len(self._history))):
            record = self._history.pop()
            for event in reversed(record.events):
                event.revert(state)
            reverted.append(record)
        return reverted

    def last(self) -> StepRecord | None:
        """The most recently committed step (microarchitectures add timing data to it)."""
        return self._history[-1] if self._history else None

    def clear(self) -> None:
        self._history.clear()
        self._pending.clear()
        self.overflowed = False

    def drain(self) -> list[Event]:
        """Return and forget the events recorded since the last drain (for the UI)."""
        events = list(self._pending)
        self._pending.clear()
        self.overflowed = False
        return events
