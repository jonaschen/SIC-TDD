# 🗺️ Roadmap

The phases, scope and exit criteria are defined in
[`docs/PLATFORM_DESIGN.md` §8](docs/PLATFORM_DESIGN.md#8-實作路線圖). This file tracks progress.

| Phase | Scope | Status |
|---|---|---|
| P0 | Core refactor: `core/` package, ISA / microarchitecture plug-ins, event trace, undo, `Session`, CI | ✅ Done |
| P1 | Complete SIC instruction set, assembler Pass 2 (H/T/E/M records, listing) | ⏳ Next |
| P2 | Web MVP: Vite + React, Pyodide worker, editor, register / memory views, step / undo | ⏳ |
| P3 | Lesson engine + units U1–U2 (first version for students) | ⏳ |
| P4 | System-software visualization (assembler, loader) + simple datapath diagram | ⏳ |
| P5 | SIC/XE: formats 1–4, `nixbpe` addressing, effective-address visualizer | ⏳ |
| P6 | RISC-V RV32I + side-by-side comparison mode | ⏳ |
| P7 | Multi-cycle and 5-stage pipeline, hazards, forwarding, branch predictors | ⏳ |
| P8 | Cache hierarchy and visualization | ⏳ |
| P9 | Superscalar / out-of-order (Tomasulo + ROB), speculation (advanced) | ⏳ |

## P0 — delivered

- Python package `cpusim` under `core/` (`pyproject.toml`, pytest, ruff, GitHub Actions on Python 3.11–3.13)
- `ISA` interface (`decode` / `execute` / `take_trap` / `disassemble` / `describe`) with a registry; SIC migrated onto it
- `DecodedInst` carries source / destination registers and an instruction class, so future pipeline models stay ISA-independent
- Single SIC opcode table shared by the decoder and the assembler's OPTAB
- Observable state: memory, register file and devices report events (`reg_write`, `mem_read`, `mem_write`, `device_io`, `trap`, `retire`) to a `Trace`
- Reverse execution: `Session.undo(n)` restores registers, memory and device state (including after traps)
- `Microarch` interface with the functional model (cycle / retired counters, CPI, halt detection for `J *`)
- `Session` facade: load, step, run (halt / breakpoint / limit), undo, JSON snapshots and event stream
- Fixed `Instruction` word-range validation (the test that had been failing)

## Known items carried into P1

- `TD` / `RD` / `WD` use the operand *address* as the device number; Beck's SIC reads the device number from the byte *at* that address.
- Instructions still to implement: `LDX STX LDL STL LDCH STCH JSUB RSUB TIX JLT JGT MUL DIV AND OR STSW`.
- Throughput with full tracing is ~85k instructions/s in native CPython (~266k/s without tracing). A trace-free "fast run" mode is planned with the web MVP (P2) to reach the 10⁵/s target under Pyodide.
