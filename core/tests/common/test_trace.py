import pytest

from cpusim.common.events import MemWrite, RegWrite
from cpusim.common.trace import Trace
from cpusim.isa import get_isa


@pytest.fixture
def state_and_trace():
    state = get_isa("sic").create_state()
    trace = Trace()
    state.attach_trace(trace)
    return state, trace


def test_events_are_only_recorded_inside_a_step(state_and_trace):
    state, trace = state_and_trace
    state.registers.A = 5  # outside a step: not recorded
    with trace.step():
        state.registers.A = 7
    assert trace.depth == 1
    assert [e.to_dict() for e in trace.drain()] == [
        {"kind": "reg_write", "reg": "A", "old": 5, "new": 7}
    ]


def test_register_writes_that_change_nothing_are_not_recorded(state_and_trace):
    state, trace = state_and_trace
    with trace.step():
        state.registers.A = 0
    assert trace.drain() == []


def test_memory_writes_are_recorded_even_without_a_change(state_and_trace):
    # A store is a memory access whatever the old value was (datapaths, access counts).
    state, trace = state_and_trace
    with trace.step():
        state.memory.write_word(0x100, 0)
    assert [e.to_dict()["kind"] for e in trace.drain()] == ["mem_write"]


def test_undo_reverts_register_and_memory_writes_in_reverse_order(state_and_trace):
    state, trace = state_and_trace
    with trace.step():
        state.registers.A = 1
        state.registers.A = 2
        state.memory.write_word(0x100, 0xABCDEF)
    trace.undo(state)
    assert state.registers.A == 0
    assert state.memory.read_word(0x100) == 0
    assert trace.depth == 0


def test_undo_more_steps_than_recorded_stops_at_the_beginning(state_and_trace):
    state, trace = state_and_trace
    with trace.step():
        state.registers.X = 3
    assert len(trace.undo(state, 10)) == 1
    assert state.registers.X == 0


def test_step_is_committed_even_if_the_body_raises(state_and_trace):
    state, trace = state_and_trace
    with pytest.raises(ValueError), trace.step():
        state.registers.L = 9
        raise ValueError("boom")
    assert trace.depth == 1
    trace.undo(state)
    assert state.registers.L == 0


def test_steps_cannot_be_nested(state_and_trace):
    _, trace = state_and_trace
    with pytest.raises(RuntimeError), trace.step(), trace.step():
        pass


def test_history_is_bounded():
    state = get_isa("sic").create_state()
    trace = Trace(max_history=3)
    state.attach_trace(trace)
    for i in range(1, 6):
        with trace.step():
            state.registers.A = i
    assert trace.depth == 3
    trace.undo(state, 3)
    assert state.registers.A == 2


def test_event_dicts_encode_bytes_as_hex():
    assert MemWrite(0x10, b"\x00\x01", b"\xff\x02").to_dict() == {
        "kind": "mem_write", "addr": 0x10, "old": "0001", "new": "ff02"
    }
    assert RegWrite("A", 1, 2).to_dict()["kind"] == "reg_write"
