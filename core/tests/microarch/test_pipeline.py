"""The 5-stage pipeline timing model on textbook (Patterson & Hennessy) cases."""

from importlib.resources import files

import pytest

from cpusim import webmachine
from cpusim.session import Session


def pipe(source: str, isa: str = "rv32i", steps: int = 10_000, **options) -> Session:
    session = Session(isa=isa, microarch="pipe5", **options)
    result = session.assemble(source, load=False)
    assert result.ok, result.errors
    webmachine.prepare(session, result.object_code)
    session.run(max_steps=steps)
    return session


def rows(session: Session) -> list[dict]:
    return [r for r in session.microarch.records if not r["flushed"]]


def test_independent_instructions_overlap_one_per_cycle():
    s = pipe("main: addi a0, zero, 1\n addi a1, zero, 2\n addi a2, zero, 3\n addi a3, zero, 4\n"
             " ebreak\n")
    r = rows(s)
    assert [x["cycles"]["IF"] for x in r] == [1, 2, 3, 4, 5]
    assert r[0]["cycles"] == {"IF": 1, "ID": 2, "EX": 3, "MEM": 4, "WB": 5}
    assert s.microarch.cycles == 5 + 4  # n instructions take n + 4 cycles
    assert s.microarch.counters["stall_cycles"] == 0


def test_alu_dependence_is_forwarded_from_ex_mem():
    s = pipe("main: addi a0, zero, 1\n add a1, a0, a0\n ebreak\n")
    consumer = rows(s)[1]
    assert consumer["stall_id"] == 0
    assert consumer["forwards"] == [{"reg": "a0", "from": 1, "path": "EX/MEM"},
                                    {"reg": "a0", "from": 1, "path": "EX/MEM"}]


def test_without_forwarding_the_consumer_waits_for_write_back():
    s = pipe("main: addi a0, zero, 1\n add a1, a0, a0\n ebreak\n", forwarding=False)
    consumer = rows(s)[1]
    assert consumer["stall_id"] == 2 and consumer["hazard"] == "raw"
    assert consumer["cycles"]["ID"] == 3 and consumer["cycles"]["EX"] == 6
    assert rows(s)[2]["stall_if"] == 2  # the next instruction waits in IF


def test_load_use_stalls_one_cycle_even_with_forwarding():
    s = pipe(".data\nv: .word 5\n.text\nmain: la t0, v\n lw a0, 0(t0)\n add a1, a0, a0\n ebreak\n")
    use = rows(s)[3]
    assert use["hazard"] == "load-use" and use["stall_id"] == 1
    assert use["forwards"][0]["path"] == "MEM/WB"
    assert s.registers.a1 == 10


def test_one_instruction_gap_needs_no_stall_for_a_load():
    s = pipe(".data\nv: .word 5\n.text\nmain: la t0, v\n lw a0, 0(t0)\n nop\n add a1, a0, a0\n"
             " ebreak\n")
    assert rows(s)[4]["stall_id"] == 0


def test_taken_branch_flushes_two_instructions_when_predicting_not_taken():
    s = pipe("main: beq zero, zero, over\n addi a0, zero, 1\n addi a0, zero, 2\nover: ebreak\n")
    flushed = [r for r in s.microarch.records if r["flushed"]]
    assert [f["text"].split()[0] for f in flushed] == ["addi", "addi"]
    branch, target = rows(s)
    assert branch["control"]["mispredict"] and branch["control"]["taken"]
    assert target["cycles"]["IF"] == branch["cycles"]["EX"] + 1  # 2-cycle penalty
    assert s.registers.a0 == 0  # the flushed instructions never executed


LOOP = """main:   li t0, 10
loop:   addi t0, t0, -1
        bnez t0, loop
        ebreak
"""


@pytest.mark.parametrize("predictor, mispredicts", [("not_taken", 9), ("taken", 2), ("1bit", 2),
                                                     ("2bit", 2)])
def test_predictors_on_a_loop(predictor, mispredicts):
    s = pipe(LOOP, predictor=predictor)
    assert s.microarch.counters["branches"] == 10
    assert s.microarch.counters["mispredicts"] == mispredicts


def test_two_bit_counter_survives_a_single_exit():
    nested = """main:   li s0, 3
outer:  li t0, 4
inner:  addi t0, t0, -1
        bnez t0, inner
        addi s0, s0, -1
        bnez s0, outer
        ebreak
"""
    one = pipe(nested, predictor="1bit").microarch.counters["mispredicts"]
    two = pipe(nested, predictor="2bit").microarch.counters["mispredicts"]
    assert two < one


def test_architectural_state_matches_the_functional_model():
    source = (files("cpusim.isa.rv32i.examples") / "sum.asm").read_text()
    piped = pipe(source, predictor="2bit")
    plain = Session(isa="rv32i")
    webmachine.prepare(plain, plain.assemble(source, load=False).object_code)
    plain.run(max_steps=10_000)
    assert piped.registers.snapshot() == plain.registers.snapshot()
    assert piped.microarch.retired == plain.microarch.retired
    assert piped.microarch.cycles > plain.microarch.cycles


def test_undo_restores_the_timing():
    s = Session(isa="rv32i", microarch="pipe5")
    webmachine.prepare(s, s.assemble(LOOP, load=False).object_code)
    s.step(5)
    before = (s.microarch.cycles, len(s.microarch.records), dict(s.microarch.counters))
    s.step(3)
    s.undo(3)
    assert (s.microarch.cycles, len(s.microarch.records), dict(s.microarch.counters)) == before
    s.step(3)  # and stepping again gives the same schedule
    assert s.microarch.records[-1]["seq"] == 8


def test_sic_in_a_pipeline_stalls_on_its_accumulator():
    # Every SIC arithmetic instruction reads memory and A: each one waits like a load-use.
    source = "P START 1000\nF LDA ONE\n ADD ONE\n ADD ONE\n STA RES\n J *\nONE WORD 1\nRES RESW 1\n END F\n"
    s = pipe(source, isa="sic", steps=5)
    hazards = [r["hazard"] for r in rows(s)[:4]]
    assert hazards == [None, "load-use", "load-use", "load-use"]


def test_options_are_validated():
    with pytest.raises(ValueError):
        Session(isa="rv32i", microarch="pipe5", predictor="psychic")
    with pytest.raises(TypeError):
        Session(isa="rv32i", microarch="functional", forwarding=False)
