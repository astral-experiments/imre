# Compare native TOML with tomllib and CPython's maintained TOML 1.1 parser.

#--- tomllib_schema
import tomllib
def read(s: str) -> dict[str, bytes]:
    return tomllib.loads(s)  # error: tomllib requires dict[str, T] tables with str, bool, int, float, list or nested table values
print(read(""))

#--- tomllib_text_stream
import tomllib
from io import StringIO
x: dict[str, int] = tomllib.load(StringIO("x=1"))  # error: expected typing.BinaryIO, got io.StringIO

#--- tomllib_delete_row_key
import tomllib
def run(text: str) -> None:
    for row in tomllib.loads(text).get("items", []):
        del row["name"]  # error: deletion requires a dictionary subscript
run("[[items]]\nname = 'old'")

#--- unknown_intrinsic
from imre.toml import loads  # error: unsupported sealed standard-library export imre.toml.loads

#--- encoding_unavailable
from imre.toml import encode  # error: unsupported sealed standard-library export imre.toml.encode

#--- missing_schema
from imre.toml import decode
decode("value=1")  # error: decode expects text and one record, list, or dictionary schema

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

#--- computed_constructor
from imre.toml import decode
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value + 1  # error: JSON constructors may only copy matching fields or replace a missing optional list with []
decode("value=1", Item)
