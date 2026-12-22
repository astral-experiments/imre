# Compare the explicit typed JSON boundary with its checked CPython implementation.

#--- non_string_get_key
import json
print(json.loads("{}").get(1))  # error: get() on a parsed table requires a string key

#--- asdict_mutable
from dataclasses import asdict, dataclass
@dataclass
class Row:
    items: list[int]
print(asdict(Row([1])))  # error: asdict requires scalar dataclass fields and no custom factory

#--- escaping_json_row
import json
from enum import StrEnum
from dataclasses import asdict, dataclass
class K(StrEnum):
    X = 'x'
@dataclass
class Item:
    n: int
def run() -> None:
    rows = {}
    alias = rows
    rows['a'] = {'item': asdict(Item(1)), 'k': K.X}
    print(json.dumps(rows), alias['a']['k'].name)  # error: json.dumps requires concrete builtin values
run()

#--- json_tuple_ordering
import json
sorted(json.loads("[]"), key=lambda row: (row["name"], 1))  # error: sorted keys require int, bool, str, bytes, POSIX paths, or fixed tuples of ordered scalar fields. Float fields are supported only in flat tuples

#--- json_ordering
import json
rows = json.loads("[]")
print(rows[0] < rows[1])  # error: comparisons of parsed values require == or != with another parsed value or a literal string

#--- unhashable_json_key
import json
row = json.loads("{}")
print(row[["field"]])  # error: document lookups require an integer, string or parsed key

#--- nested_json_item_mutation
import json
from typing import Any
rows: list[dict[str, Any]] = json.loads("{}").get("rows", [])  # error: expected list[dict[str, Any]], got TOML or JSON value
rows[0] = rows[1]

#--- mutate_json_rows
from typing import Any
def mutate(rows: list[dict[str, Any]], other: dict[str, Any]) -> None:
    rows[0] = other  # error: lists of read-only document object views cannot be mutated

#--- sort_json_alias
from typing import Any
def mutate(rows: list[dict[str, Any]]) -> None:
    rows.sort(key=lambda row: 1)  # error: lists of read-only document object views cannot be mutated
def pass_alias(rows: list[dict[str, Any]]) -> None:
    alias = rows
    mutate(alias)

#--- append_json_rows
from typing import Any
def mutate(rows: list[dict[str, Any]]) -> None:
    rows.append(rows[0])  # error: lists of read-only document object views cannot be mutated

#--- write_json_object
from typing import Any
def write(row: dict[str, Any]) -> None:
    row["field"] = 1  # error: cannot assign a field or item of a read-only document view. Construct a typed dict or list

#--- alias_updated_root
import json
def change() -> None:
    row = json.loads("{}")
    alias = row
    row["x"] = json.loads("[1]")[0]  # error: An updated JSON document may only receive field assignments and go directly to json.dump or json.dumps. Keep read-only inputs in separate variables
    print(json.dumps(row), json.dumps(alias))
change()

#--- read_updated_root
import json
def change() -> None:
    row = json.loads("{}")
    row["x"] = json.loads("[1]")[0]  # error: An updated JSON document may only receive field assignments and go directly to json.dump or json.dumps. Keep read-only inputs in separate variables
    print(json.dumps(row), json.dumps(row["x"]))
change()

#--- non_string_setdefault_key
import json
def change() -> None:
    doc = json.loads('{"part":{}}')
    doc["part"].setdefault(1, {})  # error: expected str, got int
change()

#--- detached_setdefault_alias
import json
def change() -> None:
    doc = json.loads('{"part":{}}')
    default = json.loads("{}")
    doc["part"].setdefault("saved", default)["x"] = 1  # error: cannot preserve aliases when storing a read-only document in mutable storage. Select a typed scalar or use a fresh parse
    print(json.dumps(default))
change()

#--- detached_null_map_alias
import json
def change() -> None:
    doc = json.loads('{"part":{}}')
    default: dict[str, None] = {"old": None}
    doc["part"].setdefault("saved", default)["new"] = None  # error: cannot preserve aliases when storing a typed dictionary in a mutable document. Use a fresh dictionary literal
    print(default)
change()

#--- setdefault_read_only_row
import json
from typing import Any
def change(row: dict[str, Any]) -> None:
    row.setdefault("key", {})["x"] = 1  # error: setdefault has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
change(json.loads("{}"))

#--- temporary_updated_root
import json
json.loads("{}")["x"] = json.loads("[1]")[0]  # error: JSON field updates require a local assigned once directly from json.load or json.loads

#--- unknown_intrinsic
from imre.json import loads  # error: unsupported sealed standard-library export imre.json.loads

#--- bytes_input
from imre.json import decode
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
item = decode(b"{}", Item)  # error: expected str, got bytes

#--- missing_schema
from imre.json import decode
item = decode("{}")  # error: decode expects text and one record, list, or dictionary schema

#--- extra_argument
from imre.json import decode
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
item = decode("{}", Item, False)  # error: decode expects text and one record, list, or dictionary schema

#--- keyword_schema
from imre.json import decode
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
item = decode("{}", schema=Item)  # error: keyword arguments are unsupported for this builtin

#--- instance_schema
from imre.json import decode
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
item = decode("{}", Item(1))  # error: JSON schemas require unshadowed static type expressions

#--- quoted_schema
from imre.json import decode
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
item = decode("{}", "Item")  # error: JSON schemas require unshadowed static type expressions

#--- shadowed_builtin_schema
from imre.json import decode  # error: a static binding uses a reserved builtin name
from typing import Union as list
items = decode("[1]", list[int])

#--- quoted_element_schema
from imre.json import decode
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
items = decode("[]", list["Item"])  # error: JSON schemas require unshadowed static type expressions

#--- quoted_key_schema
from imre.json import decode
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
items = decode("{}", dict["str", Item])  # error: JSON schemas require unshadowed static type expressions

#--- shadowed_typing_schema
from imre.json import decode
import typing as cls
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
    @classmethod
    def parse(cls, text: str) -> None:
        decode(text, list[cls.Union[int, None]])  # error: JSON schemas require unshadowed static type expressions

#--- scalar_schema
from imre.json import decode
item = decode("1", int)  # error: decode schema must be a fixed record, list, or string-key dictionary

#--- non_string_dictionary
from imre.json import decode
item = decode("{}", dict[int, int])  # error: JSON dictionaries require exact str keys

#--- bytes_list_schema
from imre.json import decode
item = decode("[]", list[bytes])  # error: JSON schemas require unshadowed static type expressions

#--- computed_constructor
from imre.json import decode
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value + 1  # error: JSON constructors may only copy matching fields or replace a missing optional list with []
item = decode("{}", Item)

#--- calling_constructor
from imre.json import decode
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = int(value)  # error: JSON constructors may only copy matching fields or replace a missing optional list with []
item = decode("{}", Item)

#--- renamed_parameter
from imre.json import decode
class Item:
    value: int
    def __init__(self, argument: int) -> None:  # error: JSON record parameters must match every declared field exactly
        self.value = argument
item = decode("{}", Item)

#--- extra_parameter
from imre.json import decode
class Item:
    value: int
    def __init__(self, value: int, extra: int) -> None:  # error: JSON record parameters must match every declared field exactly
        self.value = value
item = decode("{}", Item)

#--- missing_parameter
from imre.json import decode
class Item:
    value: int
    def __init__(self) -> None:  # error: JSON record parameters must match every declared field exactly
        self.value = 1
item = decode("{}", Item)

#--- unpacked_fields
from imre.json import decode
class Item:
    left: int
    right: int
    def __init__(self, left: int, right: int) -> None:
        self.left, self.right = left, right  # error: JSON constructors require individual self.field assignments
item = decode("{}", Item)

#--- nonempty_list_default
from imre.json import decode
class Item:
    values: list[int]
    def __init__(self, values: list[int] | None = None) -> None:
        self.values = [1] if values is None else values  # error: JSON constructors may only copy matching fields or replace a missing optional list with []
item = decode("{}", Item)

#--- truthiness_list_default
from imre.json import decode
class Item:
    values: list[int]
    def __init__(self, values: list[int] | None = None) -> None:
        self.values = values or []  # error: JSON constructors may only copy matching fields or replace a missing optional list with []
item = decode("{}", Item)

#--- infinite_default
from imre.json import decode
class Item:
    value: float
    def __init__(self, value: float = 1e999) -> None:
        self.value = value  # error: JSON defaults require finite scalar literals
item = decode("{}", Item)

#--- nested_computed_constructor
from imre.json import decode
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value + 1  # error: JSON constructors may only copy matching fields or replace a missing optional list with []
class Outer:
    items: list[Item]
    def __init__(self, items: list[Item] | None = None) -> None:
        self.items = [] if items is None else items
outer = decode("{}", Outer)

#--- bytes_field
from imre.json import decode
class Item:
    value: bytes  # error: JSON values require int, float, bool, str, None, optional, list, dict[str, T], or fixed record types
    def __init__(self, value: bytes) -> None:
        self.value = value
item = decode("{}", Item)

#--- tuple_field
from imre.json import decode
class Item:
    value: tuple[int, str]  # error: JSON values require int, float, bool, str, None, optional, list, dict[str, T], or fixed record types
    def __init__(self, value: tuple[int, str]) -> None:
        self.value = value
item = decode("{}", Item)

#--- set_field
from imre.json import decode
class Item:
    value: set[int]  # error: JSON values require int, float, bool, str, None, optional, list, dict[str, T], or fixed record types
    def __init__(self, value: set[int]) -> None:
        self.value = value
item = decode("{}", Item)

#--- nested_bytes_field
from imre.json import decode
class Item:
    value: list[bytes]  # error: JSON values require int, float, bool, str, None, optional, list, dict[str, T], or fixed record types
    def __init__(self, value: list[bytes]) -> None:
        self.value = value
item = decode("{}", Item)

#--- encode_bytes
from imre.json import encode
encode(b"bytes")  # error: JSON values require int, float, bool, str, None, optional, list, dict[str, T], or fixed record types

#--- encode_tuple
from imre.json import encode
encode((1, "one"))  # error: JSON values require int, float, bool, str, None, optional, list, dict[str, T], or fixed record types

#--- encode_set
from imre.json import encode
encode({1, 2})  # error: JSON values require int, float, bool, str, None, optional, list, dict[str, T], or fixed record types

#--- encode_integer_keys
from imre.json import encode
encode({1: "one"})  # error: JSON dictionaries require exact str keys

#--- encode_indent_type
from imre.json import encode
encode(1, indent=1.0)  # error: expected int, got float

#--- encode_ascii_type
from imre.json import encode
encode(1, ensure_ascii=1)  # error: expected bool, got int

#--- encode_positional_indent
from imre.json import encode
encode(1, 2)  # error: JSON encoding requires one positional value

#--- encode_unknown_keyword
from imre.json import encode
encode(1, sort_keys=True)  # error: unsupported or repeated JSON encoding option

#--- encode_missing_value
from imre.json import encode
encode()  # error: JSON encoding requires one positional value

#--- intrinsic_shadow
from imre.json import decode  # error: standard-library shadowing is unsupported: "imre.json"
#+++ imre/__init__.py

#+++ imre/json.py
def decode(text: str, schema: int) -> int:
    return schema

#--- schema_namespace_shadow
from imre.json import decode
import models as cls
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
    @classmethod
    def parse(cls, text: str) -> cls.Item:
        return decode(text, cls.Item)  # error: JSON schemas require unshadowed static type expressions
#+++ models.py
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
