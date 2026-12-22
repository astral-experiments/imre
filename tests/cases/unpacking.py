# Compare chained assignment, sequence unpacking, and container expansion with CPython.

#--- too_few_list_values
#: raises ValueError
first, second = [1]

#--- too_many_list_values
#: raises ValueError
first, second = [1, 2, 3]

#--- too_few_starred_values
#: raises ValueError
first, *middle, last = [1]

#--- string_length_failure
#: raises ValueError
first, second = "é"

#--- bytes_length_failure
#: raises ValueError
first, second = b"abc"

#--- loop_unpacking_failure
#: raises ValueError
for first, second in [[1, 2], [3]]:
    print(first + second)

#--- comprehension_unpacking_failure
#: raises ValueError
def show(value: int) -> int:
    print(value)
    return value
values = [show(first) for first, second in [[1, 2], [3]]]

#--- expanded_range_zero_step
#: raises ValueError
print("before")
values = [1, *range(0, 2, 0), 3]

#--- tuple_after_resize
def bad(xs: list[int]) -> tuple[int]:
    if len(xs) != 1:
        raise ValueError('length')
    xs.append(2)
    return tuple(xs)  # error: expected tuple[int], got tuple[int, ...]

#--- tuple_alias_resize
def change(xs: list[int]) -> int:
    xs.append(2)
    return 7
def bad(xs: list[int]) -> tuple[int]:
    if len(xs) != 1:
        raise ValueError('length')
    xs[0] = change(xs)
    return tuple(xs)  # error: expected tuple[int], got tuple[int, ...]

#--- tuple_untrusted_cast
from typing import cast
def bad(xs: list[int]) -> tuple[int]:
    return cast("tuple[int]", tuple(xs))  # error: expected tuple[int], got tuple[int, ...]

#--- chain_conflicting_slots
number = 0
text: str = ""
number = text = 1  # error: expected str, got int

#--- chain_bool_is_not_int
number: int = 0
flag: bool = False
number = flag = True  # error: expected int, got bool

#--- chain_conflicting_empty_contexts
numbers: list[int] = []
texts: list[str] = []
numbers = texts = []  # error: expected list[str], got list[int]

#--- sequence_wrong_target_type
number = 0
number, = ["wrong"]  # error: expected int, got str

#--- unpack_nonsequence
first, second = 12  # error: unpacking requires a fixed tuple, list, string, or bytes value

#--- unpack_dictionary
first, second = {"a": 1, "b": 2}  # error: unpacking requires a fixed tuple, list, string, or bytes value

#--- unpack_set
first, second = {1, 2}  # error: unpacking requires a fixed tuple, list, string, or bytes value

#--- unpack_range
first, second = range(2)  # error: unpacking requires a fixed tuple, list, string, or bytes value

#--- fixed_tuple_wrong_arity
first, second = (1, 2, 3)  # error: unpacking target has the wrong number of fields

#--- heterogeneous_tuple_rest
first, *rest = (1, 2, "wrong")  # error: starred unpacking requires one concrete remainder element type

#--- wrong_starred_rest_type
rest: list[str] = []
first, *rest = [1, 2]  # error: expected str, got int

#--- multiple_starred_targets
first, *middle, *last = [1, 2, 3]  # error: an unpacking target may contain only one starred target

#--- bare_starred_target
*rest = [1, 2]  # error: unsupported assignment target

#--- optional_sequence_needs_guard
def bad(values: list[int] | None) -> int:
    first, = values  # error: unpacking requires a fixed tuple, list, string, or bytes value
    return first

#--- optional_element_needs_guard
def bad(values: list[int | None]) -> int:
    first, = values
    return first  # error: expected int, got int | None

#--- chain_rhs_may_fail_before_binding
def fail() -> int:
    raise ValueError("rhs")
def bad() -> None:
    try:
        first = second = fail()
    except ValueError:
        print(first)  # error: local may be uninitialized on this path

#--- starred_loop_target_may_be_unbound
rows: list[list[int]] = []
for first, *rest in rows:
    pass
print(rest)  # error: local may be uninitialized on this path

#--- starred_comprehension_target_is_private
values = [first for first, *rest in [[1, 2]]]
print(rest)  # error: cannot resolve the value of "rest" at this read

#--- list_expansion_noniterable
values = [*1]  # error: iteration requires a concrete list, dictionary, set, string, bytes, or range

#--- list_expansion_wrong_element
values: list[int] = [*["wrong"]]  # error: expected int, got str

#--- list_expansion_bool_is_not_int
values: list[int] = [*[True]]  # error: expected int, got bool

#--- list_expansion_heterogeneous_tuple
values = [*(1, "wrong")]  # error: expected int, got str

#--- list_expansion_optional_source
def bad(values: list[int] | None) -> list[int]:
    return [*values]  # error: iteration requires a concrete list, dictionary, set, string, bytes, or range

#--- set_expansion_unhashable_element
values = {*[[1], [2]]}  # error: set elements must be int, str, bytes, Path, or immutable scalar tuples

#--- set_expansion_bool_element
values = {*[True]}  # error: set elements must be int, str, bytes, Path, or immutable scalar tuples

#--- dictionary_expansion_nonmapping
values = {**[("a", 1)]}  # error: dictionary expansion requires a concrete dictionary

#--- dictionary_expansion_wrong_key
values: dict[str, int] = {**{1: 2}}  # error: expected str, got int

#--- dictionary_expansion_wrong_value
values: dict[str, int] = {**{"a": "wrong"}}  # error: expected int, got str

#--- call_argument_expansion
def add(first: int, second: int) -> int:
    return first + second
print(add(*[1, 2]))  # error: starred argument requires a fixed tuple

#--- constructor_duplicate_chained_field
class Item:
    value: int
    def __init__(self) -> None:
        self.value = self.value = 1  # error: field "value" is initialized more than once

#--- constructor_missing_chained_field
class Item:
    first: int
    second: int
    third: int
    def __init__(self) -> None:  # error: __init__ does not initialize fields: third
        self.first = self.second = 1

#--- constructor_undeclared_starred_field
class Item:
    first: int
    def __init__(self, values: list[int]) -> None:
        self.first, *self.rest = values  # error: field "rest" is not declared in the class

#--- constructor_chained_rhs_reads_self
class Item:
    first: int
    second: int
    def __init__(self) -> None:
        self.first = self.second = self.first  # error: __init__ cannot expose self before construction or read an uninitialized field

#--- constructor_nested_rhs_reads_self
class Item:
    first: int
    second: int
    def __init__(self) -> None:
        self.first, (self.second,) = (1, (self.first,))  # error: __init__ cannot expose self before construction or read an uninitialized field
