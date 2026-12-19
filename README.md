# 🧠 SIC Emulator (Simplified Instructional Computer)

Welcome to the **SIC Emulator** project — an educational emulator for the [SIC architecture](https://en.wikipedia.org/wiki/Simplified_Instructional_Computer) as defined in the textbook **_System Software: An Introduction to System Programming_** by **Leland L. Beck**.

This project is built with:
- **Python 3**
- **Test-Driven Development (TDD)**
- **Object-Oriented Design (OOD)**

We aim to build a faithful software simulation of the SIC architecture, later extendable to **SIC/XE**, with a clean, testable, and modular codebase.

---

## 📌 Goals

The project is growing from a SIC emulator into a **browser-based, visual self-learning tool for CPU architecture**:

- Pluggable **ISAs**: SIC → SIC/XE → RISC-V (RV32I)
- Pluggable **microarchitectures**: functional → multi-cycle → 5-stage pipeline → branch prediction → caches → out-of-order
- Guided, auto-checked lessons (Traditional Chinese first, English supported)
- Runs entirely in the browser (Python core via Pyodide), no install needed

See [`docs/PLATFORM_DESIGN.md`](docs/PLATFORM_DESIGN.md) for the full plan and [`ROADMAP.md`](ROADMAP.md) for progress.

---

## 🧩 Repository Layout

```
core/                     Python simulator core (package: cpusim)
  src/cpusim/
    common/               bit helpers, events, trace (undo), generic register file
    memory/               byte-addressable RAM (size / word size / byte order are parameters)
    devices.py            I/O devices and the device manager
    isa/                  ISA plug-ins: base interface + registry
      sic/                SIC: opcode table, decoder, semantics, loader, two-pass assembler, examples
      sicxe/              SIC/XE: formats 1-4, addressing modes, floats, XE assembler (literals, EQU, ORG)
      rv32i/              RISC-V RV32I + M: decoder, semantics, ecall I/O, assembler with pseudo-instructions
    microarch/            microarchitecture plug-ins: base interface + functional model
    lessons/              lesson loading and exercise grading
    compare.py            side-by-side cost measurements (instructions, code size, memory accesses)
    session.py            facade used by UIs, lessons and tests
    api.py                JSON API the web UI calls through Pyodide
  tests/                  pytest suite mirroring src/
content/lessons/          course content: TOML steps + Markdown text + .asm programs
content/datapaths/        declarative datapath diagrams (JSON)
web/                      browser app (Vite + React + TypeScript, CodeMirror, Pyodide worker)
docs/                     design documents
```

## 🚀 Quick Start

Web app (needs Node 24):

```bash
cd web
npm install
npm run dev        # http://localhost:5173  (open it over http: index.html from file:// stays blank)
npm test           # unit tests
npm run build && npm run e2e   # end-to-end tests in Chrome
```

Python core:

```bash
cd core
pip install -e ".[dev]"
pytest
```

```python
from cpusim.session import Session

s = Session(isa="sic", microarch="functional")
s.load_object_code(object_code)   # H/T/M/E records; sets the PC
s.step()                          # one instruction
s.run()                           # until halt (J *), breakpoint or step limit
s.undo()                          # reverse execution
s.snapshot(), s.drain_events()    # JSON-friendly views for UIs
```

---

![alt text](image.png)

![alt text](image-1.png)