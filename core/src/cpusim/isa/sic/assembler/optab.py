from ..opcodes import INSTRUCTIONS


class OpcodeTable:
    """
    Represents the Opcode Table (OPTAB) for the SIC machine.
    It stores a mapping of mnemonic names to their machine code values.
    """

    def __init__(self):
        """
        Initializes the OPTAB with all the standard SIC instructions
        (taken from the shared table in ``cpusim.isa.sic.opcodes``).
        """
        self._opcodes = {
            spec.mnemonic: spec.opcode for spec in INSTRUCTIONS if not spec.xe_only
        }

    def get_opcode(self, mnemonic: str) -> int:
        """
        Looks up the machine code for a given mnemonic.

        Args:
            mnemonic: The instruction mnemonic (e.g., "LDA").

        Returns:
            The integer opcode.

        Raises:
            KeyError: If the mnemonic does not exist in the table.
        """
        return self._opcodes[mnemonic.upper()]

    def size(self, mnemonic: str) -> int:
        """Bytes the instruction occupies (every SIC instruction is 3 bytes)."""
        return 3

    def is_mnemonic(self, mnemonic: str) -> bool:
        """
        Checks if a mnemonic exists in the OPTAB.

        Args:
            mnemonic: The mnemonic to check.

        Returns:
            True if the mnemonic is valid, False otherwise.
        """
        return mnemonic.upper() in self._opcodes
