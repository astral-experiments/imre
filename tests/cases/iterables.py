# Compare concrete iterable consumers, lazy conversion, and iterator ownership.

#--- list_zero_step
#: raises ValueError
print("before")
values = list(range(0, 3, 0))

#--- sum_range_before_start
#: raises ValueError
def start() -> int:
    print("must not run")
    return 1
print("before")
print(sum(range(0, 3, 0), start()))

#--- map_range_before_start
#: raises ValueError
def start() -> int:
    print("must not run")
    return 1
print("before")
print(sum(map(int, range(0, 3, 0)), start()))

#--- map_conversion_after_start
#: raises ValueError
def start() -> int:
    print("start evaluated")
    return 1
print("before")
print(sum(map(int, "1x"), start()))

#--- start_failure_before_conversion
#: raises ValueError
def source() -> list[str]:
    print("source evaluated")
    return ["bad"]
def start() -> int:
    print("start evaluated")
    raise ValueError("start failure")
print(sum(map(int, source()), start()))

#--- distance_strings
from math import dist
print(dist(["1"], ["2"]))  # error: coordinates require a numeric list or tuple

#--- fsum_strings
from math import fsum
print(fsum(["1.0"]))  # error: math.fsum requires numeric elements

#--- hypot_complex
from math import hypot
print(hypot(1j, 3))  # error: complex numeric literals are unsupported

#--- product_unknown_length_float_return
from math import prod
def multiply(a: list[float]) -> float:
    return prod(a)  # error: expected float, got object value
print(multiply([]))

#--- sumprod_range
#: why A range's stored bounds are not tuple elements for the numeric literal shortcut.
from math import sumprod
print(sumprod(range(3), [10, 20, 30]))  # error: checked math.sumprod requires matching integer or float elements in lists or tuple literals

#--- sumprod_unknown_length_unconditional_float_return
from math import sumprod
def dot(a: list[float], b: list[float]) -> float:
    return sumprod(a, b)  # error: expected float, got object value
print(dot([1.0], [2.0]))

#--- ndiff_escape
from difflib import ndiff
rows = ndiff(["a"], ["b"])  # error: ndiff requires immediate materialization

#--- ndiff_element_type
from difflib import ndiff
rows = list(ndiff([1], [2]))  # error: expected str, got int

#--- generator_mapping_alias
from collections.abc import Iterator
class Example:
    def __init__(self) -> None:
        self.rows: dict[str, int] = {"a": 1}
    def rows_view(self) -> Iterator[tuple[str, int]]:
        yield from self.rows.items()  # error: yield from a mapping's items requires a fresh, unaliased local mapping
print(len(list(Example().rows_view())))

#--- generator_early_return
from collections.abc import Iterator
class Example:
    def __init__(self) -> None:
        pass
    def values(self, stop: bool) -> Iterator[int]:
        if stop:
            return [2]
        yield from [1]  # error: only one terminal yield from is supported
print(len(list(Example().values(True))))

#--- list_scalar
print(len(list(1)))  # error: iteration requires a concrete list, dictionary, set, string, bytes, or range

#--- list_none
print(len(list(None)))  # error: iteration requires a concrete list, dictionary, set, string, bytes, or range

#--- list_extra
values = list([1], [2])  # error: list accepts zero or one positional iterable

#--- list_keyword
values = list(iterable=[1])  # error: keyword arguments are unsupported for this builtin

#--- list_heterogeneous_without_context
values = list((1, "two"))  # error: expected int, got str

#--- list_wrong_context
values: list[str] = list([1])  # error: expected str, got int

#--- list_optional_source
def take(values: list[int] | None) -> None:
    result = list(values)  # error: iteration requires a concrete list, dictionary, set, string, bytes, or range

#--- sum_missing
print(sum())  # error: sum requires an integer iterable and an optional integer start

#--- sum_extra
print(sum([1], 2, 3))  # error: sum requires an integer iterable and an optional integer start

#--- sum_strings
print(sum("12"))  # error: expected int, got str. Native sum requires integers. Use a loop if ordinary addition gives the desired result

#--- sum_floats
print(sum([1.0, 2.0]))  # error: expected int, got float. Native sum requires integers. Use a loop if ordinary addition gives the desired result

#--- sum_bools
print(sum([True, False]))  # error: expected int, got bool. Native sum requires integers. Use a loop if ordinary addition gives the desired result

#--- sum_float_generator
print(sum(float(i) for i in [1]))  # error: expected int, got float. Native sum requires integers. Use a loop if ordinary addition gives the desired result

#--- sum_bool_generator_wrong_start
print(sum((i > 0 for i in [1]), start=True))  # error: expected int, got bool

#--- sum_tuple_mixed
print(sum((1, True)))  # error: expected int, got bool. Native sum requires integers. Use a loop if ordinary addition gives the desired result

#--- sum_pairs
print(sum(enumerate([1])))  # error: expected int, got tuple[int, int]. Native sum requires integers. Use a loop if ordinary addition gives the desired result

#--- sum_empty_strings
values: list[str] = []
print(sum(values))  # error: expected int, got str. Native sum requires integers. Use a loop if ordinary addition gives the desired result

#--- sum_bool_start
print(sum([1], True))  # error: expected int, got bool

#--- sum_float_start
print(sum([1], 1.0))  # error: expected int, got float

#--- sum_string_start
print(sum([1], "1"))  # error: expected int, got str

#--- sum_iterable_keyword
print(sum(iterable=[1]))  # error: sum requires an integer iterable and an optional integer start

#--- sum_unknown_keyword
print(sum([1], initial=2))  # error: sum requires an integer iterable and an optional integer start

#--- sum_duplicate_start
print(sum([1], 2, start=3))  # error: sum requires an integer iterable and an optional integer start

#--- map_wrong_callback
values = list(map(len, [1]))  # error: len callback requires items with a length

#--- map_missing_source
values = list(map(int))  # error: this iterator requires a callback and one concrete iterable

#--- map_extra_source
values = list(map(int, "12", "34"))  # error: this iterator requires a callback and one concrete iterable

#--- map_keyword
values = list(map(int, iterable="12"))  # error: this iterator requires a callback and one concrete iterable

#--- map_bytes_elements
values = list(map(int, [b"1"]))  # error: map(int, iterable) requires int, float, bool, or str elements

#--- map_none_elements
values = list(map(int, [None]))  # error: map(int, iterable) requires int, float, bool, or str elements

#--- map_tuple_elements
values = list(map(int, [(1, 2)]))  # error: map(int, iterable) requires int, float, bool, or str elements
