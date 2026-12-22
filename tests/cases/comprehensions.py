# Compare eager typed comprehensions with CPython, including failure cleanup.

#--- outer_iterable
#: raises ValueError
def fail() -> list[int]:
    print("outer")
    raise ValueError("stop")
values = [value for value in fail()]

#--- inner_iterable
#: raises ValueError
print("before")
values = [inner for outer in range(1) for inner in range(0, 2, 0) if False]

#--- filter_bounds
#: raises IndexError
print("before")
flags = [True]
values = [value for value in range(3) if flags[value]]

#--- element_division
#: raises ZeroDivisionError
def element(value: int) -> int:
    print(value)
    return 10 // (2 - value)
values = [element(value) for value in range(4)]

#--- dictionary_value
#: raises ValueError
def key(value: int) -> str:
    print(value)
    return "owned key " + str(value)
def item(value: int) -> list[int]:
    print(value + 10)
    if value == 2:
        raise ValueError("value failed")
    return [value]
values = {key(value): item(value) for value in range(4)}

#--- nested_filter
#: raises ValueError
def condition(value: int) -> bool:
    print(value)
    if value == 2:
        raise ValueError("filter failed")
    return True
values = [[inner for inner in range(4) if condition(inner)] for outer in range(2)]

#--- direct_helper_recursion
#: compiles
def recursive(value: int) -> list[int]:
    return [recursive(value)[0] for item in range(0)]
recursive(1)

#--- nested_helper_recursion
#: compiles
def first(value: int) -> list[list[int]]:
    return [[second(value) for inner in range(0)] for outer in range(0)]
def second(value: int) -> int:
    return first(value)[0][0]
first(1)

#--- method_helper_recursion
#: compiles
class Item:
    def __init__(self) -> None:
        pass
    def values(self) -> list[int]:
        return [self.values()[0] for index in range(0)]
Item().values()

#--- unused_imported_helper_recursion
#: compiles
import helper
print(1)
#+++ helper.py
def recursive(value: int) -> list[int]:
    return [recursive(value)[0] for item in range(0)]

#--- inactive_helper_recursion
#: compiles
import helper
print(1)
#+++ helper.py
def first(value: int) -> list[int]:
    return [second(value) for item in range(0)]
def second(value: int) -> int:
    return first(value)[0]
if __name__ == '__main__':
    values = [first(index) for index in range(0)]

#--- callee_changes_between_iterations
def custom(text: str) -> int:
    return -7

for word in ["a", "b"]:
    print([len(text) for text in [word]])  # error: cannot determine which binding of 'len' this read uses
    len = custom

#--- continue_rebinds_callee_in_finally
for word in ["a", "b"]:
    try:
        print([ord(char) for char in word])  # error: cannot determine which binding of 'ord' this read uses
        continue
    finally:
        ord = len

#--- heterogeneous_source
values = [value for value in [1, "wrong"]]  # error: this operation needs a fixed type. Use separate variables for different types

#--- readonly_sequence_method
from collections.abc import Sequence
def mutate(xs: Sequence[int]) -> None:
    xs.append(2)  # ty: ignore[unresolved-attribute]  # error: a Sequence parameter supports iteration, map(str, ...), len, and read-only indexing

#--- readonly_sequence_alias
from typing import Sequence
def leak(xs: Sequence[int]) -> None:
    alias = xs  # error: a Sequence parameter supports iteration, map(str, ...), len, and read-only indexing
    alias[0] = 1

#--- wrong_tuple_sequence_element
from typing import Sequence
def read(xs: Sequence[int]) -> int:
    return xs[0]
print(read(('s',)))  # error: expected list[int], got tuple[str]

#--- tuple_only_shadowed_len
from typing import Callable, Sequence
def read(xs: Sequence[int], len: Callable[[tuple[int, ...]], int]) -> int:
    return len(xs)  # error: a Sequence parameter supports iteration, map(str, ...), len, and read-only indexing
def first(xs: tuple[int, ...]) -> int:
    return xs[0]
print(read((1, 2), first))

#--- empty_sequence_default_slice
from typing import Sequence
def observe(xs: Sequence[int] = ()) -> str:
    return repr(xs[:])  # error: a Sequence parameter with an empty tuple default supports iteration, map(str, ...), and len

#--- empty_sequence_default_index
from typing import Sequence
def observe(xs: Sequence[int] = ()) -> int:
    return xs[0]  # error: a Sequence parameter with an empty tuple default supports iteration, map(str, ...), and len

#--- sequence_element_contract
from typing import Sequence
def count(xs: Sequence[int]) -> int:
    return len(xs)
print(count(['s']))  # error: expected int, got str

#--- generator_expression
values = (value for value in range(3))  # error: consume this generator expression directly or assign a fresh function local used only by the next generator, for loop, sum, any, or all

#--- async_comprehension
async def collect(values: list[int]) -> list[int]:
    return [value async for value in values]  # error: asynchronous iteration requires a suspended frame

#--- bool_as_integer
values: list[int] = [True for value in range(3)]  # error: expected int, got bool

#--- wrong_context
values: list[str] = [value for value in range(3)]  # error: expected str, got int

#--- wrong_nested_context
values: list[list[str]] = [[value] for value in range(3)]  # error: expected str, got int

#--- wrong_empty_element
values: list[int] = [{} for value in range(0)]  # error: expected int, got dict[int, int]

#--- annotated_heterogeneous_source
values: list[int] = [value for value in [1, "wrong"]]  # error: expected int, got object value

#--- bool_dict_key
values = {True: value for value in range(3)}  # error: dictionary keys must be int, str, bytes, Path, or immutable scalar tuples

#--- mutable_tuple_dict_key
values = {(value, [value]): value for value in range(3)}  # error: dictionary keys must be int, str, bytes, Path, or immutable scalar tuples

#--- bool_set_element
values = {True for value in range(3)}  # error: set elements must be int, str, bytes, Path, or immutable scalar tuples

#--- list_set_element
values = {[value] for value in range(3)}  # error: set elements must be int, str, bytes, Path, or immutable scalar tuples

#--- target_leaks
values = [target for target in range(3)]
print(target)  # error: cannot resolve the value of "target" at this read

#--- later_target_unbound_filter
def bad() -> list[int]:
    later = 7
    return [later for first in range(1) if later > 0 for later in range(2)]  # error: comprehension local may be uninitialized on this path
bad()

#--- later_target_unbound_iterable
def bad() -> list[int]:
    later = 7
    return [first for first in range(1) for later in range(later)]  # error: comprehension local may be uninitialized on this path
bad()

#--- target_type_rebinding
values = [value for value in [1] for value in ["wrong"]]  # error: expected int, got str

#--- optional_rebinding_loses_fact
def bad(values: list[int | None]) -> list[int]:
    return [value for value in values if value is not None for value in values]  # error: expected int, got int | None
bad([1, None])

#--- optional_unchecked
def bad(values: list[int | None]) -> list[int]:
    return [value for value in values]  # error: expected int, got int | None
bad([None])

#--- capture_uninitialized
def bad(flag: bool) -> list[int]:
    if flag:
        offset = 1
    return [offset + value for value in range(2)]  # error: local may be uninitialized on this path
bad(False)

#--- subscript_target
source = [0]
values = [source[0] for source[0] in range(3)]  # error: range target must be a name

#--- attribute_target
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
item = Item(0)
values = [item.value for item.value in range(3)]  # error: range target must be a name

#--- shadow_static_call
def step(value: int) -> int:
    return value + 1
values = [step(1) for step in range(3)]  # error: rebinding a builtin, definition, or imported module is unsupported

#--- dynamic_dead_element
values = [eval("1") for value in range(0)]  # error: builtins.eval cannot execute Python source at runtime. Define the handlers as Python functions and select one by name

#--- unused_dynamic_function
def unused() -> list[int]:
    return [eval("1") for value in range(0)]  # error: builtins.eval cannot execute Python source at runtime. Define the handlers as Python functions and select one by name
print(1)

#--- constructor_partial_self_body
class Item:
    values: list[int]
    def __init__(self) -> None:
        self.values = [len(self.values) for index in range(3)]  # error: __init__ cannot expose self before construction or read an uninitialized field
Item()

#--- constructor_partial_self_iterable
class Item:
    values: list[int]
    def __init__(self) -> None:
        self.values = [self for self in self.values]  # error: __init__ cannot expose self before construction or read an uninitialized field
Item()

#--- dict_key_invalidates_field
from dataclasses import dataclass
@dataclass
class Row:
    tag: str | None
def invalidate(row: Row) -> int:
    row.tag = None
    return 1
def select(rows: list[Row]) -> dict[int, str]:
    return {invalidate(r): r.tag for r in rows if r.tag is not None}  # error: expected str, got str | None

#--- last_filter_invalidates_field
from dataclasses import dataclass
@dataclass
class Row:
    tag: str | None
def invalidate(row: Row) -> int:
    row.tag = None
    return 1
def select(rows: list[Row]) -> dict[int, str]:
    return {0: r.tag for r in rows if r.tag is not None if invalidate(r)}  # error: expected str, got str | None

#--- inactive_dynamic_comprehension
import helper
print(1)
#+++ helper.py
if __name__ == "__main__":
    values = [eval("1") for value in range(0)]  # error: builtins.eval cannot execute Python source at runtime. Define the handlers as Python functions and select one by name
