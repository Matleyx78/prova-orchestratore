"""Flatten nested lists and tuples without recursive calls."""


def flatten(x) -> list:
    """Return leaves in order, expanding only lists and tuples at any depth."""
    result = []
    stack = [iter((x,))]
    while stack:
        try:
            item = next(stack[-1])
        except StopIteration:
            stack.pop()
            continue
        if isinstance(item, (list, tuple)):
            stack.append(iter(item))
        else:
            result.append(item)
    return result
