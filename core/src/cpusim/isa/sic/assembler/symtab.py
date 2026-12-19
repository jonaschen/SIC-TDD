class SymbolTable:
    """
    Represents the Symbol Table (SYMTAB) for the SIC assembler.
    It stores a mapping of label names to their memory addresses.
    """

    def __init__(self):
        """
        Initializes an empty SYMTAB.
        """
        self._symbols = {}
        self._absolute: set[str] = set()  # symbols defined by EQU as constants

    def add_symbol(self, label: str, address: int, absolute: bool = False):
        """
        Adds a new symbol and its address to the table.

        Args:
            label: The symbol's name.
            address: The symbol's memory address.

        Raises:
            ValueError: If the symbol already exists in the table.
        """
        label_upper = label.upper()
        if label_upper in self._symbols:
            raise ValueError(f"Duplicate symbol found: {label}")
        self._symbols[label_upper] = address
        if absolute:
            self._absolute.add(label_upper)

    def is_absolute(self, label: str) -> bool:
        """True for a constant (``MAXLEN EQU 4096``), False for an address."""
        return label.upper() in self._absolute

    def has_symbol(self, label: str) -> bool:
        """
        Checks if a symbol exists in the table.

        Args:
            label: The symbol to check.

        Returns:
            True if the symbol exists, False otherwise.
        """
        return label.upper() in self._symbols

    def get_address(self, label: str) -> int:
        """
        Retrieves the address of a given symbol.

        Args:
            label: The symbol whose address is to be retrieved.

        Returns:
            The integer address of the symbol.

        Raises:
            KeyError: If the symbol does not exist.
        """
        return self._symbols[label.upper()]

    def as_dict(self) -> dict[str, int]:
        """A copy of the table, in definition order."""
        return dict(self._symbols)
