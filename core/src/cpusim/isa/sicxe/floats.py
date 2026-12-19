"""
SIC/XE 48-bit floating point: 1 sign bit, an 11-bit exponent (excess 1024)
and a 36-bit fraction with the binary point at its left, so the value is
``fraction / 2**36 * 2**(exponent - 1024)``. Normalized numbers have the
fraction's high bit set; zero is all zeros.
"""

import math

FRACTION_BITS = 36
BIAS = 1024
MAX_EXPONENT = (1 << 11) - 1


def decode(word: int) -> float:
    sign = -1.0 if word >> 47 & 1 else 1.0
    exponent = word >> FRACTION_BITS & MAX_EXPONENT
    fraction = word & ((1 << FRACTION_BITS) - 1)
    if fraction == 0:
        return 0.0
    return sign * math.ldexp(fraction, exponent - BIAS - FRACTION_BITS)


def encode(value: float) -> int:
    if value == 0 or math.isnan(value):
        return 0
    sign = 1 if value < 0 else 0
    mantissa, exponent = math.frexp(abs(value))  # abs(value) = mantissa * 2**exponent, 0.5 <= m < 1
    fraction = round(mantissa * (1 << FRACTION_BITS))
    if fraction >> FRACTION_BITS:  # rounding carried into a new bit
        fraction >>= 1
        exponent += 1
    biased = exponent + BIAS
    if biased <= 0:
        return 0  # underflow: flush to zero
    if biased > MAX_EXPONENT:
        biased, fraction = MAX_EXPONENT, (1 << FRACTION_BITS) - 1  # overflow: largest value
    return sign << 47 | biased << FRACTION_BITS | fraction
