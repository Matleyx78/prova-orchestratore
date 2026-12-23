"""Check that round, square and curly brackets are balanced."""

_PAIRS = {")": "(", "]": "[", "}": "{"}
_OPENING = set(_PAIRS.values())


def bilanciate(s: str) -> bool:
    """Return True if every bracket in ``s`` is closed in the right order.

    Round ``()``, square ``[]`` and curly ``{}`` brackets are checked; all
    other characters are ignored. The empty string is balanced.
    """
    stack = []
    for character in s:
        if character in _OPENING:
            stack.append(character)
        elif character in _PAIRS:
            if not stack or stack.pop() != _PAIRS[character]:
                return False
    return not stack
