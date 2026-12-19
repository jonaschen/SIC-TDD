"""
A data cache model for teaching: sets x ways of lines with valid / dirty bits
and tags, LRU or FIFO replacement, write-back with write-allocate or
write-through without write-allocate.

Every miss is classified with the "3 C" model (Hill):

* compulsory: the block was never in the cache before;
* capacity: a fully associative LRU cache of the same size would miss too;
* conflict: everything else, the price of limited associativity.

The cache only keeps metadata; data stays in memory, so it never changes
what a program computes. All changes go through a journal so that a step can
be undone exactly (``mark`` / ``rollback``).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

POLICIES = ("lru", "fifo")
WRITE_POLICIES = ("write-back", "write-through")


def _power_of_two(value: int) -> bool:
    return value > 0 and value & (value - 1) == 0


@dataclass(frozen=True)
class CacheConfig:
    size: int = 256  # bytes of data
    block: int = 16  # bytes per line
    ways: int = 1  # 1 = direct-mapped; size // block = fully associative
    policy: str = "lru"
    write_policy: str = "write-back"
    miss_penalty: int = 10  # cycles to fetch a block from memory

    def __post_init__(self) -> None:
        if not all(_power_of_two(v) for v in (self.size, self.block, self.ways)):
            raise ValueError("Cache size, block size and ways must be powers of two")
        if self.block < 4 or self.block * self.ways > self.size or self.size > 65536:
            raise ValueError("Need 4 <= block, block x ways <= size <= 64 KB")
        if self.policy not in POLICIES:
            raise ValueError(f"Unknown replacement policy {self.policy!r}; choose from {POLICIES}")
        if self.write_policy not in WRITE_POLICIES:
            raise ValueError(f"Unknown write policy {self.write_policy!r}")
        if not 0 <= self.miss_penalty <= 1000:
            raise ValueError("miss_penalty must be 0..1000 cycles")

    @property
    def lines(self) -> int:
        return self.size // self.block

    @property
    def sets(self) -> int:
        return self.lines // self.ways

    @property
    def offset_bits(self) -> int:
        return self.block.bit_length() - 1

    @property
    def index_bits(self) -> int:
        return self.sets.bit_length() - 1


@dataclass(slots=True)
class Line:
    valid: bool = False
    tag: int = 0
    dirty: bool = False
    last_used: int = 0  # access number (LRU)
    loaded: int = 0  # access number when filled (FIFO)


@dataclass
class Access:
    address: int
    write: bool
    block: int  # block address (address >> offset bits)
    tag: int
    index: int
    offset: int
    hit: bool
    way: int | None  # None: a write miss that did not allocate
    miss: str | None = None  # compulsory / capacity / conflict
    evicted: int | None = None  # block address of the replaced line
    writeback: bool = False  # the replaced line was dirty

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


COUNTERS = ("accesses", "reads", "writes", "hits", "misses", "compulsory", "capacity",
            "conflict", "writebacks", "memory_writes")


@dataclass
class Cache:
    config: CacheConfig
    sets: list[list[Line]] = field(init=False)
    counters: dict[str, int] = field(init=False)
    clock: int = field(init=False, default=0)
    seen: set[int] = field(init=False, default_factory=set)
    shadow: dict[int, int] = field(init=False, default_factory=dict)  # block -> last use
    history: list[Access] = field(init=False, default_factory=list)
    journal: list[tuple] = field(init=False, default_factory=list)

    def __post_init__(self) -> None:
        c = self.config
        self.sets = [[Line() for _ in range(c.ways)] for _ in range(c.sets)]
        self.counters = dict.fromkeys(COUNTERS, 0)

    # --- Address split ---

    def split(self, address: int) -> tuple[int, int, int]:
        """(tag, index, offset) of an address."""
        c = self.config
        offset = address & (c.block - 1)
        block = address >> c.offset_bits
        return block >> c.index_bits, block & (c.sets - 1), offset

    # --- Accesses ---

    def access_range(self, address: int, length: int, write: bool) -> list[Access]:
        """One memory operand: every block it touches (a SIC word may straddle two)."""
        shift = self.config.offset_bits
        first, last = address >> shift, (address + max(length, 1) - 1) >> shift
        return [self.access(max(address, b << shift), write) for b in range(first, last + 1)]

    def access(self, address: int, write: bool) -> Access:
        c = self.config
        tag, index, offset = self.split(address)
        block = address >> c.offset_bits
        self._log_scalar()
        self.clock += 1
        lines = self.sets[index]
        way = next((w for w, line in enumerate(lines) if line.valid and line.tag == tag), None)

        miss_kind = None
        if way is None:
            miss_kind = self._classify(block)
        self._touch_shadow(block, allocate=not (write and c.write_policy == "write-through"))
        if block not in self.seen:
            self.journal.append(("seen", block))
            self.seen.add(block)

        result = Access(address, write, block, tag, index, offset, way is not None, way, miss_kind)
        counters = self.counters
        counters["accesses"] += 1
        counters["writes" if write else "reads"] += 1
        if way is not None:
            counters["hits"] += 1
            self._set_line(index, way, last_used=self.clock,
                           dirty=lines[way].dirty or (write and c.write_policy == "write-back"))
        else:
            counters["misses"] += 1
            counters[miss_kind] += 1
            if not (write and c.write_policy == "write-through"):  # allocate
                way = self._victim(lines)
                victim = lines[way]
                if victim.valid:
                    result.evicted = (victim.tag << c.index_bits) | index
                    result.writeback = victim.dirty
                    counters["writebacks"] += int(victim.dirty)
                self._set_line(index, way, valid=True, tag=tag, last_used=self.clock,
                               loaded=self.clock, dirty=write and c.write_policy == "write-back")
                result.way = way
        if write and c.write_policy == "write-through":
            counters["memory_writes"] += 1
        self.journal.append(("history",))
        self.history.append(result)
        if len(self.history) > 64:
            self.journal.append(("history_drop", self.history.pop(0)))
        return result

    def _victim(self, lines: list[Line]) -> int:
        for way, line in enumerate(lines):
            if not line.valid:
                return way
        key = (lambda w: lines[w].last_used) if self.config.policy == "lru" else (
            lambda w: lines[w].loaded)
        return min(range(len(lines)), key=key)

    def _classify(self, block: int) -> str:
        if block not in self.seen:
            return "compulsory"
        return "conflict" if block in self.shadow else "capacity"

    def _touch_shadow(self, block: int, allocate: bool) -> None:
        """A fully associative LRU cache of the same size, to tell capacity from conflict."""
        shadow = self.shadow
        if block not in shadow and not allocate:
            return
        if block not in shadow and len(shadow) >= self.config.lines:
            oldest = min(shadow, key=shadow.__getitem__)
            self.journal.append(("shadow", oldest, shadow.pop(oldest)))
        self.journal.append(("shadow", block, shadow.get(block)))
        shadow[block] = self.clock

    # --- Journal (undo) ---

    def _log_scalar(self) -> None:
        self.journal.append(("scalar", self.clock, dict(self.counters)))

    def _set_line(self, index: int, way: int, **changes: Any) -> None:
        line = self.sets[index][way]
        self.journal.append(("line", index, way, Line(line.valid, line.tag, line.dirty,
                                                      line.last_used, line.loaded)))
        for name, value in changes.items():
            setattr(line, name, value)

    def mark(self) -> int:
        return len(self.journal)

    def rollback(self, mark: int) -> None:
        while len(self.journal) > mark:
            entry = self.journal.pop()
            kind = entry[0]
            if kind == "scalar":
                self.clock, self.counters = entry[1], entry[2]
            elif kind == "line":
                self.sets[entry[1]][entry[2]] = entry[3]
            elif kind == "seen":
                self.seen.discard(entry[1])
            elif kind == "shadow":
                if entry[2] is None:
                    self.shadow.pop(entry[1], None)
                else:
                    self.shadow[entry[1]] = entry[2]
            elif kind == "history":
                self.history.pop()
            elif kind == "history_drop":
                self.history.insert(0, entry[1])

    def forget_journal(self) -> None:
        """Drop undo information (for runs without undo)."""
        self.journal.clear()

    # --- Views ---

    def stats(self) -> dict[str, Any]:
        c = self.counters
        rate = c["hits"] / c["accesses"] if c["accesses"] else None
        return {f"cache_{k}": v for k, v in c.items()} | {"cache_hit_rate": rate}

    def _line_view(self, index: int, ln: Line) -> dict[str, Any]:
        c = self.config
        if not ln.valid:
            return {"valid": False, "tag": 0, "dirty": False, "block": None, "age": None}
        used = ln.last_used if c.policy == "lru" else ln.loaded
        return {"valid": True, "tag": ln.tag, "dirty": ln.dirty,
                "block": ((ln.tag << c.index_bits) | index) << c.offset_bits,
                "age": self.clock - used}

    def view(self, last: int = 8) -> dict[str, Any]:
        c = self.config
        return {
            "config": asdict(c) | {"sets": c.sets, "lines": c.lines, "offset_bits": c.offset_bits,
                                   "index_bits": c.index_bits},
            "sets": [[self._line_view(i, ln) for ln in lines] for i, lines in enumerate(self.sets)],
            "recent": [a.to_dict() for a in self.history[-last:]],
            "counters": dict(self.counters),
            "hit_rate": self.stats()["cache_hit_rate"],
        }
