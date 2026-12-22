# Compare concrete truth tests and operand-returning Boolean expressions with CPython.

#--- selected_and_failure
#: raises ValueError
def fail() -> str:
    print("selected")
    raise ValueError("and failure")
print("present" and fail())

#--- selected_or_failure
#: raises ValueError
def fail() -> list[int]:
    print("selected")
    raise ValueError("or failure")
empty: list[int] = []
value = empty or fail()

#--- truth_operand_failure
#: raises ValueError
def fail() -> str:
    print("operand")
    raise ValueError("truth failure")
if fail():
    print("unreachable")

#--- false_assertion
#: raises AssertionError
value: list[int] = []
assert value, "empty payload"

#--- shadowed_bool_skips_assignment
from typing import Callable
def read(gate: int, bool: Callable[[int], bool]) -> None:
    if bool(gate and (saved := 1)):
        print(saved)  # error: local may be uninitialized on this path

#--- unrelated_and_result
value = 1 and "text"  # error: and/or result storage has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- unrelated_or_result
value = 1 or "text"  # error: and/or result storage has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- different_container_results
value = [1] or ["text"]  # error: expected int, got str

#--- different_optional_results
def bad(left: int | None, right: str | None) -> int | None:
    return left or right  # error: and/or results require the same concrete type or its optional form

#--- wrong_contextual_empty
values: list[str] = [] or [1]  # error: expected str, got int

#--- existing_walrus_slot_stays_exact
existing: list[int] = []
values: list[str] = (existing := []) or ["wrong"]  # error: and/or results require the same concrete type or its optional form

#--- bool_annotation_is_exact
value: bool = 1  # error: expected bool, got int

#--- bool_parameter_is_exact
def accept(value: bool) -> bool:
    return value
print(accept(1))  # error: expected bool, got int

#--- bool_result_is_exact
value: bool = 0 or 1  # error: expected bool, got int

#--- bool_two_arguments
print(bool(1, 2))  # error: bool accepts zero or one positional argument

#--- bool_keyword
print(bool(value=1))  # error: keyword arguments are unsupported for this builtin

#--- false_integer_may_be_none
def bad(value: int | None) -> int:
    if not value:
        return value  # error: expected int, got int | None
    return 0

#--- false_string_may_be_none
def bad(value: str | None) -> str:
    if value:
        return value
    return value  # error: expected str, got str | None

#--- false_list_may_be_none
def bad(value: list[int] | None) -> int:
    if not value:
        return len(value)  # error: len has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
    return 0

#--- truth_fact_does_not_escape
def bad(value: int | None) -> int:
    if value:
        print(value + 1)
    return value  # error: expected int, got int | None

#--- and_rebinding_invalidates_fact
def bad(value: int | None) -> int:
    if value and (value := None) is None:
        return value + 1  # error: arithmetic requires int or float operands
    return 0

#--- or_rebinding_invalidates_fact
def bad(value: int | None) -> int:
    if value or (value := None) is None:
        return value  # error: expected int, got int | None
    return 0

#--- while_false_is_not_none_proof
def bad(value: int | None) -> int:
    while value:
        value = None
    return value  # error: expected int, got int | None

#--- skipped_and_binding
def bad(value: int) -> int:
    result = value and (saved := 1)
    return saved  # error: local may be uninitialized on this path

#--- skipped_or_binding
def bad(value: int) -> int:
    result = value or (saved := 1)
    return saved  # error: local may be uninitialized on this path

#--- dead_dynamic_operand
if False and eval("1"):  # error: builtins.eval cannot execute Python source at runtime. Define the handlers as Python functions and select one by name
    print(1)

#--- dead_dynamic_value
value = 1 or eval("2")  # error: builtins.eval cannot execute Python source at runtime. Define the handlers as Python functions and select one by name
