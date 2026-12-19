"""Small bit-manipulation helpers shared by every ISA."""


def mask(width: int) -> int:
    """Return a mask with the low ``width`` bits set."""
    return (1 << width) - 1


def to_signed(value: int, width: int) -> int:
    """Interpret the low ``width`` bits of ``value`` as a two's-complement integer."""
    value &= mask(width)
    sign_bit = 1 << (width - 1)
    return value - (1 << width) if value & sign_bit else value
