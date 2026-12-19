# 🗺️ Roadmap

The phases, scope and exit criteria are defined in
[`docs/PLATFORM_DESIGN.md` §8](docs/PLATFORM_DESIGN.md#8-實作路線圖). This file tracks progress.

| Phase | Scope | Status |
|---|---|---|
| P0 | Core refactor: `core/` package, ISA / microarchitecture plug-ins, event trace, undo, `Session`, CI | ✅ Done |
| P1 | Complete SIC instruction set, assembler Pass 2 (H/T/E records, listing) | ✅ Done |
| P2 | Web MVP: Vite + React, Pyodide worker, editor, register / memory views, step / undo | ✅ Done |
| P3 | Lesson engine + units U1–U2 (first version for students) | ✅ Done |
| P4 | System-software visualization (assembler, loader) + simple datapath diagram | ✅ Done |
| P5 | SIC/XE: formats 1–4, `nixbpe` addressing, effective-address visualizer | 🟡 Core done, polish left |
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

## P1 — delivered

- All standard SIC instructions: `LDX STX LDL STL LDCH STCH STSW JSUB RSUB TIX JLT JGT MUL DIV AND OR` (plus the existing ones)
- Signed (24-bit two's complement) `COMP` / `TIX`, `MUL`, `DIV` (truncates toward zero; division by zero raises interrupt code 4)
- Fixed: `TD` / `RD` / `WD` now take the device number from the byte at the operand address (Beck semantics)
- Fixed: the condition code occupies only the low 6 bits of SW, so `COMP` no longer clears the user-mode bit and conditional jumps work in user mode
- Assembler Pass 2: object code, H/T/E records (30-byte text records, break at `RESW`/`RESB`), listing, `*` operand, signed `WORD`, `BYTE C'...'` with spaces
- `assemble()` collects all errors with line numbers instead of stopping at the first; `Session.assemble()` assembles and loads
- Beck Fig. 2.1 COPY ships as `cpusim.isa.sic.examples`; its object program matches Fig. 2.3 byte for byte and it runs end to end

## P2 — delivered

- `web/`: Vite 8 + React 19 + TypeScript 7 app; the Python core runs in Pyodide 314 (Python 3.14) inside a Web Worker
- `cpusim.api`: versioned JSON API (assemble, step, run, undo, reset, breakpoints, device input); memory is synced as changed 256-byte blocks
- CodeMirror editor with SIC highlighting, error markers, breakpoint gutter and the current-PC line
- Register view (hex / dec / bin, CC and mode, changed registers highlighted), memory hex dump (PC, written bytes, symbols, follow PC), I/O device panel, listing / SYMTAB / object code
- Run control: step, back (undo), run at 1–30 steps/s for animation or at full speed in chunks, stop; F10 / Shift+F10 / F5 / Ctrl+Enter
- Fast run mode in the core (`Session.run(fast=True)`, no undo history)
- Illegal instructions stop the run with the machine state shown, instead of failing silently
- The web machine keeps `J *` at address 0 as a minimal monitor, so programs that `RSUB` to their caller (Beck's COPY) halt cleanly
- Traditional Chinese / English UI, light and dark themes, offline support via a service worker
- CI: unit tests, build and Playwright end-to-end tests; deployment to GitHub Pages on `main`

## P3 — delivered

- Lesson format under `content/lessons/`: `units.toml`, one folder per lesson with `lesson.toml` (steps), `zh-TW.md` / `en.md` (sections `## Title {#id}`) and `.asm` programs; see [`content/README.md`](content/README.md)
- Step types: `read`, `watch` (notes attached to the PC line), `predict` (run to a line, answer a register / memory word / condition code, then execute and compare), `quiz` (multiple choice with explanation), `exercise` (starter code, hints, automatic checks)
- Exercise grading in Python (`cpusim.lessons.checks`): static checks (`uses_mnemonic`, `not_uses_mnemonic`) and runs with setup (words / bytes / text by symbol), device input and checks (`halts`, `register`, `memory_word`, `memory_bytes`, `output`, `max_executed`); results are codes + parameters, localized in the UI
- Content validation in the test suite: every lesson's references resolve, every reference solution passes its own checks, every starter fails them, and every `predict` line exists
- Build step compiles the course into `lessons.json` (Markdown rendered at build time; reference solutions are never shipped)
- Course / sandbox modes, course home with per-lesson progress and "continue", lesson pane with step navigation; panels chosen per lesson; progress and exercise code kept in `localStorage`, separate from the sandbox program
- 10 lessons: U1 (memory, fetch–execute, first program) and U2 (arithmetic, branches, `TIX` loops, arrays, characters, subroutines, I/O), Traditional Chinese text with bilingual titles

## P4 — delivered

- Assembler process record (`AssemblyResult.process()`): Pass 1 LOCCTR / size / SYMTAB insertions per line, Pass 2 object code and the T records each line went into; replayed step by step in the **assembler process** panel (LOCCTR, growing SYMTAB, object program being written)
- Relocatable programs: a program that starts at 0 gets an M record for every address field (`M<addr+1>04`)
- New loader: structured H / T / M / E handling, general M-record rule (low 4n bits of ⌈n/2⌉ bytes; sign optional), clear errors, and a `LoadStep` per record; `Session.load_object_code` returns the `LoadResult`
- API: `assemble(source, load_address)` returns `process` and `load`; `load(load_address)` relocates the current program (kept across reset); running off the end of memory is reported like an illegal instruction
- **Loader** panel: choose a load address, step through the records with explanations, the bytes each record wrote or changed are outlined in the memory view; PC line, breakpoints and symbols follow the relocation
- Declarative **datapath** diagrams (`content/datapaths/*.json`: components, wires, event bindings) and a renderer; the SIC functional model's diagram lights up the paths of the last instruction with the values on the wires
- Lesson engine: `predict` questions about the assembly (`symbol_address`, `object_code_line`, `program_length`), programs on `read` / `quiz` steps, checks `symbol`, `program_length`, `relocatable`, runs at a `load_address`
- Unit U3 (3 lessons: Pass 1, Pass 2 and the object program, loader and relocation); U1-02 now introduces the datapath

## P5 — delivered so far

- `sicxe` ISA (`cpusim.isa.sicxe`): formats 1–4, n i x b p e decoding, simple / immediate / indirect / SIC-compatible addressing, PC- and base-relative TA, 1 MB memory, registers B S T F, register-to-register instructions, SHIFTL/R, TIXR, 48-bit floating point (LDF/STF/ADDF/SUBF/MULF/DIVF/COMPF/FIX/FLOAT/NORM); SIO/HIO/TIO/SSK/STI are not simulated
- SIC semantics generalized: one set of handlers serves both ISAs (operand / store address helpers read the decoded addressing fields)
- SIC/XE assembler on the shared passes: `#`, `@`, `+`, `BASE` / `NOBASE`, PC-relative first then base-relative, format 4 M records; Beck Fig. 2.5 COPY assembles to Fig. 2.8 **byte for byte** and runs (also relocated)
- `WORD SYMBOL` (pointer constants, relocated with `M…06`) in both assemblers
- Monitor moved to the top of memory and L points at it, so programs that return to their caller halt wherever they are loaded
- `ISA.explain()` + API `view.next`: how the next instruction finds its operand; **effective-address panel** (bit fields, mode, TA formula, operand)
- API `set_isa`, examples per ISA; memory sync from `mem_write` events (full compare only after fast runs, undo or trace overflow)
- Web: ISA selector (sandbox program kept per ISA), XE syntax highlighting, XE registers; lessons can set `isa`
- Unit U4 (3 lessons: formats and registers, addressing modes, PC / base relative and format 4)

## Next session (P5 polish, then P6)

- ✅ `sicxe-functional` datapath, 5-digit addresses, EQU / ORG / expressions / literals + LTORG (Beck Fig. 2.10 golden)
- Lesson U4-04 on EQU and literals (draft programs were removed, to be rewritten)
- Listing shows the comment after no-operand statements (RSUB, LTORG) as an operand: cosmetic
- Program blocks (USE) and control sections (CSECT, EXTDEF/EXTREF) are not implemented yet
- English text for lessons; review U4 wording with a student
- Traced speed dropped to ~66k instr/s (generic addressing); optimise the SIC fast path if needed
- Then P6: RISC-V RV32I + side-by-side comparison

## Known items carried forward

- Lesson prose is Traditional Chinese only so far; titles, summaries and quiz choices are bilingual and `en.md` files can be added per lesson without code changes.

- M records are not generated (SIC programs are absolute); needed with SIC/XE relocation in P5.
- Measured under Pyodide (Node, Python 3.14): ~38k instructions/s traced, ~78k/s in fast mode — below the 10⁵/s target, but ample for teaching programs. Revisit if lessons need longer runs.
- GitHub Pages must be enabled once in the repository settings (Source: GitHub Actions).
