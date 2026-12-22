# Compare binary64 arithmetic, exact integer boundaries, and typed storage with CPython.

#--- math_string
import math
print(math.isfinite('1'))  # error: math.isfinite has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- math_gcd_float
import math
print(math.gcd(1, 2.5))  # error: math.gcd has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- math_unknown_keyword
import math
print(math.isclose(1, 2, tolerance=1))  # error: math.isclose has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- math_steps_float
import math
print(math.nextafter(1, 2, steps=1.5))  # error: math.nextafter has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- annotation_does_not_convert
value: float = 1  # error: expected float, got int

#--- statistics_mixed
import statistics
print(statistics.mean([1, 2.0]))  # error: native statistics requires a single list or tuple literal of integers or floats

#--- statistics_integer_cuts
import statistics
x = [1]
print(statistics.quantiles(x))  # error: statistics.quantiles requires float data or at least two literal integer elements, and an integer n

#--- statistics_weights
import statistics
print(statistics.fmean([1, 2], weights=[2, 1]))  # error: unsupported keyword for native statistics call

#--- statistics_spread
import statistics
print(statistics.mean(*[[1, 2]]))  # error: argument unpacking requires a source-defined function or method

#--- return_does_not_convert
def bad() -> float:
    return 1  # error: expected float, got int

#--- argument_does_not_convert
def bad(value: float) -> None:
    pass
bad(1)  # error: expected float, got int

#--- sign_value_escapes
def bad(value: float) -> float:
    return value if value > 0 else 0.0
bad(1)  # error: expected float, got int

#--- sign_nonzero_operand
def bad(value: float) -> bool:
    return value < 1
bad(1)  # error: expected float, got int

#--- sign_rebound
def bad(value: float) -> bool:
    value = 0.0
    return value == 0
bad(1)  # error: expected float, got int

#--- sign_captured
def bad(value: float) -> bool:
    def inner() -> bool:
        return value < 0
    return value > 0 or inner()
bad(1)  # error: expected float, got int

#--- sign_indirect
from collections.abc import Callable
def test(value: float) -> bool:
    return value > 0
callback: Callable[[float], bool] = test
callback(1)  # error: expected float, got int

#--- sign_bool
def test(value: float) -> bool:
    return value > 0
test(True)  # error: expected float, got bool

#--- default_does_not_convert
def bad(value: float = 1) -> None:  # error: default requires exact type float, got int
    pass

#--- optional_does_not_convert
value: float | None = 1  # error: expected float, got int

#--- list_does_not_convert
values: list[float] = [1.0, 2]  # error: expected float, got int

#--- dict_does_not_convert
values: dict[str, float] = {"one": 1}  # error: expected float, got int

#--- tuple_does_not_convert
values: tuple[float, float] = (1.0, 2)  # error: expected float, got int

#--- conditional_does_not_convert
value: float = 1.0 if True else 1  # error: expected float, got int

#--- alias_write_does_not_convert
values: list[float] = [1.0]
alias = values
alias[0] = 1  # error: expected float, got int

#--- field_does_not_convert
class Item:
    value: float
    def __init__(self) -> None:
        self.value = 1  # error: expected float, got int

#--- float_dictionary_key
values: dict[int, int] = {1.0: 2}  # error: expected int, got float

#--- float_set_element
values = {1.0}  # error: set elements must be int, str, bytes, Path, or immutable scalar tuples

#--- float_set_comprehension
values = {float(index) for index in range(2)}  # error: set elements must be int, str, bytes, Path, or immutable scalar tuples

#--- float_exponent
print((-2.0) ** 0.5)  # error: native power requires integer operands or a float base with an int exponent and no modulus

#--- float_modulus_power
print(pow(2.0, 2, 3))  # error: native power requires integer operands or a float base with an int exponent and no modulus

#--- round_digits
print(round(2.0, 1))  # error: native round requires a single float without ndigits

#--- round_keyword_digits
print(round(2.0, ndigits=1))  # error: keyword arguments are unsupported for this builtin

#--- round_integer
print(round(2))  # error: native round requires a float

#--- complex_literal
print(1j)  # error: complex numeric literals are unsupported

#--- float_boolean_arithmetic
print(1.0 + True)  # error: arithmetic requires int or float operands

#--- float_boolean_comparison
print(1.0 == True)  # error: expected float, got bool

#--- float_index
print([1][0.0])  # error: expected int, got float

#--- float_slice
print([1][:1.0])  # error: expected int, got float

#--- integer_true_division_storage
value: int = 1 / 2  # error: expected int, got float

#--- integer_inplace_true_division
value: int = 1
value /= 2  # error: expected int, got float

#--- float_none
print(float(None))  # error: float has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- float_keyword
print(float(value=1))  # error: keyword arguments are unsupported for this builtin

#--- optional_float_unchecked
def bad(value: float | None) -> float:
    return value + 1.0  # error: arithmetic requires int or float operands
