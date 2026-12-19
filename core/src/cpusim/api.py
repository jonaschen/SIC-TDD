"""
JSON request/response API for front ends (the web UI calls it through Pyodide).

    request:  {"id": 1, "method": "step", "params": {"n": 1}}
    response: {"id": 1, "ok": true, "result": {...}}
              {"id": 1, "ok": false, "error": {"type": "...", "message": "..."}}

Every method that can change the machine returns a *view*: registers,
counters, recent events, device output and the memory blocks that changed
since the previous view. The full memory image is only sent after a reset
or load (``memory_full``), so traffic stays small even for 1 MB memories.
"""

from __future__ import annotations

import base64
import json
from collections.abc import Callable
from typing import Any

from . import __version__, webmachine
from .isa import available_isas
from .microarch import available_microarchs
from .session import Session

API_VERSION = 1
BLOCK = 256  # granularity of memory change reports, in bytes
MAX_VIEW_EVENTS = 200  # recent events included in a view (for highlighting)

INPUT_DEVICE = webmachine.INPUT_DEVICE
OUTPUT_DEVICE = webmachine.OUTPUT_DEVICE


class Api:
    def __init__(self, isa: str = "sic", microarch: str = "functional"):
        self.session = Session(isa=isa, microarch=microarch)
        self._object_code: str | None = None
        self._input_text = ""
        self._load_address: int | None = None
        webmachine.attach_devices(self.session)
        self._shadow = b""

    # --- Dispatch ---

    def handle(self, request: str) -> str:
        """Handle one JSON request string; always returns a JSON response string."""
        request_id = None
        try:
            message = json.loads(request)
            request_id = message.get("id")
            method = self._methods().get(message.get("method", ""))
            if method is None:
                raise ValueError(f"Unknown method: {message.get('method')!r}")
            result = method(**(message.get("params") or {}))
            return json.dumps({"id": request_id, "ok": True, "result": result})
        except Exception as e:  # report every failure to the caller
            error = {"type": type(e).__name__, "message": str(e)}
            return json.dumps({"id": request_id, "ok": False, "error": error})

    def _methods(self) -> dict[str, Callable[..., Any]]:
        return {
            "hello": self.hello,
            "assemble": self.assemble,
            "load": self.load,
            "reset": self.reset,
            "step": self.step,
            "run": self.run,
            "undo": self.undo,
            "view": self.view,
            "set_breakpoints": self.set_breakpoints,
            "set_input": self.set_input,
            "examples": self.examples,
            "example": self.example,
            "check": self.check,
        }

    # --- Methods ---

    def hello(self) -> dict[str, Any]:
        return {
            "api_version": API_VERSION,
            "core_version": __version__,
            "isas": available_isas(),
            "microarchs": available_microarchs(),
            "describe": self.session.describe(),
            "devices": {"input": INPUT_DEVICE, "output": OUTPUT_DEVICE},
        }

    def assemble(self, source: str, load_address: int | None = None) -> dict[str, Any]:
        """
        Assemble; on success load the program (relocated to ``load_address`` if
        given). Returns the assembly result with its pass-by-pass ``process``,
        the loader's steps (``load``) and a view.
        """
        result = self.session.assemble(source, load=False)
        load = None
        if result.ok:
            self._object_code = result.object_code
            self._load_address = load_address
            load = self._reload()
        assembly = {**result.to_dict(), "process": result.process()}
        return {"assembly": assembly, "load": load, "view": self._view(full=result.ok)}

    def load(self, load_address: int | None = None) -> dict[str, Any]:
        """Reload the last assembled program at ``load_address`` (None: as assembled)."""
        if not self._object_code:
            raise ValueError("Nothing has been assembled yet.")
        self._load_address = load_address
        return {"load": self._reload(), "view": self._view(full=True)}

    def reset(self) -> dict[str, Any]:
        """Back to the state right after loading the last assembled program."""
        self._reload()
        return self._view(full=True)

    def step(self, n: int = 1) -> dict[str, Any]:
        before = self.session.microarch.retired
        try:
            self.session.step(n)
        except webmachine.FAULTS as e:
            return self._fault(e, before)
        return {**self._view(), "executed": self.session.microarch.retired - before}

    def run(self, max_steps: int = 100_000, fast: bool = False) -> dict[str, Any]:
        before = self.session.microarch.retired
        try:
            result = self.session.run(max_steps=max_steps, fast=fast)
        except webmachine.FAULTS as e:
            return self._fault(e, before)
        return {**self._view(), "reason": result.reason, "executed": result.steps}

    def _fault(self, error: Exception, retired_before: int) -> dict[str, Any]:
        """The program hit an illegal instruction: report it with the machine state."""
        return {
            **self._view(),
            "reason": "error",
            "error": str(error),
            "executed": self.session.microarch.retired - retired_before,
        }

    def undo(self, n: int = 1) -> dict[str, Any]:
        undone = self.session.undo(n)
        self.session.trace.drain()  # events of undone steps are no longer relevant
        return {**self._view(), "undone": undone}

    def view(self, full: bool = False) -> dict[str, Any]:
        return self._view(full=full)

    def set_breakpoints(self, addresses: list[int]) -> list[int]:
        self.session.breakpoints = set(addresses)
        return sorted(self.session.breakpoints)

    def set_input(self, text: str) -> dict[str, Any]:
        """Set the text the input device will provide (takes effect from now on)."""
        self._input_text = text
        keyboard = self.session.devices.get_device(INPUT_DEVICE)
        keyboard.reset()
        keyboard.set_input(webmachine.decode_escapes(text))
        return self._view()

    def examples(self) -> list[str]:
        from .isa.sic import examples

        return examples.names()

    def example(self, name: str) -> str:
        from .isa.sic import examples

        return examples.load(name)

    def check(self, source: str, spec: dict[str, Any]) -> dict[str, Any]:
        """Grade a lesson exercise in fresh machines; the user's session is untouched."""
        from .lessons.checks import grade

        return grade(source, spec, isa=self.session.isa_id)

    # --- Helpers ---

    def _reload(self) -> dict[str, Any] | None:
        result = webmachine.prepare(
            self.session, self._object_code, self._input_text, self._load_address
        )
        return result.to_dict() if result else None

    def _view(self, full: bool = False) -> dict[str, Any]:
        session = self.session
        memory = session.read_memory(0, session.memory.SIZE)
        view: dict[str, Any] = {
            **session.snapshot(),
            "events": session.drain_events()[-MAX_VIEW_EVENTS:],
            "output": webmachine.output_text(session),
            "input_remaining": webmachine.input_remaining(session),
            "breakpoints": sorted(session.breakpoints),
        }
        if full or len(self._shadow) != len(memory):
            view["memory_full"] = _b64(memory)
            view["memory_blocks"] = []
        else:
            view["memory_blocks"] = [
                {"addr": addr, "data": _b64(memory[addr : addr + BLOCK])}
                for addr in range(0, len(memory), BLOCK)
                if memory[addr : addr + BLOCK] != self._shadow[addr : addr + BLOCK]
            ]
        self._shadow = memory
        return view


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")

