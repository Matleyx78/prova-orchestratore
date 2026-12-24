"""Evaluation of integer expressions in reverse Polish notation."""

import operator
import re
from decimal import Decimal


_INTEGER = re.compile(r"-?[0-9]+")
_OPERATORS = {"+": operator.add, "-": operator.sub, "*": operator.mul}


def valuta_rpn(espressione: str) -> int:
    """Evaluate a space-separated expression with integer operands.

    Raise ValueError for invalid tokens or an invalid number of operands.
    """
    stack: list[int] = []
    for token in espressione.split(" "):
        if not token:
            continue

        if _INTEGER.fullmatch(token):
            # Decimal parses long integer tokens exactly without the int string limit.
            stack.append(int(Decimal(token)))
            continue

        operation = _OPERATORS.get(token)
        if operation is None:
            raise ValueError(f"Invalid token: {token!r}")
        if len(stack) < 2:
            raise ValueError(f"Operator {token!r} requires two operands")

        right = stack.pop()
        left = stack.pop()
        stack.append(operation(left, right))

    if len(stack) != 1:
        raise ValueError("Expression must produce exactly one value")
    return stack[0]
