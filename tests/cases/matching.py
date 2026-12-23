# Compare closed structural pattern matching with CPython.

#--- recursive_guard
#: compiles
def recursive(value: int) -> bool:
    match value:
        case 0 if recursive(value):
            return True
        case _:
            return False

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

#--- duplicate_as_capture
match 1:
    case value as value:  # error: multiple assignments to name 'value' in pattern
        pass

#--- or_binding_names
match [1]:
    case [left] | [right]:  # error: alternative patterns bind different names
        pass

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

#--- heterogeneous_tuple_rest
match (1, "text"):
    case [*rest]:  # error: pattern captures require one concrete type or T | None
        pass

#--- tuple_shape_overflow
match (1,):
    case [first, second]:  # error: sequence pattern exceeds the fixed tuple's declared shape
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

#--- duplicate_mapping_float_zero_keys
match {0: "x"}:
    case {0.0: first, -0.0: second}:  # error: mapping pattern checks duplicate key (-0.0)
        pass

#--- duplicate_mapping_bytes_keys
match {b"x": 1}:
    case {b"x": first, b"\x78": second}:  # error: mapping pattern checks duplicate key (b'x')
        pass

#--- duplicate_mapping_infinite_keys
match {0: 1}:
    case {1e400: first, 2e400: second}:  # error: mapping pattern checks duplicate key (inf)
        pass

#--- duplicate_mapping_negative_infinite_keys
match {0: 1}:
    case {-1e400: first, -2e400: second}:  # error: mapping pattern checks duplicate key (-inf)
        pass

#--- builtin_class_pattern
match 1:
    case int():  # error: class patterns require a statically resolved declared class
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

#--- assignment_in_unused_function
def unused() -> None:
    value: float = None  # error: expected float, got None

#--- return_in_unused_function
def unused(value: float | None) -> float:
    return value  # error: expected float, got float | None
