# Compare immutable tuple hashing, equality, and stable ordering with CPython.

#--- mutable_key
values: dict[tuple[list[int]], int] = {}  # error: dictionary keys must be int, str, bytes, Path, or immutable scalar tuples

#--- mutable_nested_key
values: set[tuple[int, tuple[dict[str, int]]]] = set()  # error: set elements must be int, str, bytes, Path, or immutable scalar tuples

#--- float_key
values: dict[tuple[float], int] = {}  # error: dictionary keys must be int, str, bytes, Path, or immutable scalar tuples

#--- record_key
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
values: dict[tuple[Item], int] = {}  # error: dictionary keys must be int, str, bytes, Path, or immutable scalar tuples

#--- nullable_order
values: list[tuple[int | None]] = [(None,), (1,)]
sorted(values)  # error: sorted keys require int, bool, str, bytes, POSIX paths, or fixed tuples of ordered scalar fields. Float fields are supported only in flat tuples

#--- nested_float_order
sorted([((1.0,),), ((2.0,),)])  # error: sorted keys require int, bool, str, bytes, POSIX paths, or fixed tuples of ordered scalar fields. Float fields are supported only in flat tuples

#--- mutable_order
sorted([([1],), ([2],)])  # error: sorted keys require int, bool, str, bytes, POSIX paths, or fixed tuples of ordered scalar fields. Float fields are supported only in flat tuples

#--- mixed_key_shape
values: dict[tuple[int, str], int] = {(1, "one"): 1}
values[("one", 1)] = 2  # error: expected int, got str

#--- tuple_mutation
value = (1, "one")
value[0] = 2  # error: indexed assignment requires a mutable typed list or dictionary

#--- list_compare_mutable
a = [([1],)]
print(a == a)  # error: container and optional value comparisons are unsupported

#--- list_compare_float
a = [(1.0,)]
print(a == a)  # error: container and optional value comparisons are unsupported

#--- list_compare_order
a = [(1,)]
print(a < a)  # error: unsupported comparison for these types

#--- typed_tuple_default_order
from typing import NamedTuple
class T(NamedTuple):
    a: str = ""
    b: int  # error: required NamedTuple field follows a default

#--- typed_tuple_mutable_default
#: error imre: 3:20: Imre: defaults must be int, float, bool, str, bytes, or None literals; numbers may have one sign
from typing import NamedTuple
class T(NamedTuple):
    a: list[int] = []

#--- typed_tuple_wrong_layout
from typing import NamedTuple
class T(NamedTuple):
    a: str
print(T(1))  # error: expected str, got int

#--- typed_tuple_recursive
from typing import NamedTuple
class T(NamedTuple):
    a: "T"  # error: NamedTuple fields require an already resolved layout

#--- runtime_type_alias
type T = tuple[int, int]  # error: type alias declaration has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
print(T.__value__)
