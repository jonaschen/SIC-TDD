"""The SIC architecture (Beck, *System Software*), with the SIC/XE pieces implemented so far."""

from .instruction import Instruction
from .isa import SIC
from .loader import Loader
from .registers import Registers
from .semantics import ProtectionError

__all__ = ["SIC", "Instruction", "Loader", "ProtectionError", "Registers"]
