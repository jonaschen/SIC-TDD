"""Contract tests for the JSON API used by the web front end."""

import base64
import json

import pytest

from cpusim.api import API_VERSION, Api
from cpusim.isa.sic import examples


def call(api: Api, method: str, **params):
    response = json.loads(api.handle(json.dumps({"id": 7, "method": method, "params": params})))
    assert response["id"] == 7
    return response


def ok(api: Api, method: str, **params):
    response = call(api, method, **params)
    assert response["ok"], response
    return response["result"]


@pytest.fixture
def api() -> Api:
    return Api()


def test_hello(api):
    info = ok(api, "hello")
    assert info["api_version"] == API_VERSION
    assert "sic" in info["isas"]
    assert info["devices"] == {"input": 0xF1, "output": 0x05}


def test_errors_are_reported_not_raised(api):
    response = call(api, "no_such_method")
    assert not response["ok"]
    assert "Unknown method" in response["error"]["message"]
    assert json.loads(api.handle("not json"))["ok"] is False


def test_assemble_loads_and_returns_full_memory(api):
    result = ok(api, "assemble", source=examples.load("copy"))
    assert result["assembly"]["ok"]
    view = result["view"]
    assert view["pc"] == 0x1000
    memory = base64.b64decode(view["memory_full"])
    assert len(memory) == 32768
    assert memory[0x1000:0x1003] == bytes.fromhex("141033")


def test_assembly_errors_do_not_change_the_machine(api):
    ok(api, "assemble", source=examples.load("copy"))
    result = ok(api, "assemble", source=" START 0\n LDA NOPE\n END\n")
    assert not result["assembly"]["ok"]
    assert result["assembly"]["errors"] == [{"line": 2, "message": "Undefined symbol: NOPE"}]
    assert result["view"]["pc"] == 0x1000


STORE = " START 1000\n LDA K\n STA R\n J *\nK WORD 5\nR WORD 0\n END\n"


def test_step_reports_only_changed_memory_blocks(api):
    ok(api, "assemble", source=STORE)
    view = ok(api, "step", n=2)  # STA R changes 100C..100E
    assert "memory_full" not in view
    assert [b["addr"] for b in view["memory_blocks"]] == [0x1000]
    block = base64.b64decode(view["memory_blocks"][0]["data"])
    assert block[0x0C:0x0F] == bytes([0, 0, 5])
    assert view["executed"] == 2
    assert any(e["kind"] == "retire" for e in view["events"])
    assert ok(api, "view")["memory_blocks"] == []


def test_copy_program_through_the_api(api):
    ok(api, "assemble", source=examples.load("copy"))
    ok(api, "set_input", text="ABC\\0\\0")
    result = ok(api, "run")
    assert result["reason"] == "halted"  # RSUB to the monitor's J * (L points there)
    assert result["pc"] == 0x7FFD
    assert result["output"] == "ABCEOF"
    assert result["input_remaining"] == 0


def test_reset_restores_the_loaded_program_and_input(api):
    ok(api, "assemble", source=examples.load("copy"))
    ok(api, "set_input", text="X\\0\\0")
    ok(api, "set_breakpoints", addresses=[0])
    ok(api, "run", fast=True)
    view = ok(api, "reset")
    assert view["pc"] == 0x1000
    assert view["output"] == ""
    assert view["input_remaining"] == 3
    assert view["breakpoints"] == [0]
    assert "memory_full" in view


def test_undo_reports_restored_memory(api):
    ok(api, "assemble", source=STORE)
    ok(api, "step", n=2)
    view = ok(api, "undo")
    assert view["undone"] == 1
    assert view["pc"] == 0x1003
    assert [b["addr"] for b in view["memory_blocks"]] == [0x1000]
    assert view["events"] == []


def test_examples(api):
    assert "copy" in ok(api, "examples")
    assert "COPY" in ok(api, "example", name="copy")


def test_illegal_instruction_returns_the_state_with_an_error(api):
    ok(api, "assemble", source=" START 1000\n LDA K\nK BYTE X'FF0000'\n END\n")
    result = ok(api, "run")
    assert result["reason"] == "error"
    assert "Opcode FF is not implemented" in result["error"]
    assert result["registers"]["A"] == 0xFF0000
    assert result["executed"] == 1


RELOCATABLE = "R START 0\nF LDA V\n STA V\n J *\nV WORD 9\n END F\n"


def test_assemble_reports_process_and_load_steps(api):
    result = ok(api, "assemble", source=RELOCATABLE)
    assert {"pass1", "pass2", "records"} <= result["assembly"]["process"].keys()
    assert [s["kind"] for s in result["load"]["steps"]] == ["H", "T", "M", "M", "M", "E"]
    assert result["load"]["offset"] == 0


def test_load_relocates_and_survives_reset(api):
    ok(api, "assemble", source=RELOCATABLE)
    result = ok(api, "load", load_address=0x2000)
    assert result["load"]["offset"] == 0x2000
    assert result["view"]["pc"] == 0x2000
    ok(api, "step", n=2)
    view = ok(api, "reset")
    assert view["pc"] == 0x2000  # reset reloads at the chosen address
    memory = base64.b64decode(view["memory_full"])
    assert memory[0x2000:0x2003].hex() == "002009"  # LDA V, V relocated to 2009


def test_load_before_assemble_is_an_error(api):
    assert not call(api, "load")["ok"]


def test_running_off_the_end_of_memory_is_reported_as_a_fault(api):
    ok(api, "assemble", source="P START 7FF8\nF LDA Z\nZ WORD 0\n END F\n")
    view = ok(api, "run", max_steps=10)
    assert view["reason"] == "error" and "memory" in view["error"]


def test_memory_changes_are_synced_after_long_and_fast_runs(api):
    # Writes a word per iteration at increasing addresses: more events than the trace keeps.
    source = ("P START 1000\nF LDX ZERO\nL STX BUF,X\n TIX N\n JLT L\n J *\n"
              "ZERO WORD 0\nN WORD 4000\nBUF RESB 4100\n END F\n")
    shadow = bytearray(base64.b64decode(ok(api, "assemble", source=source)["view"]["memory_full"]))
    for fast in (False, True):
        ok(api, "reset")
        view = ok(api, "run", max_steps=20_000, fast=fast)
        for block in view["memory_blocks"]:
            data = base64.b64decode(block["data"])
            shadow[block["addr"]:block["addr"] + len(data)] = data
        assert bytes(shadow) == base64.b64decode(ok(api, "view", full=True)["memory_full"])


def test_switching_to_sicxe(api):
    result = ok(api, "set_isa", isa="sicxe")
    assert result["hello"]["describe"]["isa"]["id"] == "sicxe"
    assert "copy" in ok(api, "examples")
    ok(api, "assemble", source=ok(api, "example", name="copy"))
    view = ok(api, "step")
    assert view["next"]["mnemonic"] == "LDB" and view["next"]["mode"] == "immediate"
    assert not call(api, "set_isa", isa="z80")["ok"]


def test_switching_to_rv32i(api):
    ok(api, "set_isa", isa="rv32i")
    assert ok(api, "examples") == ["copy", "hello", "sum"]
    ok(api, "assemble", source=ok(api, "example", name="sum"))
    ok(api, "step", n=2)
    view = ok(api, "step")
    assert view["next"]["mnemonic"] == "addi" and view["next"]["rv_format"] == "I"
    view = ok(api, "run", max_steps=1000)
    assert view["registers"]["a0"] == 55


def test_switching_to_the_pipeline_keeps_the_program(api):
    ok(api, "set_isa", isa="rv32i")
    ok(api, "assemble", source=ok(api, "example", name="sum"))
    result = ok(api, "set_microarch", microarch="pipe5", options={"forwarding": False, "predictor": "2bit"})
    assert result["hello"]["describe"]["microarch"]["id"] == "pipe5"
    view = ok(api, "run", max_steps=1000)
    assert view["output"] == "55" and view["pipeline"]["predictor"] == "2bit"
    assert view["stats"]["cycles"] > view["stats"]["retired"]
    retired = [r for r in view["pipeline"]["records"] if not r["flushed"]]
    assert retired[-1]["cycles"]["WB"] == view["stats"]["cycles"]
    ok(api, "set_isa", isa="sic")  # options survive an ISA switch
    assert ok(api, "view")["pipeline"]["forwarding"] is False
    assert not call(api, "set_microarch", microarch="ooo")["ok"]


def test_a_data_cache_shows_in_the_view(api):
    ok(api, "set_isa", isa="rv32i")
    ok(api, "assemble", source=ok(api, "example", name="sum"))
    ok(api, "set_microarch", microarch="functional", options={"cache": {"size": 64, "block": 16}})
    view = ok(api, "run", max_steps=1000)
    assert view["output"] == "55"
    assert view["cache"]["config"]["sets"] == 4
    assert view["stats"]["cache_misses"] >= 1 and view["cache"]["recent"]
    assert not call(api, "set_microarch", microarch="functional", options={"cache": {"size": 3}})["ok"]
    assert ok(api, "view")["cache"]["config"]["size"] == 64  # the old machine is kept
