"""
Absolute and relocating loader for SIC / SIC/XE object programs.

Object programs use Beck's column format::

    H NAME   START  LENGTH
    T START  LEN    CODE...           (LEN bytes, at most 30)
    M ADDR   HALF   [+|-SYMBOL]       (modify HALF half-bytes at ADDR)
    E ENTRY

Loading at an address other than the one in the H record relocates the
program: every address is shifted, and each M record adds the shift to its
field. A field of ``n`` half-bytes occupies ``ceil(n / 2)`` bytes starting at
ADDR, and only its low ``4 * n`` bits change (so ``05`` changes the 20-bit
address of a format 4 instruction, and ``04`` the address field of SIC).

``load`` returns one :class:`LoadStep` per record, which the UI replays.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from ..base import MachineState


class ObjectProgramError(ValueError):
    pass


@dataclass
class LoadStep:
    record: int  # index of the record in the object program
    text: str  # the record itself
    kind: str  # "H" | "T" | "M" | "E"
    address: int | None = None  # where the record had its effect (after relocation)
    length: int = 0  # bytes written / changed
    before: str = ""  # hex, for M records
    after: str = ""  # hex, bytes written (T) or the changed field (M)
    name: str = ""  # H: program name
    pc: int | None = None  # E: entry point

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LoadResult:
    name: str
    start: int  # address in the H record
    load_address: int  # where the program was actually loaded
    length: int
    entry: int | None
    steps: list[LoadStep]

    @property
    def offset(self) -> int:
        return self.load_address - self.start

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "start": self.start,
            "load_address": self.load_address,
            "offset": self.offset,
            "length": self.length,
            "entry": self.entry,
            "steps": [step.to_dict() for step in self.steps],
        }


def _hex(text: str, what: str, index: int) -> int:
    try:
        return int(text, 16)
    except ValueError:
        raise ObjectProgramError(f"Record {index + 1}: invalid {what} {text!r}") from None


class Loader:
    """Loads H / T / M / E records into a machine's memory and sets the PC."""

    def __init__(self, state: MachineState):
        self.state = state

    def load(self, object_code: str, load_address: int | None = None) -> LoadResult:
        """
        Load ``object_code``. With ``load_address`` the program is relocated
        there; otherwise it is loaded at the address in its H record.
        """
        memory, steps = self.state.memory, []
        name, start, length, entry = "", 0, 0, None
        offset = 0
        records = [r.strip() for r in object_code.strip().splitlines() if r.strip()]

        for index, record in enumerate(records):
            kind = record[0].upper()
            if kind == "H":
                name = record[1:7].strip()
                start = _hex(record[7:13], "start address", index)
                length = _hex(record[13:19], "length", index) if len(record) >= 19 else 0
                if load_address is not None:
                    offset = load_address - start
                steps.append(LoadStep(index, record, "H", start + offset, length, name=name))

            elif kind == "T":
                address = _hex(record[1:7], "address", index) + offset
                size = _hex(record[7:9], "length", index)
                data = bytes.fromhex(record[9 : 9 + 2 * size])
                if len(data) != size:
                    raise ObjectProgramError(f"Record {index + 1}: expected {size} bytes")
                memory.write_bytes(address, data)
                steps.append(LoadStep(index, record, "T", address, size, after=data.hex().upper()))

            elif kind == "M":
                address = _hex(record[1:7], "address", index) + offset
                half_bytes = _hex(record[7:9], "length", index)
                sign = record[9:10] or "+"
                nbytes = (half_bytes + 1) // 2
                before = memory.peek(address, nbytes)
                value = int.from_bytes(before, "big")
                field_mask = (1 << (4 * half_bytes)) - 1
                delta = offset if sign == "+" else -offset
                field = ((value & field_mask) + delta) & field_mask
                after = ((value & ~field_mask) | field).to_bytes(nbytes, "big")
                memory.write_bytes(address, after)
                steps.append(
                    LoadStep(
                        index, record, "M", address, nbytes,
                        before=before.hex().upper(), after=after.hex().upper(),
                    )
                )

            elif kind == "E":
                if len(record) >= 7 and record[1:7].strip():
                    entry = _hex(record[1:7], "entry address", index) + offset
                else:
                    entry = start + offset
                self.state.registers.PC = entry
                steps.append(LoadStep(index, record, "E", entry, pc=entry))

            else:
                raise ObjectProgramError(f"Record {index + 1}: unknown record type {kind!r}")

        return LoadResult(name, start, start + offset, length, entry, steps)
