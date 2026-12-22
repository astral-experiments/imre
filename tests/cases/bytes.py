# Compare immutable bytes and binary file effects with CPython.

#--- uncaught_decode
#: raises UnicodeDecodeError
print("before")
print(b"\xff".decode())

#--- uncaught_index
#: raises IndexError
print(b""[0])

#--- uncaught_constructor
#: raises ValueError
print(bytes([1, 256]))

#--- uncaught_count
#: raises ValueError
print(bytes(-1))

#--- uncaught_overflow
#: raises OverflowError
print(bytes(9223372036854775808))

#--- uncaught_slice
#: raises ValueError
print(b"owned"[::0])

#--- uncaught_repeat
#: raises OverflowError
print(b"ab" * 9223372036854775807)

#--- uncaught_file
#: raises ValueError
with open("saved.bin", "wb") as stream:
    stream.write(b"saved\0\xff")
    raise ValueError("body")

#--- exclusive_exists
#: raises FileExistsError
with open("exists.bin", "xb") as stream:
    stream.write(b"saved")
with open("exists.bin", "xb"):
    print("unreachable")

#--- gzip_nonbytes
import gzip
gzip.compress("text")  # error: native gzip compression and decompression require bytes and default options

#--- gzip_clock
import gzip
gzip.compress(b"data", mtime=None)  # error: native gzip compression and decompression require bytes and default options

#--- struct_dynamic_format
import struct
def f(fmt: str) -> bytes:
    return struct.pack(fmt, 1)  # error: native struct requires a literal format string
print(f("<i"))

#--- struct_unknown_code
import struct
struct.calcsize("P")  # error: unsupported native struct format code 'P'

#--- struct_wrong_type
import struct
struct.pack("h", b"x")  # error: native struct.pack requires int here

#--- struct_wrong_count
import struct
struct.pack("<II", 1)  # error: struct.pack expected 2 values after the format

#--- struct_too_many_fields
import struct
struct.Struct("257c")  # error: native struct layout exceeds 256 fields

#--- struct_huge_count
import struct
struct.calcsize("999999999999999999x")  # error: native struct repeat count exceeds 64 MiB

#--- blake2_float_size
from hashlib import blake2s
blake2s(digest_size=1.5)  # error: BLAKE2 parameter conversion requires native object dispatch

#--- blake2_key_type
from hashlib import blake2b
blake2b(key="text")  # error: BLAKE2 parameter conversion requires native object dispatch

#--- sha256_blake2_option
from hashlib import new
new("sha256", node_offset=1)  # error: BLAKE2 parameter conversion requires native object dispatch

#--- bytes_unicode_literal
#: error main.py: bytes can only contain ASCII literal characters at byte range 10..12
value = b"é"

#--- bytes_mixed_literal
#: error main.py: Bytes literal cannot be mixed with non-bytes literals at byte range 8..16
value = b"a" "b"

#--- bytes_string_annotation
value: bytes = "wrong"  # error: expected bytes, got str

#--- bytes_bool_count
print(bytes(True))  # error: bytes expects an int, bytes, bytearray, integer list, or integer tuple

#--- bytes_bool_element
print(bytes([True]))  # error: expected int, got bool

#--- from_bytes_order
def read(order: str) -> int:
    return int.from_bytes(b"ab", order)  # error: int.from_bytes byte order must be literal 'big' or 'little'

#--- bytes_string_constructor
print(bytes("text"))  # error: bytes expects an int, bytes, bytearray, integer list, or integer tuple

#--- bytes_tuple_noninteger
print(bytes((1, "two")))  # error: bytes expects an int, bytes, bytearray, integer list, or integer tuple

#--- bytes_keywords
print(bytes(source=3))  # error: keyword arguments are unsupported for this builtin

#--- bytes_mixed_add
print(b"a" + "b")  # error: arithmetic requires int or float operands

#--- split_text_separator
b"a".split("b")  # error: expected bytes, got str

#--- split_wrong_limit
b"a".split(b"b", 1.5)  # error: expected int, got float

#--- split_duplicate_separator
b"a".split(b"b", sep=None)  # error: multiple values for argument "sep"

#--- bytes_mixed_compare
print(b"a" < "b")  # error: expected bytes, got str

#--- bytes_bool_index
print(b"a"[True])  # error: expected int, got bool

#--- bytes_bool_slice
print(b"a"[::True])  # error: expected int, got bool

#--- bytes_optional_index
def bad(index: int | None) -> int:
    return b"a"[index]  # error: expected int, got int | None

#--- bytes_assignment
value = b"abc"
value[0] = 1  # error: indexed assignment requires a mutable typed list or dictionary

#--- bytes_deletion
value = b"abc"
del value[0]  # error: deletion requires a dictionary subscript

#--- bytes_slice_assignment
value = b"abc"
value[:] = b"x"  # error: indexed assignment requires a mutable typed list or dictionary

#--- bytes_contains_memoryview
print(memoryview(b"a") in b"abc")  # error: bytes membership requires a concrete bytes or integer needle

#--- bytes_contains_array
from array import array
print(array("B", [97]) in b"abc")  # error: a module is not callable

#--- bytes_contains_user_index
class Index:
    def __index__(self) -> int:
        return 97
print(Index() in b"abc")  # error: bytes membership requires a concrete bytes or integer needle

#--- shadowed_fromhex
def convert(bytes: int) -> int:
    return bytes.fromhex("41")  # error: fromhex has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
print(convert(1))

#--- decode_errors
print(b"x".decode(errors="replace"))  # error: keyword arguments are unsupported for this builtin

#--- bytes_iterator_escape
value = iter(b"abc")  # error: iter requires a supported iterator

#--- bytes_default_wrong_type
def bad(value: bytes = "x") -> bytes:  # error: default requires exact type bytes, got str
    return value

#--- binary_text_write
with open("out", "wb") as stream:
    stream.write("wrong")  # error: expected bytes, got str

#--- text_bytes_write
with open("out", "w", encoding="utf-8") as stream:
    stream.write(b"wrong")  # error: expected str, got bytes

#--- binary_annotation
from typing import BinaryIO
value: BinaryIO = open("out", "w", encoding="utf-8")  # error: expected typing.BinaryIO, got typing.TextIO

#--- binary_encoding
value = open("out", "wb", encoding="utf-8")  # error: keyword arguments are unsupported for this builtin

#--- binary_bool_size
with open("input", "rb") as stream:
    stream.read(True)  # error: expected int, got bool

#--- binary_seek_text_offset
with open("input", "rb") as stream:
    stream.seek("start")  # error: expected int, got str

#--- binary_closed_write
with open("out", "wb") as stream:
    stream.closed = False  # error: field access requires a fixed class instance
