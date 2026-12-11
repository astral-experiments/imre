def receiver(text: str) -> str:
    print("receiver")
    return text


def visit(text: str, stop: int) -> None:
    for byte in receiver(text).encode():
        text = "rebound"
        if byte == stop:
            break
        print(byte)
    else:
        print("exhausted")


visit("", 0)
visit("a\x00é雪🙂", 300)
visit("é雪", 169)


def visit_scalars(text: str) -> None:
    for char in text:
        print(ord(char))


# Put each width boundary at the end of the UTF-8 buffer, including NUL.
visit_scalars("")
for last in ["\0", "\x7f", "\x80", "\u07ff", "\u0800", "\ud7ff", "\ue000",
             "\uffff", "\U00010000", "\U0010ffff"]:
    visit_scalars(last)
    visit_scalars("é雪🙂" + last)
