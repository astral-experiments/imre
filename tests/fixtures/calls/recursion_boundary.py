def arity(*parts: str) -> int:
    return len(parts)


def descend(mode: str, fields: tuple[str, ...]) -> str:
    try:
        return descend(mode, fields)
    except RecursionError:
        # A direct join still fits. Calling arity or stepping even an empty
        # generator here would need another Python frame.
        try:
            if mode == "strings":
                return "+".join(x for x in fields)
            if mode == "decimal":
                return "+".join(str(byte) for byte in b"AB")
            if mode == "one":
                return str(arity(mode))
            if mode == "two":
                return str(arity(mode, mode))
            return "+".join(fields)
        except RecursionError:
            return "no frame available"


for mode in ["direct", "strings", "decimal", "one", "two"]:
    print(mode, descend(mode, ()), descend(mode, ("x", "y")))
