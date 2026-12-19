"""
I/O devices addressed by an 8-bit device number.

Devices may implement ``snapshot()`` / ``restore()`` so that reverse execution
can undo I/O; devices without them still work, their I/O is just not undone.
"""

from __future__ import annotations

import io
from typing import TYPE_CHECKING, Any

from .common.events import DeviceIO

if TYPE_CHECKING:
    from .common.trace import Trace


class IODevice:
    """
    Base class for all Input/Output devices.
    """
    def test(self) -> bool:
        """Returns True if the device is ready, False if busy."""
        return True

    def reset(self):
        """Resets the device to its initial state."""
        pass

    def read(self) -> int:
        """Reads a single byte from the device."""
        return 0

    def write(self, value: int):
        """Writes a single byte to the device."""
        pass

    def snapshot(self) -> Any:
        """Returns an opaque copy of the device state (None if stateless)."""
        return None

    def restore(self, snapshot: Any) -> None:
        """Restores a state returned by ``snapshot()``."""
        pass

class ConsoleInputDevice(IODevice):
    """
    Simulates terminal input.
    """
    def __init__(self):
        self._buffer = []

    def set_input(self, data: str):
        """Pre-loads the input buffer with a string."""
        self._buffer.extend([ord(c) for c in data])

    def test(self) -> bool:
        """Ready if there is data in the buffer."""
        return len(self._buffer) > 0

    def reset(self):
        """Clears the input buffer."""
        self._buffer = []

    def read(self) -> int:
        """Reads the next byte from the buffer."""
        if self._buffer:
            return self._buffer.pop(0)
        return 0

    def snapshot(self) -> Any:
        return list(self._buffer)

    def restore(self, snapshot: Any) -> None:
        self._buffer = list(snapshot)

class ConsoleOutputDevice(IODevice):
    """
    Simulates terminal output.
    """
    def __init__(self):
        self._output = []

    def write(self, value: int):
        """Writes a byte (as a character) to the output buffer."""
        self._output.append(chr(value & 0xFF))

    def reset(self):
        """Clears the output buffer."""
        self._output = []

    def get_output(self) -> str:
        """Returns the accumulated output as a string."""
        return "".join(self._output)

    def snapshot(self) -> Any:
        return list(self._output)

    def restore(self, snapshot: Any) -> None:
        self._output = list(snapshot)

class FileBackedDevice(IODevice):
    """
    Base class for devices that are backed by a byte stream.
    Used for Disk and Tape simulations.
    """
    def __init__(self):
        self._stream = io.BytesIO()

    def reset(self):
        """Resets the stream to an empty state."""
        self._stream = io.BytesIO()

    def read(self) -> int:
        """Reads a single byte from the stream."""
        byte = self._stream.read(1)
        if not byte:
            return 0
        return byte[0]

    def write(self, value: int):
        """Writes a single byte to the stream."""
        self._stream.write(bytes([value & 0xFF]))

    def seek(self, offset: int):
        """Seeks to a specific position in the stream."""
        self._stream.seek(offset)

    def snapshot(self) -> Any:
        return (self._stream.getvalue(), self._stream.tell())

    def restore(self, snapshot: Any) -> None:
        data, position = snapshot
        self._stream = io.BytesIO(data)
        self._stream.seek(position)

class DiskDevice(FileBackedDevice):
    """
    Simulates a Disk device.
    """
    pass

class TapeDevice(FileBackedDevice):
    """
    Simulates a Tape device.
    """
    def rewind(self):
        """Rewinds the tape to the beginning."""
        self.seek(0)

class DeviceManager:
    """
    Manages the collection of IO devices attached to the machine.
    ISA semantics should use ``test`` / ``read`` / ``write`` so I/O is traced.
    """

    def __init__(self):
        self._devices: dict[int, Any] = {}
        self._trace: Trace | None = None

    def attach_trace(self, trace: Trace | None) -> None:
        self._trace = trace

    def add_device(self, device_id: int, device: IODevice):
        """Registers a device with a given 8-bit ID."""
        self._devices[device_id & 0xFF] = device

    def reset(self):
        """Resets all registered devices."""
        for device in self._devices.values():
            device.reset()

    def get_device(self, device_id: int) -> IODevice | None:
        """Retrieves the device associated with the given ID, or None if not found."""
        return self._devices.get(device_id & 0xFF)

    def items(self):
        return self._devices.items()

    # --- Traced operations ---

    def test(self, device_id: int) -> bool:
        """True if the device exists and is ready."""
        device = self.get_device(device_id)
        ready = bool(device is not None and device.test())
        self._record(device_id, "test", int(ready), None)
        return ready

    def read(self, device_id: int) -> int:
        """Reads a byte; a missing device reads as 0."""
        device = self.get_device(device_id)
        if device is None:
            return 0
        before = self._snapshot(device)
        value = device.read() & 0xFF
        self._record(device_id, "read", value, before)
        return value

    def write(self, device_id: int, value: int) -> None:
        """Writes a byte; writes to a missing device are ignored."""
        device = self.get_device(device_id)
        if device is None:
            return
        before = self._snapshot(device)
        device.write(value & 0xFF)
        self._record(device_id, "write", value & 0xFF, before)

    def restore(self, device_id: int, snapshot: Any) -> None:
        device = self.get_device(device_id)
        if device is not None and hasattr(device, "restore"):
            device.restore(snapshot)

    def _snapshot(self, device: Any) -> Any:
        trace = self._trace
        if trace is None or not trace.active:
            return None
        snapshot = getattr(device, "snapshot", None)
        return snapshot() if snapshot is not None else None

    def _record(self, device_id: int, op: str, value: int, before: Any) -> None:
        trace = self._trace
        if trace is not None and trace.active:
            trace.record(DeviceIO(device_id & 0xFF, op, value, before))
