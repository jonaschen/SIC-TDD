"""
Assembler expressions (Beck §2.3.3): terms are decimal constants, symbols and
``*`` (the current LOCCTR), joined by ``+ - * /`` and parentheses.

Every value is either *absolute* (a constant) or *relative* (an address, which
moves when the program is relocated). A relative value may only be added to or
subtracted from absolute ones, and the difference of two addresses is absolute:
``BUFEND-BUFFER`` is a length, ``BUFFER+3`` an address, ``BUFFER+BUFEND`` an error.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .symtab import SymbolTable

_TOKEN = re.compile(r"\s*(?:(\d+)|([A-Za-z][A-Za-z0-9_]*)|([-+*/()]))")


class ExpressionError(ValueError):
    pass


@dataclass(frozen=True)
class Value:
    value: int
    relative: int = 0  # how many addresses it counts: 0 = absolute, 1 = relative

    @property
    def is_address(self) -> bool:
        return self.relative == 1


def is_expression(text: str) -> bool:
    """Whether ``text`` should be read as an expression (not a quoted constant or literal)."""
    return bool(text) and text[0] not in "=#@'" and "'" not in text


def evaluate(text: str, symtab: SymbolTable, locctr: int) -> Value:
    """
    Evaluate ``text``. Raises ``ExpressionError`` for bad syntax, undefined
    symbols or an invalid mix of addresses.
    """
    tokens = _tokenize(text)
    parser = _Parser(tokens, symtab, locctr, text)
    result = parser.expression()
    if parser.pos != len(tokens):
        raise ExpressionError(f"Invalid expression: {text}")
    if result.relative not in (0, 1):
        raise ExpressionError(f"Expression {text} is neither absolute nor a single address")
    return result


def _tokenize(text: str) -> list[str]:
    tokens, pos = [], 0
    text = text.rstrip()
    while pos < len(text):
        match = _TOKEN.match(text, pos)
        if not match or match.end() == pos:
            raise ExpressionError(f"Invalid expression: {text}")
        tokens.append(next(group for group in match.groups() if group is not None))
        pos = match.end()
    if not tokens:
        raise ExpressionError("Missing operand")
    return tokens


class _Parser:
    def __init__(self, tokens: list[str], symtab: SymbolTable, locctr: int, text: str):
        self.tokens, self.symtab, self.locctr, self.text = tokens, symtab, locctr, text
        self.pos = 0

    def peek(self) -> str | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def take(self) -> str:
        token = self.peek()
        if token is None:
            raise ExpressionError(f"Incomplete expression: {self.text}")
        self.pos += 1
        return token

    def expression(self) -> Value:
        result = self.product()
        while self.peek() in ("+", "-"):
            sign = 1 if self.take() == "+" else -1
            right = self.product()
            result = Value(
                result.value + sign * right.value, result.relative + sign * right.relative
            )
        return result

    def product(self) -> Value:
        result = self.term()
        while self.peek() in ("*", "/"):
            op = self.take()
            right = self.term()
            if result.relative or right.relative:
                raise ExpressionError(f"Cannot multiply or divide an address: {self.text}")
            if op == "/" and right.value == 0:
                raise ExpressionError(f"Division by zero: {self.text}")
            if op == "*":
                result = Value(result.value * right.value)
            else:
                result = Value(int(result.value / right.value))
        return result

    def term(self) -> Value:
        token = self.take()
        if token == "-":
            inner = self.term()
            return Value(-inner.value, -inner.relative)
        if token == "(":
            inner = self.expression()
            if self.take() != ")":
                raise ExpressionError(f"Missing ')': {self.text}")
            return inner
        if token == "*":
            return Value(self.locctr, 1)
        if token.isdigit():
            return Value(int(token))
        if token[0].isalpha():
            if not self.symtab.has_symbol(token):
                raise ExpressionError(f"Undefined symbol: {token}")
            return Value(self.symtab.get_address(token), 0 if self.symtab.is_absolute(token) else 1)
        raise ExpressionError(f"Invalid expression: {self.text}")
