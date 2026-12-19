"""
Trace events.

Every observable change of machine state is described by an event. The same
event stream drives UI animation, reverse execution (each event that changes
state knows how to revert itself) and lesson checks.

Events are plain dataclasses; ``to_dict()`` gives the JSON-friendly form that
is sent to the UI.
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from typing import TYPE_CHECKING, Any, ClassVar

if TYPE_CHECKING:
    from ..isa.base import MachineState


@dataclass(slots=True)
class Event:
    kind: ClassVar[str] = "event"

    def revert(self, state: MachineState) -> None:
        """Undo this event's effect on ``state``. Events that change nothing do nothing."""

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {"kind": self.kind}
        for f in fields(self):
            if not f.metadata.get("internal"):
                value = getattr(self, f.name)
                data[f.name] = value.hex() if isinstance(value, bytes | bytearray) else value
        return data


@dataclass(slots=True)
class RegWrite(Event):
    kind: ClassVar[str] = "reg_write"
    reg: str
    old: int
    new: int

    def revert(self, state: MachineState) -> None:
        state.registers.restore(self.reg, self.old)


@dataclass(slots=True)
class MemRead(Event):
    kind: ClassVar[str] = "mem_read"
    addr: int
    data: bytes


@dataclass(slots=True)
class MemWrite(Event):
    kind: ClassVar[str] = "mem_write"
    addr: int
    old: bytes
    new: bytes

    def revert(self, state: MachineState) -> None:
        state.memory.restore(self.addr, self.old)


@dataclass(slots=True)
class DeviceIO(Event):
    kind: ClassVar[str] = "device_io"
    device: int
    op: str  # "test" | "read" | "write"
    value: int
    # Opaque device snapshot taken before the operation (None if unsupported).
    before: Any = field(default=None, metadata={"internal": True})

    def revert(self, state: MachineState) -> None:
        if self.before is not None:
            state.devices.restore(self.device, self.before)


@dataclass(slots=True)
class TrapTaken(Event):
    kind: ClassVar[str] = "trap"
    code: int
    reason: str


@dataclass(slots=True)
class Retire(Event):
    """An instruction finished executing (or was interrupted by a trap)."""

    kind: ClassVar[str] = "retire"
    pc: int
    length: int
    mnemonic: str | None
    text: str
