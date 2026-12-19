import pytest

from cpusim.isa import OpClass, available_isas, get_isa


@pytest.fixture
def sic():
    isa = get_isa("sic")
    return isa, isa.create_state()


def test_sic_is_registered():
    assert "sic" in available_isas()
    with pytest.raises(KeyError):
        get_isa("z80")


def test_decode_reports_operands_for_hazard_detection(sic):
    isa, state = sic
    state.memory.write_word(0x1000, 0x189050)  # ADD 1050,X
    inst = isa.decode(state, 0x1000)
    assert inst.mnemonic == "ADD"
    assert inst.op_class is OpClass.ALU
    assert inst.length == 3
    assert inst.fields == {"opcode": 0x18, "x": 1, "address": 0x1050}
    assert set(inst.src_regs) == {"A", "X"}
    assert inst.dst_regs == ("A",)
    assert inst.mem_read and not inst.mem_write


def test_decode_store(sic):
    isa, state = sic
    state.memory.write_word(0x1000, 0x0C2000)  # STA 2000
    inst = isa.decode(state, 0x1000)
    assert (inst.op_class, inst.src_regs, inst.dst_regs) == (OpClass.STORE, ("A",), ())
    assert inst.mem_write


def test_decode_format2(sic):
    isa, state = sic
    state.memory.write_bytes(0x1000, bytes([0xB0, 0x30]))  # SVC 3
    inst = isa.decode(state, 0x1000)
    assert (inst.mnemonic, inst.length, inst.fields["r1"]) == ("SVC", 2, 3)


def test_unknown_bytes_decode_without_raising(sic):
    isa, state = sic
    state.memory.write_word(0x1000, 0xFF0000)
    inst = isa.decode(state, 0x1000)
    assert inst.mnemonic is None
    assert inst.op_class is OpClass.UNKNOWN
    assert isa.disassemble(inst) == "WORD   FF0000"


def test_decode_does_not_change_state(sic):
    isa, state = sic
    state.memory.write_word(0x1000, 0x001050)
    before = state.registers.snapshot()
    isa.decode(state, 0x1000)
    assert state.registers.snapshot() == before


@pytest.mark.parametrize(
    "word, text",
    [(0x001050, "LDA    1050"), (0x0C9050, "STA    1050,X"), (0x4C0000, "RSUB")],
)
def test_disassemble(sic, word, text):
    isa, state = sic
    state.memory.write_word(0x1000, word)
    assert isa.disassemble(isa.decode(state, 0x1000)) == text


def test_describe_lists_registers_and_instructions(sic):
    isa, _ = sic
    info = isa.describe()
    assert [r["name"] for r in info["registers"]][:5] == ["A", "X", "L", "PC", "SW"]
    lda = next(i for i in info["instructions"] if i["mnemonic"] == "LDA")
    assert lda == {"mnemonic": "LDA", "opcode": 0, "format": 3, "class": "load",
                   "implemented": True}


def test_decode_cache_sees_self_modifying_code(sic):
    isa, state = sic
    state.memory.write_word(0x1000, 0x001050)  # LDA 1050
    assert isa.decode(state, 0x1000).mnemonic == "LDA"
    state.memory.write_word(0x1000, 0x0C1050)  # overwritten with STA 1050
    assert isa.decode(state, 0x1000).mnemonic == "STA"
