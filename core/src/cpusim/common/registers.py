"""
A generic, observable register file.

An ISA declares its registers once as ``RegisterSpec`` entries; this module
turns each into a property that truncates to the register's width and reports
writes to the attached trace.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar

from .bits import mask
from .events import RegWrite

if TYPE_CHECKING:
    from .trace import Trace


@dataclass(frozen=True, slots=True)
class RegisterSpec:
    name: str
    width: int
    description: str = ""


def _make_property(index: int, name: str, width: int) -> property:
    reg_mask = mask(width)

    def getter(self: RegisterFile) -> int:
        return self._values[index]

    def setter(self: RegisterFile, value: int) -> None:
        value &= reg_mask
        trace = self._trace
        if trace is not None and trace.active:
            old = self._values[index]
            if old != value:
                trace.record(RegWrite(name, old, value))
        self._values[index] = value

    return property(getter, setter, doc=f"{name} ({width}-bit register)")


class RegisterFile:
    """
    Base class. Subclasses set ``SPECS`` and must declare ``__slots__ = ()`` so
    that assigning an unknown register raises ``AttributeError``.
    """

    SPECS: ClassVar[tuple[RegisterSpec, ...]] = ()
    __slots__ = ("_values", "_trace")

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        cls._index = {spec.name: i for i, spec in enumerate(cls.SPECS)}
        for i, spec in enumerate(cls.SPECS):
            setattr(cls, spec.name, _make_property(i, spec.name, spec.width))

    def __init__(self):
        self._values = [0] * len(self.SPECS)
        self._trace: Trace | None = None

    def attach_trace(self, trace: Trace | None) -> None:
        self._trace = trace

    # --- Generic access (for UIs and ISA-independent code) ---

    @classmethod
    def names(cls) -> list[str]:
        return [spec.name for spec in cls.SPECS]

    def read(self, name: str) -> int:
        try:
            return self._values[self._index[name]]
        except KeyError:
            raise AttributeError(f"{type(self).__name__} has no register {name!r}") from None

    def write(self, name: str, value: int) -> None:
        setattr(self, self._check(name), value)

    def restore(self, name: str, value: int) -> None:
        """Set a register without reporting an event (used by undo)."""
        self._values[self._index[self._check(name)]] = value

    def snapshot(self) -> dict[str, int]:
        return {spec.name: self._values[i] for i, spec in enumerate(self.SPECS)}

    def _check(self, name: str) -> str:
        if name not in self._index:
            raise AttributeError(f"{type(self).__name__} has no register {name!r}")
        return name
