# Compare concrete iterable consumers, lazy conversion, and iterator ownership.

#--- distance_strings
from math import dist
print(dist(["1"], ["2"]))  # error: coordinates require a numeric list or tuple

#--- fsum_strings
from math import fsum
print(fsum(["1.0"]))  # error: math.fsum requires numeric elements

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

#--- list_extra
values = list([1], [2])  # error: list accepts zero or one positional iterable

#--- sum_missing
print(sum())  # error: sum requires an integer iterable and an optional integer start

#--- sum_strings
print(sum("12"))  # error: expected int, got str. Native sum requires integers. Use a loop if ordinary addition gives the desired result

#--- sum_floats
print(sum([1.0, 2.0]))  # error: expected int, got float. Native sum requires integers. Use a loop if ordinary addition gives the desired result

#--- sum_tuple_mixed
print(sum((1, True)))  # error: expected int, got bool. Native sum requires integers. Use a loop if ordinary addition gives the desired result

#--- sum_pairs
print(sum(enumerate([1])))  # error: expected int, got tuple[int, int]. Native sum requires integers. Use a loop if ordinary addition gives the desired result

#--- map_wrong_callback
values = list(map(len, [1]))  # error: len callback requires items with a length

#--- map_missing_source
values = list(map(int))  # error: this iterator requires a callback and one concrete iterable

#--- map_bytes_elements
values = list(map(int, [b"1"]))  # error: map(int, iterable) requires int, float, bool, or str elements
