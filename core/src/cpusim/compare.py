"""
Side-by-side measurements: run the same job written for different ISAs and
count what each one costs (unit U5, "from CISC to RISC").

Instruction fetches are counted separately from data accesses, so the numbers
show the load/store idea directly: a SIC program touches data memory in most
instructions, a RISC-V program only in loads and stores.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from . import webmachine
from .session import Session


def measure(isa: str, source: str, input_text: str = "", max_steps: int = 20_000) -> dict[str, Any]:
    session = Session(isa=isa)
    assembly = session.assemble(source, load=False)
    out: dict[str, Any] = {"isa": isa, "ok": assembly.ok}
    if not assembly.ok:
        out["errors"] = [{"line": e.line, "message": e.message} for e in assembly.errors]
        return out
    webmachine.prepare(session, assembly.object_code, input_text)
    monitor = webmachine.MONITOR.get(isa, (None,))[0]

    executed = 0
    fetch_bytes = data_reads = data_writes = data_read_bytes = data_write_bytes = 0
    static: dict[int, int] = {}  # pc -> length of every instruction executed
    mnemonics: Counter[str] = Counter()
    error = None
    for _ in range(max_steps):
        pc = session.state.pc
        if pc == monitor:
            break
        try:
            session.step()
        except webmachine.FAULTS as e:
            error = str(e)
            break
        fetching = True  # the reads at the PC before anything else are the fetch
        for event in session.drain_events():
            kind = event["kind"]
            if fetching and kind == "mem_read" and event["addr"] == pc:
                continue
            fetching = False
            if kind == "mem_read":
                data_reads += 1
                data_read_bytes += len(event["data"]) // 2
            elif kind == "mem_write":
                data_writes += 1
                data_write_bytes += len(event["new"]) // 2
            elif kind == "retire" and event.get("mnemonic"):
                executed += 1
                fetch_bytes += event["length"]
                static[pc] = event["length"]
                mnemonics[event["mnemonic"].upper()] += 1
        if session.halted:
            break

    out.update(
        instructions=executed,
        static_instructions=len(static),
        code_bytes=sum(static.values()),
        fetch_bytes=fetch_bytes,
        data_reads=data_reads,
        data_writes=data_writes,
        data_bytes=data_read_bytes + data_write_bytes,
        mnemonics=dict(mnemonics.most_common()),
        output=webmachine.output_text(session),
        finished=session.halted or session.state.pc == monitor,
        error=error,
    )
    return out
