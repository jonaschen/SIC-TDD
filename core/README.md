# cpusim

Python core of the visual CPU learning tool: pluggable ISAs (SIC today; SIC/XE and RV32I
planned), pluggable microarchitecture models, an event trace with reverse execution, and a
`Session` facade for UIs. Standard library only.

```bash
pip install -e ".[dev]"
pytest
```

See the repository's `DESIGN.md` for the architecture.
