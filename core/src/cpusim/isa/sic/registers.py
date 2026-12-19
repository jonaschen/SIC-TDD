"""SIC register file (with the SIC/XE registers B, S, T and F)."""

from ...common.registers import RegisterFile, RegisterSpec


class Registers(RegisterFile):
    """
    A, X, L, PC and SW are 24 bits. The SIC/XE registers B, S and T are
    24 bits and F (floating point) is 48 bits.
    """

    SPECS = (
        RegisterSpec("A", 24, "Accumulator"),
        RegisterSpec("X", 24, "Index register"),
        RegisterSpec("L", 24, "Linkage register (return address)"),
        RegisterSpec("PC", 24, "Program counter"),
        RegisterSpec("SW", 24, "Status word (condition code, mode, interrupt code)"),
        RegisterSpec("B", 24, "Base register (SIC/XE)"),
        RegisterSpec("S", 24, "General register (SIC/XE)"),
        RegisterSpec("T", 24, "General register (SIC/XE)"),
        RegisterSpec("F", 48, "Floating-point accumulator (SIC/XE)"),
    )
    __slots__ = ()

    # Mode constants (SW bit 6)
    SUPERVISOR = 0
    USER = 1
    MODE_BIT = 0x40

    @property
    def mode(self) -> int:
        """Current mode from SW bit 6: 0 = Supervisor, 1 = User."""
        return (self.SW >> 6) & 1

    @mode.setter
    def mode(self, value: int) -> None:
        if value == self.USER:
            self.SW = self.SW | self.MODE_BIT
        else:
            self.SW = self.SW & ~self.MODE_BIT
