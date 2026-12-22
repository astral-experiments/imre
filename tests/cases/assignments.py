# Compare assignment expression evaluation, scope, flow, and ownership with CPython.

#--- rhs_failure
#: raises ZeroDivisionError
print("start")
print((saved := 1 // 0))

#--- comprehension_failure
#: raises ZeroDivisionError
saved = 0
values = [(saved := index) // (2 - index) for index in range(4)]

#--- recursive_comprehension
#: compiles
def recurse() -> list[int]:
    saved = 0
    return [(saved := recurse()[0]) for index in range(0)]

#--- conditional_list_rebind
def bad(flag: bool) -> None:
    values = ["a"]
    items = [b"b"]
    if flag:
        values = items  # error: expected list[str], got list[bytes]. Annotate "values" at its definition to allow both types, or use separate variables

#--- invalid_literal_initializer
values = {1} ^ {2}
units: int = "three"  # error: expected int, got str

#--- invalid_alias_initializer
values = {1} ^ {2}
type Count = int
type Units = Count
units: Units = "three"  # error: [invalid-assignment] Object of type `Literal["three"]` is not assignable to `Units`

#--- invalid_unused_initializer
from fractions import Fraction
def active() -> bool:
    return Fraction(1, 2) < 1
def unused() -> int:
    units: int = "three"  # error: expected int, got str
    return units
print(active())

#--- conditional_assignment
def bad(flag: bool) -> int:
    value = (saved := 1) if flag else 0
    return saved  # error: local may be uninitialized on this path

#--- short_circuit_and
def bad(flag: bool) -> int:
    value = flag and (saved := 1) > 0
    return saved  # error: local may be uninitialized on this path

#--- short_circuit_or
def bad(flag: bool) -> int:
    value = flag or (saved := 1) > 0
    return saved  # error: local may be uninitialized on this path

#--- chained_late_operand
value = 5 < 4 < (saved := 9)
print(saved)  # error: local may be uninitialized on this path

#--- assert_failure_message
assert True, str(saved := 4)
print(saved)  # error: local may be uninitialized on this path

#--- optional_fact_replaced
value: str | None = "ok"
valid = value is not None and (value := None) is None
if valid:
    print(value + "bad")  # error: arithmetic requires int or float operands

#--- optional_boolean_stale
value: str | None = "ok"
if value is not None and (value := None) is None:
    print(value + "bad")  # error: arithmetic requires int or float operands

#--- optional_short_circuit_stale
value: str | None = "ok"
valid = True and (value := None) is None
required: str = value  # error: expected str, got None

#--- optional_conditional_stale
def bad(flag: bool) -> str:
    value: str | None = "ok"
    ignored = (value := None) if flag else None
    return value  # error: expected str, got str | None

#--- optional_loop_stale
value: str | None = "ok"
while len(value) > 0 and (value := None) is None:  # error: len has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
    pass

#--- comprehension_optional_stale
value: str | None = "ok"
values = [(value := None) for index in range(2)]
required: str = value  # error: expected str, got str | None

#--- comprehension_backedge_stale
value: str | None = "ok"
values = [(value := None) for index in range(2) if len(value) > 0]  # error: len has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- comprehension_nested_backedge_stale
value: str | None = "ok"
values = [(value := None) for outer in range(1) if value is not None for inner in range(2) if len(value) > 0]  # error: len has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- empty_comprehension_binding
values = [(saved := item) for item in range(0)]
print(saved)  # error: local may be uninitialized on this path

#--- comprehension_private_target
saved = 0
values = [(saved := target) for target in range(3)]
print(target)  # error: cannot resolve the value of "target" at this read

#--- rebind_comprehension_target
values = [(item := 1) for item in range(3)]  # error: SyntaxError: assignment expression cannot rebind comprehension iteration variable 'item'

#--- rebind_later_target
values = [saved for item in range(3) if (saved := 1) > 0 for saved in range(2)]  # error: SyntaxError: comprehension inner loop cannot rebind assignment expression target 'saved'

#--- rebind_enclosing_target
values = [[(outer := inner) for inner in range(2)] for outer in range(2)]  # error: SyntaxError: assignment expression cannot rebind comprehension iteration variable 'outer'

#--- comprehension_iterable
values = [item for item in (source := [1, 2])]  # error: SyntaxError: assignment expression cannot be used in a comprehension iterable expression

#--- nested_comprehension_iterable
saved = 0
values = [item for item in [(saved := inner) for inner in range(2)]]  # error: SyntaxError: assignment expression cannot be used in a comprehension iterable expression

#--- comprehension_filter_scope
def bad(flag: bool) -> list[int]:
    return [saved for index in range(2) if flag or (saved := index) > 0]  # error: local may be uninitialized on this path

#--- wrong_exact_type
value: int = 1
print((value := "wrong"))  # error: expected int, got str

#--- wrong_optional_type
value: int | None = None
print((value := False))  # error: expected int, got bool

#--- attribute_target
#: error main.py: Assignment expression target must be an identifier at byte range 103..113
class Item:
    value: int
    def __init__(self) -> None:
        self.value = 1
item = Item()
print((item.value := 2))

#--- builtin_target
print((int := 1))  # error: rebinding a builtin, definition, or imported module is unsupported

#--- conditional_field_rebind
def f(flag: bool):
    text = '4'
    if flag:
        text = int(text)  # error: expected str, got int. Annotate "text" at its definition to allow both types, or use separate variables
    print(text)
f(False)
f(True)

#--- declared_field_rebind
def f(text: str):
    text = int(text)  # error: expected str, got int
    print(text)
f('4')

#--- deleted_field_read
def f():
    row = '4'
    del row
    print(row)  # error: local may be uninitialized on this path
f()

#--- conditional_delete
def f(flag: bool):
    row = [1]
    if flag:
        del row  # error: del here requires an uncaptured local in the outermost function body
    print(row)
f(True)

#--- uninitialized_local_argparse
def f():
    parser = argparse.ArgumentParser()  # error: "argparse" may be read before it is assigned
    import argparse
    parser.add_argument("--arg")
    print(parser.parse_args([]).arg)
f()

#--- rebound_local_argparse
def f():
    import argparse
    argparse = 7
    parser = argparse.ArgumentParser()  # error: ArgumentParser has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
    parser.add_argument("--arg")
    print(parser.parse_args([]).arg)
f()

#--- annotated_set_rebind
def bad() -> None:
    values: set[str] = {"a"}
    values = sorted(values)  # error: expected set[str], got list[str]

#--- annotated_path_rebind
from pathlib import Path
def bad() -> None:
    path: Path = Path('a')
    path = [path.name]  # error: expected pathlib.Path, got list[str]

#--- annotated_list_rebind
def bad() -> None:
    values: list[str] = ["a"]
    items = [b"b"]
    values = items  # error: expected list[str], got list[bytes]

#--- annotated_after_inferred_list
def bad() -> None:
    values = ["a"]
    values: list[str]
    items = [b"b"]
    values = items  # error: expected list[str], got list[bytes]

#--- parameter_list_rebind
def bad(values: list[str]) -> None:
    items = [b"b"]
    values = items  # error: expected list[str], got list[bytes]

#--- captured_list_rebind
def bad() -> None:
    values = ["a"]
    def read() -> str:
        return values[0]  # error: [invalid-return-type] Return type does not match returned value
    items = [b"b"]
    values = items
    print(read())

#--- conditional_type_change
def scale(value: int, flag: bool) -> float:
    if flag:
        value: float = float(value)  # error: expected int, got float
    return float(value)

#--- loop_type_change
def scale(value: int) -> float:
    while value > 0:
        value: float = float(value)  # error: expected int, got float
    return float(value)

#--- captured_type_change
def scale(value: int) -> float:
    def read() -> int:
        return value
    value: float = float(value)  # error: expected int, got float
    return float(read())

#--- shadowed_class_operand
def test(bytes: int) -> bool:
    return isinstance(4, bytes)  # error: isinstance requires supported static classes
