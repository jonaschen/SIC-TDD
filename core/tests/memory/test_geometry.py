import pytest

from cpusim.common.trace import Trace
from cpusim.memory import Memory


def test_default_geometry_is_sic():
    memory = Memory()
    assert (memory.SIZE, memory.word_size, memory.byteorder) == (32768, 3, "big")


def test_little_endian_32_bit_words():
    memory = Memory(size=1024, word_size=4, byteorder="little")
    memory.write_word(0, 0x11223344)
    assert memory.peek(0, 4) == bytes([0x44, 0x33, 0x22, 0x11])
    assert memory.read_word(0) == 0x11223344
    memory.write_word(4, 0x1_FFFF_FFFF)  # truncated to 32 bits
    assert memory.read_word(4) == 0xFFFFFFFF


def test_peek_and_restore_do_not_report_events():
    memory = Memory()
    trace = Trace()
    memory.attach_trace(trace)
    with trace.step():
        memory.peek(0, 3)
        memory.restore(0, b"\x01")
        memory.read_byte(0)
    assert [e.kind for e in trace.drain()] == ["mem_read"]


def test_block_access_bounds():
    memory = Memory(size=16)
    with pytest.raises(IndexError):
        memory.read_bytes(14, 3)
    with pytest.raises(IndexError):
        memory.write_bytes(-1, b"\x00")
