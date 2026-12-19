"""The teaching data cache: mapping, replacement, write policies, 3C misses, undo."""

import pytest

from cpusim import webmachine
from cpusim.cache import Cache, CacheConfig
from cpusim.session import Session


def cache(**config) -> Cache:
    return Cache(CacheConfig(**config))


def test_address_split():
    c = cache(size=256, block=16, ways=2)  # 16 lines, 8 sets: 4 offset bits, 3 index bits
    assert (c.config.sets, c.config.offset_bits, c.config.index_bits) == (8, 4, 3)
    assert c.split(0x1234) == (0x1234 >> 7, (0x1234 >> 4) & 7, 4)


def test_spatial_locality_one_miss_per_block():
    c = cache(size=64, block=16)
    hits = [c.access(a, False).hit for a in range(0, 32, 4)]
    assert hits == [False, True, True, True, False, True, True, True]
    assert c.counters["compulsory"] == 2


def test_direct_mapped_conflict_and_associativity():
    # 0x000 and 0x100 map to the same set of a 256-byte direct-mapped cache.
    direct = cache(size=256, block=16, ways=1)
    for _ in range(3):
        direct.access(0x000, False)
        direct.access(0x100, False)
    assert direct.counters["misses"] == 6
    assert (direct.counters["compulsory"], direct.counters["conflict"]) == (2, 4)
    two_way = cache(size=256, block=16, ways=2)
    for _ in range(3):
        two_way.access(0x000, False)
        two_way.access(0x100, False)
    assert two_way.counters["misses"] == 2


def test_capacity_misses():
    c = cache(size=64, block=16, ways=4)  # fully associative, 4 lines
    for _ in range(2):
        for block in range(5):  # 5 blocks cycling through 4 lines under LRU
            c.access(block * 16, False)
    assert c.counters["compulsory"] == 5
    assert c.counters["capacity"] == 5
    assert c.counters["conflict"] == 0


def test_lru_versus_fifo():
    def misses(policy):
        c = cache(size=32, block=16, ways=2, policy=policy)
        for a in (0x00, 0x10, 0x00, 0x20, 0x00):
            c.access(a, False)
        return c.counters["misses"]

    assert misses("lru") == 3  # 0x00 stays because it was used recently
    assert misses("fifo") == 4  # 0x00 was loaded first, so it goes first


def test_write_back_marks_dirty_and_writes_back_on_eviction():
    c = cache(size=16, block=16)  # one line
    c.access(0x00, True)
    assert c.sets[0][0].dirty
    result = c.access(0x10, False)
    assert result.writeback and result.evicted == 0
    assert c.counters["writebacks"] == 1


def test_write_through_does_not_allocate_on_a_write_miss():
    c = cache(size=16, block=16, write_policy="write-through")
    assert not c.access(0x00, True).hit
    assert not c.sets[0][0].valid
    c.access(0x00, False)
    c.access(0x00, True)
    assert c.counters["memory_writes"] == 2 and not c.sets[0][0].dirty


def test_word_straddling_two_blocks():
    c = cache(size=64, block=4)
    assert len(c.access_range(0x0003, 3, False)) == 2  # a SIC word at 3..5


def test_rollback_restores_everything():
    c = cache(size=32, block=16, ways=1)
    c.access(0x00, True)
    mark = c.mark()
    before = (c.view(), set(c.seen), dict(c.shadow))
    for a in (0x20, 0x40, 0x00, 0x10):
        c.access(a, True)
    c.rollback(mark)
    assert (c.view(), set(c.seen), dict(c.shadow)) == before


@pytest.mark.parametrize("config", [{"size": 100}, {"block": 2}, {"ways": 64, "size": 64},
                                    {"policy": "random"}, {"write_policy": "write-around"}])
def test_invalid_configurations(config):
    with pytest.raises(ValueError):
        CacheConfig(**config)


SUM = """        .data
arr:    .word   1, 2, 3, 4, 5, 6, 7, 8
        .text
main:   la      t0, arr
        li      t1, 8
        li      a0, 0
loop:   lw      t2, 0(t0)
        add     a0, a0, t2
        addi    t0, t0, 4
        addi    t1, t1, -1
        bnez    t1, loop
        ebreak
"""


def run(source, microarch="functional", isa="rv32i", fast=False, **options):
    s = Session(isa=isa, microarch=microarch, **options)
    webmachine.prepare(s, s.assemble(source, load=False).object_code)
    s.run(max_steps=10_000, fast=fast)
    return s


@pytest.mark.parametrize("microarch", ["functional", "pipe5"])
def test_cache_in_a_microarchitecture(microarch):
    plain = run(SUM, microarch)
    cached = run(SUM, microarch, cache={"size": 64, "block": 16, "miss_penalty": 10})
    stats = cached.microarch.stats()
    assert cached.registers.a0 == plain.registers.a0 == 36
    assert (stats["cache_accesses"], stats["cache_misses"]) == (8, 2)  # 32 bytes = 2 blocks
    assert stats["cycles"] == plain.microarch.cycles + 2 * 10


def test_pipeline_miss_holds_mem_and_everything_behind():
    s = run(SUM, "pipe5", cache={"size": 64, "block": 16, "miss_penalty": 5})
    first_load = next(r for r in s.microarch.records if r["text"].startswith("lw"))
    assert first_load["mem_stall"] == 5
    assert first_load["cycles"]["WB"] == first_load["cycles"]["MEM"] + 6
    assert s.microarch.counters["mem_stall_cycles"] == 10


def test_fast_run_still_feeds_the_cache_and_undo_still_works():
    fast = run(SUM, cache={"size": 64, "block": 16}, fast=True)
    assert fast.microarch.stats()["cache_misses"] == 2 and not fast.can_undo
    s = Session(isa="rv32i", cache={"size": 64, "block": 16})
    webmachine.prepare(s, s.assemble(SUM, load=False).object_code)
    s.step(4)  # through the first lw (la is two instructions)
    before = (s.microarch.cycles, s.microarch.cache.view())
    s.step(10)
    s.undo(10)
    assert (s.microarch.cycles, s.microarch.cache.view()) == before


def test_sic_data_accesses_skip_the_fetch():
    source = "P START 1000\nF LDA A\n STA B\n J *\nA WORD 5\nB RESW 1\n END F\n"
    s = Session(isa="sic", cache={"size": 64, "block": 4})
    webmachine.prepare(s, s.assemble(source, load=False).object_code)
    s.step(2)
    history = s.microarch.cache.history
    # LDA A reads 1009..100B (one 4-byte block), STA B writes 100C..100E; no fetches
    assert [(a.address, a.write) for a in history] == [(0x1009, False), (0x100C, True)]
    s.step(1)  # J * reads nothing but its own instruction
    assert len(history) == 2
