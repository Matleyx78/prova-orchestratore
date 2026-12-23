"""Normalize absolute Unix-style paths without accessing the filesystem."""


def normalizza(percorso: str) -> str:
    """Simplify separators and dot components, keeping parents within root.

    Preserve all other names verbatim. Raise ValueError for relative paths.
    """
    if not percorso.startswith("/"):
        raise ValueError("The path must be absolute")

    components = []
    for component in percorso.split("/"):
        if component in ("", "."):
            continue
        if component == "..":
            if components:
                components.pop()
        else:
            components.append(component)
    return "/" + "/".join(components)
