# Compare closed structural pattern matching with CPython.

#--- subject_failure
#: raises ValueError
def subject() -> list[int]:
    print("subject")
    raise ValueError("subject failure")
match subject():
    case [value]:
        print("wrong case")
    case _:
        print("wrong fallback")

#--- guard_failure
#: raises ValueError
def guard() -> bool:
    print("guard")
    raise ValueError("guard failure")
match [1000000000000000000000000000000]:
    case [value] if guard():
        print("wrong case")
    case _:
        print("wrong fallback")

#--- selected_case_failure
#: raises RuntimeError
match {"row": ["owned " + str(42)], "other": ["extra"]}:
    case {"row": row, **rest}:
        print(row[0])
        raise RuntimeError("selected failure")
    case _:
        print("wrong fallback")

#--- recursive_guard
#: compiles
def recursive(value: int) -> bool:
    match value:
        case 0 if recursive(value):
            return True
        case _:
            return False

#--- unused_recursive_case
#: compiles
import helper
print(1)
#+++ helper.py
def recursive(value: int) -> int:
    match value:
        case 0:
            return recursive(value)
        case _:
            return value

#--- bool_pair_incomplete
from typing import assert_never
def classify(left: bool, right: bool) -> int:
    match left, right:
        case (True, True) | (True, False) | (False, True):
            return 1
        case _:
            assert_never((left, right))  # ty: ignore[type-assertion-failure]  # error: assert_never requires a StrEnum local or an exhausted boolean pair

#--- bool_pair_missing_return
from typing import assert_never
def classify(left: bool, right: bool) -> int:  # error: not every path returns the declared type
    match left, right:
        case (True, True) | (True, False) | (False, True):
            return 1

#--- bool_pair_int_subject
from typing import assert_never
def classify(left: int, right: bool) -> int:
    match left, right:
        case (True, True) | (True, False) | (False, True):
            return 1
        case (False, False):
            return 0
        case _:
            assert_never((left, right))  # ty: ignore[type-assertion-failure]  # error: assert_never requires a StrEnum local or an exhausted boolean pair

#--- bool_pair_guarded
from typing import assert_never
def classify(left: bool, right: bool) -> int:
    match left, right:
        case (True, True) | (True, False) | (False, True):
            return 1
        case (False, False) if left:
            return 0
        case _:
            assert_never((left, right))  # ty: ignore[type-assertion-failure]  # error: assert_never requires a StrEnum local or an exhausted boolean pair

#--- bool_pair_reordered
from typing import assert_never
def classify(left: bool, right: bool) -> int:
    match left, right:
        case (True, True) | (True, False) | (False, True):
            return 1
        case (False, False):
            return 0
        case _:
            assert_never((right, left))  # ty: ignore[type-assertion-failure]  # error: assert_never requires a StrEnum local or an exhausted boolean pair

#--- bool_pair_guard_rebind
from typing import assert_never
def classify(left: bool, right: bool) -> int:
    match left, right:
        case (True, True) | (True, False) | (False, True):
            return 1
        case (False, False) if (left := right):
            return 2
        case (False, False):
            return 0
        case _:
            assert_never((left, right))  # ty: ignore[type-assertion-failure]  # error: assert_never requires a StrEnum local or an exhausted boolean pair

#--- bool_pair_capture_rebind
from typing import assert_never
def classify(left: bool, right: bool) -> int:
    match left, right:
        case (True, True) | (True, False) | (False, True):
            return 1
        case (right, False) if right:
            return 2
        case (False, False):
            return 0
        case _:
            assert_never((left, right))  # ty: ignore[type-assertion-failure]  # error: assert_never requires a StrEnum local or an exhausted boolean pair

#--- bool_pair_body_rebind
from typing import assert_never
def classify(left: bool, right: bool) -> int:
    match left, right:
        case (True, True) | (True, False) | (False, True):
            return 1
        case (False, False):
            return 0
        case _:
            left = not left
            assert_never((left, right))  # ty: ignore[type-assertion-failure]  # error: assert_never requires a StrEnum local or an exhausted boolean pair

#--- duplicate_capture
match [1, 2]:
    case [value, value]:  # error: multiple assignments to name 'value' in pattern
        pass

#--- duplicate_as_capture
match 1:
    case value as value:  # error: multiple assignments to name 'value' in pattern
        pass

#--- duplicate_mapping_rest
match {"key": 1}:
    case {"key": value, **value}:  # error: multiple assignments to name 'value' in pattern
        pass

#--- or_binding_names
match [1]:
    case [left] | [right]:  # error: alternative patterns bind different names
        pass

#--- or_binding_types
match (1, "text"):
    case (value, _) | (_, value):  # error: pattern captures require one concrete type or T | None
        print(value)

#--- irrefutable_case
match 1:
    case value:  # error: name capture 'value' makes remaining patterns unreachable
        pass
    case 1:
        pass

#--- irrefutable_or
match 1:
    case (_ as value) | (1 as value):  # error: wildcard makes remaining patterns unreachable
        pass

#--- multiple_stars
match [1, 2]:
    case [*first, *last]:  # error: multiple starred names in sequence pattern
        pass

#--- capture_not_definite
def bad(values: list[int]) -> int:
    match values:
        case [captured]:
            pass
    return captured  # error: local may be uninitialized on this path

#--- guard_capture_not_definite
def bad(values: list[int]) -> int:
    match values:
        case [captured] if False:
            pass
    return captured  # error: local may be uninitialized on this path

#--- capture_type_change
value = "text"
match 1:
    case value:  # error: expected str, got int
        pass

#--- capture_builtin
match 1:
    case int:  # error: rebinding a builtin, definition, or imported module is unsupported
        pass

#--- capture_function
def fixed() -> int:
    return 1
match 1:
    case fixed:  # error: rebinding a builtin, definition, or imported module is unsupported
        pass

#--- heterogeneous_tuple_rest
match (1, "text"):
    case [*rest]:  # error: pattern captures require one concrete type or T | None
        pass

#--- tuple_shape_overflow
match (1,):
    case [first, second]:  # error: sequence pattern exceeds the fixed tuple's declared shape
        pass

#--- sequence_string
match "abc":
    case [first, *rest]:  # error: sequence patterns require a concrete list or fixed tuple
        pass

#--- sequence_dictionary
match {"key": 1}:
    case [first]:  # error: sequence patterns require a concrete list or fixed tuple
        pass

#--- mapping_list
match [1]:
    case {"key": value}:  # error: mapping patterns require a concrete dictionary
        pass

#--- duplicate_mapping_int_keys
match {1: "x"}:
    case {1: first, True: second}:  # error: mapping pattern checks duplicate key (True)
        pass

#--- duplicate_mapping_string_keys
match {"x": 1}:
    case {"x": first, "x": second}:  # error: mapping pattern checks duplicate key ('x')
        pass

#--- duplicate_mapping_zero_keys
match {0: "x"}:
    case {0: first, -0: second}:  # error: mapping pattern checks duplicate key (0)
        pass

#--- duplicate_mapping_int_float_keys
match {1: "x"}:
    case {1: first, 1.0: second}:  # error: mapping pattern checks duplicate key (1.0)
        pass

#--- duplicate_mapping_bool_float_keys
match {1: "x"}:
    case {True: first, 1.0: second}:  # error: mapping pattern checks duplicate key (1.0)
        pass

#--- duplicate_mapping_float_zero_keys
match {0: "x"}:
    case {0.0: first, -0.0: second}:  # error: mapping pattern checks duplicate key (-0.0)
        pass

#--- duplicate_mapping_bytes_keys
match {b"x": 1}:
    case {b"x": first, b"\x78": second}:  # error: mapping pattern checks duplicate key (b'x')
        pass

#--- duplicate_mapping_fractional_keys
match {"x": 1}:
    case {0.5: first, 5e-1: second}:  # error: mapping pattern checks duplicate key (0.5)
        pass

#--- duplicate_mapping_infinite_keys
match {0: 1}:
    case {1e400: first, 2e400: second}:  # error: mapping pattern checks duplicate key (inf)
        pass

#--- duplicate_mapping_negative_infinite_keys
match {0: 1}:
    case {-1e400: first, -2e400: second}:  # error: mapping pattern checks duplicate key (-inf)
        pass

#--- duplicate_mapping_large_integral_keys
match {0: 1}:
    case {9007199254740992: first, 9007199254740993.0: second}:  # error: mapping pattern checks duplicate key (9007199254740992.0)
        pass

#--- builtin_class_pattern
match 1:
    case int():  # error: class patterns require a statically resolved declared class
        pass

#--- dead_case_dynamic
match 1:
    case 0:
        eval("bad")  # error: builtins.eval cannot execute Python source at runtime. Define the handlers as Python functions and select one by name
    case _:
        pass

#--- dead_guard_dynamic
match 1:
    case 0 if eval("bad"):  # error: builtins.eval cannot execute Python source at runtime. Define the handlers as Python functions and select one by name
        pass
    case _:
        pass

#--- positional_class
class Cell:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
match Cell(1):
    case Cell(value):  # error: positional class patterns and __match_args__ are unsupported; use declared field keywords
        pass

#--- unknown_class_field
class Cell:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
match Cell(1):
    case Cell(missing=value):  # error: class patterns require a declared field
        pass

#--- duplicate_class_field
class Cell:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
match Cell(1):
    case Cell(value=first, value=second):  # error: attribute name repeated in class pattern: value
        pass

#--- dynamic_value_pattern
class Cell:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value
cell = Cell(1)
match 1:
    case cell.value:  # error: patterns require scalar literals; dynamic value-pattern lookups are unsupported
        pass

#--- operator_in_dead_code
def unused(value: float | None) -> float:
    return 0.0
    return value + 1.0  # error: arithmetic requires int or float operands

#--- assignment_in_unused_function
def unused() -> None:
    value: float = None  # error: expected float, got None

#--- argument_in_dead_code
def identity(value: float) -> float:
    return value
def unused() -> float:
    return 0.0
    return identity(None)  # error: expected float, got None

#--- return_in_unused_function
def unused(value: float | None) -> float:
    return value  # error: expected float, got float | None

#--- inactive_main_match
import helper
print(1)
#+++ helper.py
if __name__ == "__main__":
    match 1:
        case _:
            eval("bad")  # error: builtins.eval cannot execute Python source at runtime. Define the handlers as Python functions and select one by name
