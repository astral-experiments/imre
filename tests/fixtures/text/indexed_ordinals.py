def visit(text: str, skip: int, stop: int) -> tuple[int, int]:
    score = 0
    index = 41
    for index in range(0, len(text), 1):
        score += ord(text[index])
        if index == skip:
            continue
        score += ord(text[index]) + index
        if index == stop:
            break
    else:
        score -= 19
    return score, index


def replace_source(text: str, replacement: str) -> int:
    score = 0
    for i in range(len(text)):
        score += ord(text[i])
        text = replacement
    return score


def replace_index(text: str) -> int:
    score = 0
    for i in range(0, len(text)):
        score += ord(text[i])
        i = 0
        score += ord(text[i])
    return score


for text in ["", "a", "é界🦊0"]:
    for end in [-1, 2]:
        print(visit(text, 1, end))
    print(replace_source(text, "x" * len(text)))
    print(replace_index(text))


def long_indices(text: str, other: str) -> None:
    score = 0
    for i in range(len(text)):
        forward = text[i]
        alternate = other[(i * 97) % len(other)]
        reverse = text[-1 - i]
        score += (i + 1) * (ord(forward) + 3 * ord(alternate) + 7 * ord(reverse))
    print(len(text), len(other), score)
    saved = text
    for suffix in ["界", "🙂", "aé"]:
        text += suffix
        print(len(saved), saved[-1], len(text), text[-1], text[-len(text)])
    for invalid in [len(text), -len(text) - 1]:
        try:
            print(text[invalid])
        except IndexError as error:
            print(str(error))


# Equal UTF-8 byte lengths, different character counts and boundaries.
long_indices("é🦊a中e\u0301" * 1025, "界中🙂界" * 1025)
