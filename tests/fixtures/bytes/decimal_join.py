from typing import Callable


def format_with(str: Callable[[int], str], data: bytes):
    return "-".join(str(n) for n in data)


def square(n: int) -> str:
    print(n)
    return str(n * n)


print(format_with(square, b"\x09\x00\x63"))


def separator(data):
    data.append(99)
    return "🌻"


data = bytearray(b"\x00\x80\xff")
print(separator(data).join(str(n) for n in data[::-1]))
print(" ".join(str(n) for n in b""))
print(" ".join(str(n) for n in b"a"))
print("".join(str(n) for n in b"\x00\x09\x0a\x63\x64\xff"))
try:
    print(",".join(str(n) for n in data[::0]))
except ValueError as error:
    print(error)
