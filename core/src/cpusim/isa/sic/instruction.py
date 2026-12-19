class Instruction:
    """
    A raw SIC/XE instruction word with accessors for its bit fields.
    Handles Format 2 (16-bit) and Format 3 (24-bit) words.
    """

    __slots__ = ("_word", "_format")

    def __init__(self, word: int, format: int = 3):
        """
        Args:
            word: The integer representing the machine instruction.
            format: The instruction format (2 or 3), i.e. its length in bytes.

        Raises:
            ValueError: If ``word`` does not fit in ``format`` bytes.
        """
        if format not in (2, 3):
            raise ValueError(f"Unsupported instruction format: {format}")
        bits = 8 * format
        if not (0 <= word < (1 << bits)):
            raise ValueError(f"Instruction word must be a {bits}-bit value.")
        self._word = word
        self._format = format

    @property
    def word(self) -> int:
        return self._word

    @property
    def format(self) -> int:
        return self._format

    @property
    def opcode(self) -> int:
        """The 8-bit opcode."""
        if self._format == 2:
            return (self._word >> 8) & 0xFF
        return (self._word >> 16) & 0xFF

    @property
    def x(self) -> int:
        """The indexing bit (bit 15 of a Format 3 word): 1 if indexed."""
        if self._format != 3:
            return 0
        return (self._word >> 15) & 1

    @property
    def address(self) -> int:
        """The 15-bit address field (bits 0-14) of a Format 3 word."""
        if self._format != 3:
            return 0
        return self._word & 0x7FFF

    @property
    def r1(self) -> int:
        """The first register operand of a Format 2 word."""
        if self._format != 2:
            return 0
        return (self._word >> 4) & 0xF

    @property
    def r2(self) -> int:
        """The second register operand of a Format 2 word."""
        if self._format != 2:
            return 0
        return self._word & 0xF
