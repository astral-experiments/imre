# Compare native TOML with tomllib and CPython's maintained TOML 1.1 parser.

#--- tomllib_callback
import tomllib
tomllib.loads("v=1.5", parse_float=str)  # error: keyword arguments are unsupported for this builtin

#--- tomllib_schema
import tomllib
def read(s: str) -> dict[str, bytes]:
    return tomllib.loads(s)  # error: tomllib requires dict[str, T] tables with str, bool, int, float, list or nested table values
print(read(""))

#--- tomllib_text_stream
import tomllib
from io import StringIO
x: dict[str, int] = tomllib.load(StringIO("x=1"))  # error: expected typing.BinaryIO, got io.StringIO

#--- tomllib_write_row
import tomllib
def run(text: str) -> None:
    for row in tomllib.loads(text).get("items", []):
        row["name"] = "new"  # error: cannot assign a field or item of a read-only document view. Construct a typed dict or list
run("[[items]]")

#--- tomllib_delete_row_key
import tomllib
def run(text: str) -> None:
    for row in tomllib.loads(text).get("items", []):
        del row["name"]  # error: deletion requires a dictionary subscript
run("[[items]]\nname = 'old'")

#--- tomllib_write_document
import tomllib
def run(text: str) -> None:
    doc = tomllib.loads(text)
    for row in doc.get("items", []):
        doc["item"] = row  # error: cannot assign a field or item of a read-only document view. Construct a typed dict or list
run("[[items]]")

#--- unknown_intrinsic
from imre.toml import loads  # error: unsupported sealed standard-library export imre.toml.loads

#--- encoding_unavailable
from imre.toml import encode  # error: unsupported sealed standard-library export imre.toml.encode

#--- bytes_input
from imre.toml import decode
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
decode(b"value=1", Item)  # error: expected str, got bytes

#--- missing_schema
from imre.toml import decode
decode("value=1")  # error: decode expects text and one record, list, or dictionary schema

#--- extra_argument
from imre.toml import decode
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
decode("value=1", Item, False)  # error: decode expects text and one record, list, or dictionary schema

#--- keyword_schema
from imre.toml import decode
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
decode("value=1", schema=Item)  # error: keyword arguments are unsupported for this builtin

#--- instance_schema
from imre.toml import decode
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
decode("value=1", Item(1))  # error: TOML schemas require unshadowed static type expressions

#--- quoted_schema
from imre.toml import decode
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
decode("value=1", "Item")  # error: TOML schemas require unshadowed static type expressions

#--- scalar_schema
from imre.toml import decode
decode("value=1", int)  # error: decode schema must be a fixed record, list, or string-key dictionary

#--- list_root
from imre.toml import decode
decode("value=[1]", list[int])  # error: TOML decode schema must be a fixed record or string-key dictionary

#--- non_string_keys
from imre.toml import decode
decode("value=1", dict[int, int])  # error: TOML dictionaries require exact str keys

#--- quoted_key_schema
from imre.toml import decode
decode("value=1", dict["str", int])  # error: TOML schemas require unshadowed static type expressions

#--- quoted_element_schema
from imre.toml import decode
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
decode("value=1", dict[str, "Item"])  # error: TOML schemas require unshadowed static type expressions

#--- computed_constructor
from imre.toml import decode
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value + 1  # error: JSON constructors may only copy matching fields or replace a missing optional list with []
decode("value=1", Item)

#--- renamed_parameter
from imre.toml import decode
class Item:
    value: int
    def __init__(self, argument: int) -> None:  # error: JSON record parameters must match every declared field exactly
        self.value = argument
decode("value=1", Item)

#--- nonempty_default
from imre.toml import decode
class Item:
    values: list[int]
    def __init__(self, values: list[int] | None = None) -> None:
        self.values = [1] if values is None else values  # error: JSON constructors may only copy matching fields or replace a missing optional list with []
decode("", Item)

#--- dynamic_schema
from imre.toml import decode
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
def parse(Item: int) -> None:  # error: rebinding a builtin, definition, or imported module is unsupported
    decode("value=1", Item)

#--- bytes_field
from imre.toml import decode
class Item:
    value: bytes  # error: JSON values require int, float, bool, str, None, optional, list, dict[str, T], or fixed record types
    def __init__(self, value: bytes) -> None:
        self.value = value
decode("value=1", Item)

#--- tuple_field
from imre.toml import decode
class Item:
    value: tuple[int, str]  # error: JSON values require int, float, bool, str, None, optional, list, dict[str, T], or fixed record types
    def __init__(self, value: tuple[int, str]) -> None:
        self.value = value
decode("value=1", Item)

#--- set_field
from imre.toml import decode
class Item:
    value: set[int]  # error: JSON values require int, float, bool, str, None, optional, list, dict[str, T], or fixed record types
    def __init__(self, value: set[int]) -> None:
        self.value = value
decode("value=1", Item)

#--- union_field
from imre.toml import decode
class Item:
    value: int | str  # error: finite unions support str | bytes and nullable exact types
    def __init__(self, value: int | str) -> None:
        self.value = value
decode("value=1", Item)

#--- nested_bytes_field
from imre.toml import decode
class Item:
    value: list[bytes]  # error: JSON values require int, float, bool, str, None, optional, list, dict[str, T], or fixed record types
    def __init__(self, value: list[bytes]) -> None:
        self.value = value
decode("value=1", Item)

#--- intrinsic_shadow
from imre.toml import decode  # error: standard-library shadowing is unsupported: "imre.toml"
#+++ imre/__init__.py

#+++ imre/toml.py
def decode(text: str, schema: int) -> int:
    return schema
