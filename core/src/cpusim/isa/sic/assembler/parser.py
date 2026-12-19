class LineParser:
    """
    Parses a single line of SIC assembly source code into its constituent parts:
    (label, mnemonic, operand).

    Fields are separated by whitespace. A line that starts with whitespace has
    no label. Quoted text (``C'HELLO WORLD'``) is kept together, and anything
    after the operand is a comment.
    """

    def parse(self, line: str) -> tuple[str | None, str | None, str | None]:
        """
        Parses a line of assembly code.

        Args:
            line: A string containing a line of SIC source code.

        Returns:
            A tuple containing the label, mnemonic, and operand.
            If a component is not present, it will be None.
        """
        if not line or not line.strip() or line.strip().startswith("."):
            return None, None, None

        parts = self._split(line)
        has_label = not line[0].isspace()

        label = mnemonic = operand = None
        idx = 0
        if has_label:
            label = parts[idx]
            idx += 1
        if idx < len(parts):
            mnemonic = parts[idx]
            idx += 1
        if idx < len(parts):
            operand = parts[idx]
        return label, mnemonic, operand

    @staticmethod
    def _split(line: str) -> list[str]:
        """Split on whitespace, except inside single quotes."""
        parts: list[str] = []
        current: list[str] = []
        in_quote = False
        for ch in line.rstrip("\n"):
            if ch == "'":
                in_quote = not in_quote
            if ch.isspace() and not in_quote:
                if current:
                    parts.append("".join(current))
                    current = []
            else:
                current.append(ch)
        if current:
            parts.append("".join(current))
        return parts
