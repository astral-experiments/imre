import sys


def long_keys(width: int, rounds: int) -> int:
    prefix = "x" * (width - 1)
    keys = [prefix + str(i) for i in range(8)]
    counts = {key: 0 for key in keys}
    for _ in range(rounds):
        for key in keys:
            counts[key] += 1
    return sum(counts.values())


def frequency(size: int, rounds: int) -> int:
    words = ["word" + str(i % 101) for i in range(size)]
    counts: dict[str, int] = {}
    for _ in range(rounds):
        for word in words:
            counts[word] = counts.get(word, 0) + 1
    total = 0
    for count in counts.values():
        total += count * count
    return total


def frequency_unique(size: int, rounds: int) -> int:
    words = ["東京/" + str(i) for i in range(size)]
    counts: dict[str, int] = {}
    for step in range(rounds):
        delta = 1 + step % 7
        for word in words:
            counts[word] = counts.get(word, 0) + delta
    total = 0
    for count in counts.values():
        total += count * count
    return total


def churn(size: int, rounds: int) -> int:
    items = {i: i for i in range(size)}
    for i in range(4, size):
        del items[i]
    for i in range(rounds):
        items[i + 4] = items.pop(i) + 1
    return sum(items.values())


def indexed(size: int, rounds: int) -> int:
    text = "aé漢🙂" * (size // 4)
    total = 0
    for _ in range(rounds):
        for i in range(size):
            total += ord(text[i])
    return total


def indexed_len(size: int, rounds: int) -> int:
    text = "aé漢🙂" * (size // 4)
    total = 0
    for _ in range(rounds):
        for i in range(len(text)):
            total += ord(text[i])
    return total


def iterated(size: int, rounds: int) -> int:
    text = "aé漢🙂" * (size // 4)
    total = 0
    for _ in range(rounds):
        for char in text:
            total += ord(char)
    return total


def count_indexed(size: int, rounds: int) -> int:
    text = "xé漢🙂" * (size // 4)
    total = 0
    for _ in range(rounds):
        for i in range(len(text)):
            if text[i] == "x":
                total += 1
    return total


def count_iterated(size: int, rounds: int) -> int:
    text = "xé漢🙂" * (size // 4)
    total = 0
    for _ in range(rounds):
        for char in text:
            if char == "x":
                total += 1
    return total


def masked(seed: int, rounds: int) -> int:
    state = seed
    for _ in range(rounds):
        state = (state * 1664525 + 1013904223) & 0xFFFFFFFF
    return state


def masked_commuted(seed: int, rounds: int) -> int:
    state = seed
    for _ in range(rounds):
        state = 0xFFFFFFFF & (1013904223 + 1664525 * state)
    return state


def masked_xor(seed: int, rounds: int) -> int:
    state = seed
    for _ in range(rounds):
        state = ((state * (4 * state + 1) + 1) ^ 0x5A5A5A58) & 0xFFFFFFFFFFFF
    return state


name = sys.argv[1]
size = int(sys.argv[2])
rounds = int(sys.argv[3])
if name == "long_keys":
    print(long_keys(size, rounds))
elif name == "frequency":
    print(frequency(size, rounds))
elif name == "frequency_unique":
    print(frequency_unique(size, rounds))
elif name == "churn":
    print(churn(size, rounds))
elif name == "indexed":
    print(indexed(size, rounds))
elif name == "indexed_len":
    print(indexed_len(size, rounds))
elif name == "iterated":
    print(iterated(size, rounds))
elif name == "count_indexed":
    print(count_indexed(size, rounds))
elif name == "count_iterated":
    print(count_iterated(size, rounds))
elif name == "masked":
    print(masked(size, rounds))
elif name == "masked_commuted":
    print(masked_commuted(size, rounds))
elif name == "masked_xor":
    print(masked_xor(size, rounds))
elif name == "startup":
    print(0)
else:
    raise ValueError(name)
