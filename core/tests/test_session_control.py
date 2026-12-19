"""Run control, reverse execution and UI views of Session."""

import json
import random

from cpusim.devices import ConsoleInputDevice, ConsoleOutputDevice
from cpusim.session import Session

# 1000 LDA FIVE / ADD THREE / STA RES / J *   (FIVE=1100, THREE=1103, RES=1106)
PROGRAM = [0x001100, 0x181103, 0x0C1106, 0x3C1009]


def make_session() -> Session:
    s = Session()
    s.load_program(PROGRAM, 0x1000)
    s.memory.write_word(0x1100, 5)
    s.memory.write_word(0x1103, 3)
    s.registers.PC = 0x1000
    return s


def test_run_until_halt():
    s = make_session()
    result = s.run()
    assert (result.reason, result.steps) == ("halted", 4)
    assert s.memory.read_word(0x1106) == 8


def test_step_stops_when_halted():
    s = make_session()
    assert s.step(100) == 4


def test_run_stops_at_breakpoint_but_can_resume_from_it():
    s = make_session()
    s.breakpoints.add(0x1006)
    assert s.run().reason == "breakpoint"
    assert s.registers.PC == 0x1006
    assert s.run().reason == "halted"


def test_run_respects_max_steps():
    s = make_session()
    assert s.run(max_steps=2).reason == "max_steps"
    assert s.registers.PC == 0x1006


def test_undo_restores_registers_and_memory():
    s = make_session()
    initial_regs = s.registers.snapshot()
    initial_mem = s.read_memory(0, s.memory.SIZE)
    s.run()
    assert s.undo(4) == 4
    assert s.registers.snapshot() == initial_regs
    assert s.read_memory(0, s.memory.SIZE) == initial_mem
    assert not s.can_undo


def test_undo_restores_device_state():
    s = Session()
    keyboard, screen = ConsoleInputDevice(), ConsoleOutputDevice()
    keyboard.set_input("hi")
    s.devices.add_device(0xF1, keyboard)
    s.devices.add_device(0xF2, screen)
    s.memory.write_bytes(0x1200, bytes([0xF1, 0xF2]))  # INPUT / OUTPUT device bytes
    s.load_program([0xD81200, 0xDC1201], 0x1000)  # RD INPUT / WD OUTPUT
    s.registers.PC = 0x1000
    s.step(2)
    assert screen.get_output() == "h"
    s.undo(2)
    assert screen.get_output() == ""
    s.step(2)
    assert screen.get_output() == "h"  # the same character is read again


def test_undo_after_a_trap():
    s = Session()
    s.memory.write_word(0x09, 0x0700)
    s.memory.write_bytes(0x2000, bytes([0xB0, 0x50]))  # SVC 5
    s.registers.PC = 0x2000
    s.step()
    assert s.registers.PC == 0x0700
    s.undo()
    assert s.registers.PC == 0x2000
    assert s.memory.read_word(0x00) == 0 and s.memory.read_word(0x03) == 0


def test_random_programs_undo_to_the_initial_state():
    """Property: running k steps and undoing k steps restores the exact initial state."""
    rng = random.Random(1234)
    opcodes = [0x00, 0x0C, 0x18, 0x1C, 0x28, 0x30]  # LDA STA ADD SUB COMP JEQ
    for _ in range(50):
        s = Session()
        words = [
            (rng.choice(opcodes) << 16) | (rng.randrange(2) << 15) | rng.randrange(0x2000, 0x2100)
            for _ in range(20)
        ]
        s.load_program(words, 0x1000)
        s.registers.PC = 0x1000
        s.registers.X = rng.randrange(0x40)
        regs, mem = s.registers.snapshot(), s.read_memory(0, s.memory.SIZE)
        k = s.step(rng.randrange(1, 15))
        s.undo(k)
        assert s.registers.snapshot() == regs
        assert s.read_memory(0, s.memory.SIZE) == mem


def test_snapshot_and_events_are_json_serializable():
    s = make_session()
    s.run()
    json.dumps(s.snapshot())
    events = s.drain_events()
    json.dumps(events)
    assert [e["text"] for e in events if e["kind"] == "retire"] == [
        "LDA    1100", "ADD    1103", "STA    1106", "J      1009"
    ]
    assert s.drain_events() == []
    json.dumps(s.describe())


def test_reset_clears_history():
    s = make_session()
    s.step()
    s.reset()
    assert not s.can_undo
    assert s.registers.PC == 0


def test_fast_run_gives_the_same_result_and_clears_history():
    traced, fast = make_session(), make_session()
    traced.step()
    fast.step()
    assert fast.can_undo
    r1, r2 = traced.run(), fast.run(fast=True)
    assert (r1.reason, r1.steps) == (r2.reason, r2.steps)
    assert traced.registers.snapshot() == fast.registers.snapshot()
    assert traced.read_memory(0, 0x2000) == fast.read_memory(0, 0x2000)
    assert traced.microarch.stats() == fast.microarch.stats()
    assert not fast.can_undo
    # Tracing is back on afterwards
    fast.registers.PC = 0x1000
    fast.step()
    assert fast.can_undo


def test_fast_run_stops_at_breakpoints_and_handles_traps():
    s = make_session()
    s.breakpoints.add(0x1006)
    assert s.run(fast=True).reason == "breakpoint"
    t = Session()
    t.memory.write_word(0x09, 0x0700)
    t.memory.write_word(0x0700, 0x3C0700)  # handler: J *
    t.memory.write_bytes(0x2000, bytes([0xB0, 0x50]))  # SVC 5
    t.registers.PC = 0x2000
    assert t.run(fast=True).reason == "halted"
    assert t.registers.PC == 0x0700
