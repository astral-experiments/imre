# Compare closed unions, exact isinstance tests, narrowing, and owned storage with CPython.

#--- wrong_argument
def accept(value: str | bytes) -> None:
    pass
accept(1)  # error: expected str | bytes, got int

#--- wrong_return
def bad() -> str | bytes:
    return 1  # error: expected str | bytes, got int

#--- numeric_import_wrong_return
from numbers import Number
def bad() -> int:
    return 'wrong'  # error: expected int, got str
print(bad())

#--- numeric_registration
from numbers import Number
Number.register(str)  # error: cannot resolve the value of "Number" at this read

#--- any_parameter_wrong_return
from typing import Any
def bad(value: Any) -> int:
    return 'wrong'  # error: expected int, got str
print(bad(3))

#--- annotated_text_reassignment
def bad() -> None:
    value: str = 'text'
    value = b'bytes'  # error: expected str, got bytes

#--- wrong_store
value: str | bytes = 'ok'
value = 1  # error: expected str | bytes, got int

#--- none_needs_optional
value: str | bytes = None  # error: expected str | bytes, got None

#--- optional_argument
def accept(value: str | bytes) -> None:
    pass
def bad(value: str | None) -> None:
    accept(value)  # error: expected str | bytes, got str | None

#--- member_needs_guard
def bad(value: str | bytes) -> str:
    return value.decode()  # error: decode has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- invariant_lists
texts: list[str] = []
values: list[str | bytes] = texts  # error: expected list[str | bytes], got list[str]

#--- invariant_dicts
texts: dict[str, str] = {}
values: dict[str, str | bytes] = texts  # error: expected dict[str, str | bytes], got dict[str, str]

#--- wrong_list_element
values: list[str | bytes] = [1]  # error: expected str | bytes, got int

#--- wrong_union_list_element
value: str | list[str] | None = [1]  # error: expected str, got int

#--- invariant_union_list_member
items: list[int] = []
value: str | list[str] = items  # error: expected str | list[str], got list[int]

#--- wrong_dictionary_value
values: dict[str, str | bytes] = {'bad': 1}  # error: expected str | bytes, got int

#--- union_key
values: dict[str | bytes, int] = {}  # error: dictionary keys must be int, str, bytes, Path, or immutable scalar tuples

#--- union_set_element
values: set[str | bytes] = set()  # error: set elements must be int, str, bytes, Path, or immutable scalar tuples

#--- comparison_wrong_return
def bad(left: str | bytes, right: str | bytes) -> bool:
    if left == right:
        return 'wrong'  # error: expected bool, got str
    return False
print(bad('a', 'a'))

#--- alias_field_fact
class Box:
    value: str | bytes
    def __init__(self, value: str | bytes) -> None:
        self.value = value
def bad(box: Box) -> str:
    if isinstance(box.value, bytes):
        return box.value.decode()  # error: decode has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
    return ''

#--- alias_item_fact
def bad(values: list[str | bytes]) -> str:
    if isinstance(values[0], bytes):
        return values[0].decode()  # error: decode has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
    return ''

#--- walrus_invalidates_fact
def bad(value: str | bytes) -> str:
    if isinstance(value, str) and not isinstance((value := b'new'), str):
        return value + 'bad'  # error: arithmetic requires int or float operands
    return ''

#--- loop_invalidates_fact
def bad(value: str | bytes) -> None:
    if isinstance(value, str):
        while len(value) > 0:  # error: len has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
            value = b'new'

#--- branch_may_not_assign
def bad(value: str | bytes | None) -> str:
    if isinstance(value, str):
        result = value
    elif isinstance(value, bytes):
        result = value.decode()
    return result  # error: local may be uninitialized on this path

#--- dead_branch_still_checked
def bad(value: bytes) -> None:
    if isinstance(value, str):
        missing()  # error: missing has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- parameterized_isinstance
print(isinstance([], list[int]))  # error: isinstance requires supported static classes

#--- dynamic_isinstance
name = 'str'
print(isinstance('ok', name))  # error: isinstance requires supported static classes

#--- keyword_isinstance
print(isinstance('ok', classinfo=str))  # error: keyword arguments are unsupported for this builtin
