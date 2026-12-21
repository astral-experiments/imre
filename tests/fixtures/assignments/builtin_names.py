from collections.abc import Callable


def byte_count(text: str) -> int:
    input = text.encode()
    return len(input)


min = byte_count


def report(text: str) -> None:
    print(min(text), hash(text[-1]), [ord(c) for c in text])


# This comprehension runs before the assignments. The one in report runs after.
print([ord(c) for c in "Bé"])
hash = byte_count
ord = len
report("Bé")


def measure(words: list[str], max: Callable[[list[int]], int]) -> int:
    len = byte_count

    def widths() -> list[int]:
        return list(map(len, words))

    return max(widths())


divmod = measure(["é", "abc"], lambda sizes: sum(sizes))
print(divmod)
