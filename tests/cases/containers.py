# Check typed container semantics against CPython at O0/O3, optionally with ASan.

#--- dict_copy_constructor
original = {"one": 1}
values: dict[str, int] = dict(original)

#--- set_literal_expansion
values = {1}
expanded = {*values}
expanded.add(2)
print(len(values))
print(1 in expanded)
print(2 in expanded)

#--- dict_literal_expansion
values = {"one": 1}
copy = {**values}
copy["one"] = 2
print(values["one"])
print(copy["one"])

#--- dict_keys_list
class Custom:
    def keys(self) -> list[str]:
        return ["custom"]

def receiver(d: dict[str, list[int]], log: list[int]) -> dict[str, list[int]]:
    log.append(1)
    return d

log = [0]
d = {"b": [3], "a": [1]}
keys = list(receiver(d, log).keys())
values = list(d.values())
del d["b"]
d["c"] = [2]
values[1].append(4)
assert len(keys) == 2 and keys[0] == "b" and keys[1] == "a"
assert len(log) == 2 and log[1] == 1
assert len(values) == 2 and values[0][0] == 3
assert len(d["a"]) == 2 and d["a"][1] == 4
assert list(Custom().keys())[0] == "custom"
print("views verified")

#--- dict_values_iteration
rows = {"first": [1], "second": [2]}
for row in rows.values():
    rows["second"] = [3]
    print(row[0])

#--- iteration_list_unpacking
first, second = [1, 2]
print(first)
print(second)

#--- iteration_starred_unpacking
first, *rest = (1, 2, 3)
print(first)
print(rest[0])
print(rest[1])

#--- iteration_mutable_unpacking_leaf
values = [0]
values[0], other = (1, 2)
print(values[0])
print(other)

#--- dict_contextual_empty
def empty() -> dict[str, list[int]]:
    return {}

def constructed() -> dict[str, list[int]]:
    return dict()

def use(values: dict[str, int]) -> None:
    values["number"] = 7
    print(values["number"])

def main() -> None:
    use({})
    use(dict())
    created: dict[str, int] = dict()
    print(len(created))
    print(len(constructed()))
    rows = empty()
    rows["row"] = []
    rows["row"].append(8)
    print(rows["row"][0])
    nested: dict[str, dict[int, int]] = {"inner": {}}
    nested["inner"][1] = 9
    print(nested["inner"][1])
    maps: list[dict[str, int]] = [{}]
    maps[0]["value"] = 10
    print(maps[0]["value"])
    pair: tuple[dict[str, int], int] = ({}, 11)
    pair[0]["value"] = pair[1]
    print(pair[0]["value"])
    fallback = nested.get("missing", {})
    print(len(fallback))

main()

#--- dict_literal_evaluation
def key(log: list[int], event: int) -> str:
    log.append(event)
    return "duplicate"

def value(log: list[int], event: int) -> int:
    log.append(event)
    return event

log: list[int] = []
values = {key(log, 1): value(log, 2), key(log, 3): value(log, 4)}
print(len(values))
print(values["duplicate"])
for event in log:
    print(event)

#--- tuple_scalar_snapshots
class Box:
    number: int
    name: str
    values: list[int]

    def __init__(self, number: int, name: str, values: list[int]) -> None:
        self.number = number
        self.name = name
        self.values = values


class Owner:
    box: Box

    def __init__(self, box: Box) -> None:
        self.box = box


def replace_owner(owner: Owner) -> int:
    owner.box = Box(8, "new", [0])
    return 0


def replace(box: Box, log: list[int]) -> int:
    log.append(4)
    box.values.append(9)
    box.number = 7
    box.name = "changed"
    box.values = [100]
    return 4


def snapshots(box: Box, log: list[int]) -> tuple[int, str, list[int], Box, int]:
    return (box.number, box.name, box.values, box, replace(box, log))


def first_argument(box: Box, log: list[int]) -> Box:
    log.append(1)
    return box


def second_argument(box: Box, log: list[int]) -> int:
    log.append(2)
    box.number = 2000000000000000000000000000000
    return 2


def event(log: list[int], value: int) -> int:
    log.append(value)
    return value


def projected(box: Box, ignored: int, log: list[int]) -> tuple[int, int]:
    return (box.number, event(log, 3))


def main() -> None:
    log: list[int] = []
    box = Box(1000000000000000000000000000000, "original", [5])
    captured = snapshots(box, log)
    print(captured[0])
    print(captured[1])
    print(captured[2][0])
    print(captured[2][1])
    captured[2].append(11)
    print(captured[2][-1])
    print(captured[3] == box)
    print(captured[3].values[0])
    print(captured[-1])
    print(len(captured))
    print(box.number)
    print(box.name)

    pair = projected(first_argument(box, log), second_argument(box, log), log)
    print(pair[0])
    # The second component is unused, but its effect must still occur.
    direct = (event(log, 5), event(log, 6))
    print(direct[0])

    # The first argument loses its last external root while evaluating the next.
    owner = Owner(Box(3000000000000000000000000000000, "temporary", [8]))
    temporary = projected(owner.box, replace_owner(owner), log)
    print(temporary[0])
    print(owner.box.number)
    for index in range(len(log)):
        print(log[index])


main()

#--- tuple_scalar_rebinding
def pair(name: str, value: int) -> tuple[str, int]:
    return (name, value)


def exercise(flag: bool) -> None:
    swapped = (1000000000000000000000000000001, 1000000000000000000000000000002)
    swapped = (swapped[1], swapped[0])
    print(swapped[0])
    print(swapped[1])
    names = ("left", "right")
    names = (names[1], names[0])
    print(names[0])
    print(names[-1])
    names = (names[0], names[1])
    print(names[0])

    if flag:
        current = pair("yes", 1000000000000000000000000000000)
    else:
        current = ("no", 2000000000000000000000000000000)
    for index in range(6):
        if index % 2 == 0:
            current = (current[0] + "x", current[1] + index)
        else:
            current = pair(current[0] + "y", current[1] + index)
        if index == 1:
            continue
        print(current[0])
        print(current[1])
        if index == 4:
            break
    remaining = 2
    while remaining > 0:
        current = pair(current[0] + "z", current[1] + remaining)
        remaining -= 1
    print(current[0])
    print(current[1])
    print(len(current))
    if flag:
        return
    current = ("last", current[1])
    print(current[0])


exercise(True)
exercise(False)

#--- tuple_scalar_object_boundaries
class Holder:
    pair: tuple[list[int], str]

    def __init__(self, pair: tuple[list[int], str]) -> None:
        self.pair = pair


def make_pair(value: int) -> tuple[list[int], str]:
    return ([value], "saved")


def identity(pair: tuple[list[int], str]) -> tuple[list[int], str]:
    return pair


def main() -> None:
    original = make_pair(1000000000000000000000000000000)
    alias = original
    returned = identity(alias)
    original[0].append(2)
    print(returned[0][0])
    print(returned[0][-1])
    print(returned[1])

    pairs: list[tuple[list[int], str]] = [make_pair(3)]
    held = pairs[0]
    pairs[0] = make_pair(4)
    print(held[0][0])
    print(pairs[0][0][0])
    popped = pairs.pop()
    print(popped[1])

    holder = Holder(make_pair(5))
    old = holder.pair
    holder.pair = make_pair(6)
    print(old[0][0])
    print(holder.pair[0][0])

    nested = (make_pair(7), 8)
    print(nested[0][0][0])
    print(nested[0][1])
    print(nested[-1])

    optional: tuple[list[int], str] | None = make_pair(9)
    if optional is not None:
        kept = optional
        optional = None
        print(kept[0][0])
        print(kept[1])
    print(optional is None)

    # Rebinding the container field cannot change an earlier scalar snapshot.
    snapshot = (holder.pair[0], holder.pair[1])
    holder.pair = make_pair(10)
    print(snapshot[0][0])
    print(snapshot[1])
    print(holder.pair[0][0])


main()

#--- set_iteration_insert_size_change
#: raises RuntimeError
values = {1}
for value in values:
    print(value)
    values.add(2)

#--- set_iteration_discard_size_change
#: raises RuntimeError
values = {"owned string"}
alias = values
for value in values:
    alias.discard(value)
    print(value)

#--- set_enumerate_size_change
#: raises RuntimeError
values = {3}
for index, value in enumerate(values, 10):
    print(index)
    print(value)
    values.add(4)

#--- set_outer_iterator_size_change
#: raises RuntimeError
values = {1}
for outer in values:
    for inner in values:
        values.add(2)
        print(inner)
        break

#--- set_membership_element_error_before_receiver
#: raises ZeroDivisionError
def element() -> int:
    print("element")
    return 1 // 0
def receiver() -> set[int]:
    print("receiver must not run")
    return {1}
print(element() in receiver())

#--- set_method_receiver_error_before_argument
#: raises ZeroDivisionError
def receiver() -> set[int]:
    print("receiver")
    return {1 // 0}
def element() -> int:
    print("argument must not run")
    return 1
receiver().add(element())

#--- set_literal_element_order
#: raises ZeroDivisionError
def element(value: int) -> int:
    print(value)
    if value == 1:
        return 1 // 0
    return value
values = {element(1), element(2)}

#--- dict_missing_index
#: raises KeyError
values: dict[str, int] = {}
print(values["missing"])

#--- dict_missing_delete
#: raises KeyError
values: dict[int, int] = {}
del values[1]

#--- dict_missing_augmented_before_rhs
#: raises KeyError
def rhs() -> int:
    print("rhs must not run")
    return 1
values: dict[str, int] = {}
values["missing"] += rhs()

#--- dict_get_eager_default_failure
#: raises ZeroDivisionError
def fallback() -> int:
    print("default")
    return 1 // 0
values = {"found": 1}
print(values.get("found", fallback()))

#--- dict_get_key_failure_before_default
#: raises ZeroDivisionError
def key() -> int:
    print("key")
    return 1 // 0
def fallback() -> int:
    print("default must not run")
    return 2
values = {1: 1}
print(values.get(key(), fallback()))

#--- dict_index_receiver_failure_before_key
#: raises ZeroDivisionError
def receiver() -> dict[int, int]:
    print("receiver")
    return {1: 1 // 0}
def key() -> int:
    print("key must not run")
    return 1
print(receiver()[key()])

#--- dict_delete_receiver_then_key
#: raises KeyError
def receiver() -> dict[int, int]:
    print("receiver")
    return {}
def key() -> int:
    print("key")
    return 1
del receiver()[key()]

#--- dict_membership_key_before_receiver_failure
#: raises ZeroDivisionError
def key() -> str:
    print("key")
    return "missing"
def receiver() -> dict[str, int]:
    print("receiver")
    return {"bad": 1 // 0}
print(key() in receiver())

#--- dict_assignment_rhs_before_receiver_failure
#: raises ZeroDivisionError
def receiver() -> dict[str, int]:
    print("receiver must not run")
    return {}
def rhs() -> int:
    print("rhs")
    return 1 // 0
receiver()["key"] = rhs()

#--- dict_iteration_insert_size_change
#: raises RuntimeError
values = {"first": 1, "second": 2}
for key in values:
    print(key)
    values["new"] = 3

#--- dict_values_insert_size_change
#: raises RuntimeError
values = {"first": 1, "second": 2}
for value in values.values():
    print(value)
    values["new"] = 3

#--- dict_items_delete_size_change
#: raises RuntimeError
values = {"first": [1], "second": [2]}
for key, row in values.items():
    del values[key]
    print(key)
    print(row[0])

#--- dict_enumerate_items_size_change
#: raises RuntimeError
values = {1: True}
for index, (key, value) in enumerate(values.items(), 10):
    print(index)
    print(key)
    print(value)
    values[2] = False

#--- iteration_iterable_error_precedes_start
#: raises ZeroDivisionError
def values() -> list[int]:
    print("iterable")
    return [1 // 0]
def start() -> int:
    print("start")
    return 1 // 0
for index, value in enumerate(values(), start()):
    print("body")

#--- iteration_start_error_precedes_body
#: raises ZeroDivisionError
def values() -> list[int]:
    print("iterable")
    return [1]
def start() -> int:
    print("start")
    return 1 // 0
for index, value in enumerate(values(), start()):
    print("body")

#--- iteration_snapshot_before_body_failure
#: raises IndexError
values = [1000000000000000000000000000000]
for value in values:
    values.pop()
    print(value)
    print(values[0])

#--- iteration_unpacking_rhs_effects_before_failure
#: raises ZeroDivisionError
def first() -> int:
    print("first")
    return 1
def second() -> int:
    print("second")
    return 1 // 0
left, right = (first(), second())

#--- index_copy_both_bounds
#: raises IndexError
values: list[int] = []
print("before")
values[1] = values[0]

#--- index_copy_destination_bounds
#: raises IndexError
values = [1000000000000000000000000000000]
values[1] = values[0]

#--- index_copy_source_before_target_arithmetic
#: raises IndexError
values: list[int] = []
values[1 // 0] = values[0]

#--- index_copy_source_before_target_call
#: raises IndexError
def target(values: list[int]) -> list[int]:
    print("target")
    return values
values: list[int] = []
target(values)[0] = values[0]

#--- index_compare_read_before_division
#: raises IndexError
values: list[int] = []
print(values[0] < 1 // 0)

#--- index_compare_division_before_read
#: raises ZeroDivisionError
values: list[int] = []
print(1 // 0 < values[0])

#--- index_proof_alias_shrink
#: raises IndexError
values = [10, 20]
alias = values
index = 1
if 0 <= index and index < len(values):
    print(alias.pop())
    print(values[index])

#--- index_proof_range_shrink
#: raises IndexError
values = [10, 20]
for index in range(len(values)):
    if index == 0:
        print(values.pop())
        continue
    print(values[index])

#--- index_proof_nested_alias_shrink
#: raises IndexError
row = [10, 20]
rows = [row, row]
index = 1
if 0 <= index and index < len(rows[0]):
    print(rows[1].pop())
    print(rows[0][index])

#--- index_proof_rebound_list
#: raises IndexError
values = [10]
index = 0
if 0 <= index and index < len(values):
    values = []
    print("rebound")
    print(values[index])

#--- index_proof_call_in_guard
#: raises IndexError
def shrink(values: list[int]) -> bool:
    print("shrink")
    values.pop()
    return True
values = [10]
index = 0
if 0 <= index and index < len(values) and shrink(values):
    print(values[index])

#--- index_proof_set_rhs_shrink
#: raises IndexError
def right(values: list[int]) -> int:
    print("right")
    values.pop()
    return 7
values = [1000000000000000000000000000000]
index = 0
if 0 <= index and index < len(values):
    values[index] = right(values)

#--- index_proof_aug_rhs_shrink
#: raises IndexError
def right(values: list[int]) -> int:
    print("right")
    values.pop()
    return 7
values = [1000000000000000000000000000000]
index = 0
if 0 <= index and index < len(values):
    values[index] += right(values)

#--- index_proof_aug_get_before_rhs
#: raises IndexError
def right() -> int:
    print("right")
    return 1 // 0
values = [10]
index = 1
if index >= 0:
    values[index] += right()

#--- index_proof_set_rhs_before_bounds
#: raises ZeroDivisionError
def right() -> int:
    print("right")
    return 1 // 0
values = [10]
index = 1
if index >= 0:
    values[index] = right()

#--- index_proof_huge_nonnegative
#: raises IndexError
def read(values: list[int], index: int) -> int:
    if index >= 0:
        return values[index]
    return 0
print(read([10], 18446744073709551616))

#--- index_proof_promoted_index
#: raises IndexError
values = [10]
index = 4611686018427387903
index += 1
index *= 2
print(index)
print(values[index])

#--- index_proof_divisor_loop_zero
#: raises ZeroDivisionError
divisor = 1
for turn in range(2):
    if turn == 1:
        divisor = 0
    print(7 // divisor)

#--- index_proof_modulo_branch_zero
#: raises ZeroDivisionError
def remainder(flag: bool) -> None:
    divisor = 2
    if flag:
        divisor = 0
    print(7 % divisor)
remainder(False)
remainder(True)

#--- index_proof_divisor_guard_reassigned
#: raises ZeroDivisionError
divisor = 1
if divisor > 0:
    divisor -= 1
    print("zero")
    print(7 // divisor)

#--- tuple_unused_element_error
#: raises ZeroDivisionError
def broken() -> tuple[int, int]:
    return (7, 1 // 0)
print("before")
pair = broken()
print(pair[0])

#--- string_bounds
#: raises IndexError
values: list[str] = ["x"]
print(values[1])

#--- string_negative_bounds
#: raises IndexError
values: list[str] = ["x"]
print(values[-2])

#--- string_huge_bounds
#: raises IndexError
values: list[str] = ["x"]
print(values[10000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000])

#--- empty_bool_pop
#: raises IndexError
values: list[bool] = []
print(values.pop())

#--- empty_nested_pop
#: raises IndexError
values: list[list[str]] = []
values.pop()

#--- object_bounds
#: raises IndexError
class Item:
    name: str
    def __init__(self, name: str) -> None:
        self.name = name
items: list[Item] = [Item("x")]
print(items[-2].name)

#--- set_intersection_mixed
print(len({1}.intersection(["1"])))  # error: expected int, got str

#--- set_intersection_many
print(len({1}.intersection([1], [2])))  # error: intersection: supported set methods are add(value), discard(value), update(other_set) and intersection(iterable)

#--- heap_mismatched_item
import heapq
heapq.heappush([1], "a")  # error: expected int, got str

#--- heap_callback
import heapq
print(heapq.nsmallest(1, [1, 2], key=abs))  # error: native heapq selection requires key=None

#--- nested_list_incompatible_write
def f(labels: list[str]) -> None:
    groups = [[] for _ in range(2)]
    for label in labels:
        groups[0].append(label)
    groups[1].append(42)  # error: expected str, got int

f(["foo"])

#--- heap_float_select
import heapq
print(heapq.nsmallest(1, [(1.0, 2)]))  # error: heapq requires an exact list of ordered scalar or flat tuple elements. Float elements or fields are supported only by in-place heap operations

#--- heap_float_merge
import heapq
print(list(heapq.merge([(1.0, 2)])))  # error: heapq requires an exact list of ordered scalar or flat tuple elements. Float elements or fields are supported only by in-place heap operations

#--- heap_merge_mixed
import heapq
print(list(heapq.merge([1], ["a"])))  # error: heapq.merge requires matching list types

#--- mixed_elements
values = ["text", 1]  # error: this operation needs a fixed type. Use separate variables for different types
print(values)

#--- deque_ordering
from collections import deque
a, b = deque([2]), deque([2, 3])
print(a < b, a <= b, b > a, b >= a)  # error: collections.deque ordering has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- saved_deque_comparison
from collections import deque
less = deque.__lt__  # error: collections.deque.__lt__ has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
a, b = deque([1]), deque([2])
print(less(a, b), a.__ge__(b))

#--- set_empty_without_context
values = set()  # error: set has no fixed native implementation for these operands. Use a typed set, for example values: set[int] = set()
print(type(values) is set, len(values))

#--- set_iterable_constructor
values: set[int] = set([1, 2])
print(type(values) is set, sorted(values))  # error: type has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- dict_keys_view_escape
values = {"one": 1}
view = values.keys()  # error: dictionary view has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
values["one"] = 2
print(view.mapping["one"])

#--- dict_items_escapes
values = {"one": 1}
proxy = values.items().mapping  # error: dictionary view has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
values["one"] = 2
print(proxy["one"])

#--- dict_values_view_escape
values = {"one": 1}
view = values.values()  # error: dictionary view has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
values["one"] = 2
print(view.mapping["one"])

#--- dict_keys_view
values = {"one": 1}
for key in values.keys():  # error: dictionary view has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
    pass

#--- saved_dict_view_method
owner = {"one": 1}
items = owner.items  # error: bound dictionary view method has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
owner = {"two": 2}
print(items().mapping["one"])

#--- dict_getitem_callback
#: error unittest/__init__.py:18: use a pass-only body or a fixed initializer with one call to super().__init__()
import unittest
case = unittest.TestCase()
d = {"a": 4}
print(d.__getitem__("a"))
case.assertRaises(KeyError, d.__getitem__, "absent")
case.assertRaises(TypeError, d.__getitem__)
case.assertRaises(TypeError, d.__getitem__, "a", "b")

#--- tuple_membership_with_an_optional_object
def selected(data: dict[str, object]) -> bool:
    return data.get("tool") in ("Write", "Edit")  # error: this operation needs a fixed type. Use separate variables for different types

print(selected({"tool": "Edit"}), selected({"tool": 17}), selected({}))

#--- iteration_heterogeneous_tuple
for value in (1, "two"):  # error: this operation needs a fixed type. Use separate variables for different types
    print(value)
    print(type(value).__name__)

#--- deepcopy_explicit_memo
from copy import deepcopy
x = [1]
memo: dict[int, list[int]] = {}
y = deepcopy(x, memo)  # error: deepcopy requires an implicit memo or literal None

#--- deepcopy_live_resource
from copy import deepcopy
with open('input.txt') as f:
    x = deepcopy([f])  # error: deepcopy requires a closed container graph with atomic keys and supported leaf types

#--- deepcopy_declared_cycle
from copy import deepcopy
x: list[int] = []
x.append(x)  # error: expected int, got list[int]
y = deepcopy(x)

#--- shadowed_namedtuple_factory
from collections import namedtuple

def call(namedtuple: int):  # error: rebinding a builtin, definition, or imported module is unsupported
    return namedtuple("Point", "x y")

call(5)

#--- namedtuple_factory_typed_call
from collections import namedtuple

def point():
    return namedtuple("Point", "x y")

def value(n: int) -> int:
    return n

print(point(), value("wrong"))  # error: [invalid-argument-type] Argument to function `value` is incorrect

#--- namedtuple_duplicate_field
from collections import namedtuple
Pair = namedtuple("Pair", "x x")  # error: invalid or repeated namedtuple name or field

#--- namedtuple_private_field
from collections import namedtuple
Pair = namedtuple("Pair", "_x")  # error: invalid or repeated namedtuple name or field

#--- namedtuple_missing_argument
from collections import namedtuple
Pair = namedtuple("Pair", "x y")
print(Pair(1))  # error: missing namedtuple field argument

#--- namedtuple_repeated_argument
from collections import namedtuple
Pair = namedtuple("Pair", "x")
print(Pair(1, x=2))  # error: multiple values for namedtuple field

#--- namedtuple_readonly_field
from collections import namedtuple
Pair = namedtuple("Pair", "x")
p = Pair(1)
p.x = 2  # error: field access requires a fixed class instance

#--- namedtuple_wrong_annotated_class
from collections import namedtuple
A = namedtuple("A", "x")
B = namedtuple("B", "x")
def f() -> A:  # error: inferred value must be an instance of the annotated namedtuple
    return B(1)
print(f().x)

#--- counter_wrong_key
from collections import Counter
c = Counter[int]()
c.update(['str'])  # error: expected int, got str

#--- counter_wrong_count
from collections import Counter
c = Counter({'key': 'not an int'})  # error: expected int, got str

#--- counter_wrong_generic
from collections import Counter
c = Counter[bytes]()  # error: Counter keys must be str or int

#--- counter_plain_dict
from collections import Counter
c: Counter[str] = {'key': 1}  # error: expected Counter[str], got dict[str, int]

#--- counter_schema
from collections import Counter
from dataclasses import dataclass
from imre.json import decode
@dataclass
class Box:
    counts: Counter[str]  # error: JSON schemas require ordinary dictionaries
box = decode("{}", Box)

#--- set_copy_wrong_element
original = {1, 2}
values: set[str] = set(original)  # error: expected set[str], got set[int]

#--- set_bool_annotation
values: set[bool] = set()  # error: set elements must be int, str, bytes, Path, or immutable scalar tuples

#--- set_bool_literal
values = {True, False}  # error: set elements must be int, str, bytes, Path, or immutable scalar tuples

#--- set_bool_int_literal
values: set[int] = {1, True}  # error: expected int, got bool

#--- set_mixed_literal
values: set[int] = {1, "one"}  # error: expected int, got str

#--- set_list_elements
values: set[list[int]] = set()  # error: set elements must be int, str, bytes, Path, or immutable scalar tuples

#--- set_mutable_tuple_elements
values: set[tuple[int, list[int]]] = set()  # error: set elements must be int, str, bytes, Path, or immutable scalar tuples

#--- set_optional_elements
values: set[int | None] = set()  # error: set elements must be int, str, bytes, Path, or immutable scalar tuples

#--- set_none_elements
values: set[None] = set()  # error: set elements must be int, str, bytes, Path, or immutable scalar tuples

#--- set_nominal_elements
class Item:
    name: str
    def __init__(self, name: str) -> None:
        self.name = name
values: set[Item] = set()  # error: set elements must be int, str, bytes, Path, or immutable scalar tuples

#--- set_recursive_nominal_elements
class Node:
    children: set["Node"]  # error: set elements must be int, str, bytes, Path, or immutable scalar tuples
    def __init__(self, children: set["Node"]) -> None:
        self.children = children

#--- set_wrong_add
values: set[str] = {"one"}
values.add(1)  # error: expected str, got int

#--- set_wrong_alias_add
values: set[str] = {"one"}
alias = values
alias.add(1)  # error: expected str, got int

#--- set_bool_int_add
values: set[int] = {1}
values.add(True)  # error: expected int, got bool

#--- set_wrong_discard
values = {"one"}
values.discard(1)  # error: expected str, got int

#--- set_bool_int_discard
values = {1}
values.discard(True)  # error: expected int, got bool

#--- set_wrong_membership
values = {"one"}
print(1 in values)  # error: expected str, got int

#--- set_bool_int_membership
values = {1}
print(True in values)  # error: expected int, got bool

#--- set_add_arity
values = {1}
values.add(2, 3)  # error: add: supported set methods are add(value), discard(value), update(other_set) and intersection(iterable)

#--- set_discard_arity
values = {1}
values.discard()  # error: discard: supported set methods are add(value), discard(value), update(other_set) and intersection(iterable)

#--- set_update_mismatched
values = {1}
values.update({"two"})  # error: expected int, got str

#--- set_update_iterable
values = {1}
values.update([2])  # error: expected set[int], got list[int]

#--- set_update_arity
values = {1}
values.update({2}, {3})  # error: update: supported set methods are add(value), discard(value), update(other_set) and intersection(iterable)

#--- set_add_keyword
values = {1}
values.add(element=2)  # error: keyword arguments are unsupported for this builtin

#--- set_copy_wrong_return
def copy_names(values: set[int]) -> set[str]:
    return values.copy()  # error: [invalid-return-type] Return type does not match returned value

copy_names({1})

#--- set_pop_wrong_return
def take(values: set[int]) -> str:
    return values.pop()  # error: [invalid-return-type] Return type does not match returned value

take({1})

#--- set_remove_wrong_return
def take(values: set[int]) -> int:
    return values.remove(1)  # error: [invalid-return-type] Return type does not match returned value

take({1})

#--- set_union_mismatched_keys
values = {1} | {"two"}  # error: expected int, got str

#--- dict_keys_union_mismatched
values = {"one": 1}.keys() | {2: "two"}.keys()  # error: expected str, got int

#--- defaultdict_requires_factory
from collections import defaultdict
a: defaultdict[str, list[int]] = defaultdict()  # error: only defaultdict(list) with a typed list value is supported

#--- defaultdict_other_factory
from collections import defaultdict
a: defaultdict[str, list[int]] = defaultdict(set)  # error: only defaultdict(list) with a typed list value is supported

#--- defaultdict_ambiguous
from collections import defaultdict
a = defaultdict(list)  # error: cannot infer defaultdict(list) key and item types. Annotate with defaultdict[Key, list[Item]]
print(len(a))

#--- defaultdict_inferred_wrong_entry
from collections import defaultdict
a = defaultdict(list)
a[1].append("x")
a[2].append(3)  # error: expected str, got int

#--- defaultdict_wrong_value
from collections import defaultdict
a: defaultdict[str, int] = defaultdict(list)  # error: defaultdict requires a typed list value

#--- defaultdict_plain_dict
from collections import defaultdict
a: defaultdict[str, list[int]] = dict()  # error: expected defaultdict[str, list[int]], got dict[str, list[int]]

#--- defaultdict_wrong_entry
from collections import defaultdict
a: defaultdict[str, list[int]] = defaultdict(list)
a["a"].append("bad")  # error: expected int, got str

#--- set_mixed_equality
left = {1}
right = {"1"}
print(left == right)  # error: expected set[int], got set[str]

#--- set_subset_comparison
left = {1}
right = {1, 2}
print(left < right)  # error: unsupported comparison for these types

#--- set_index
values = {1}
print(values[0])  # error: indexing requires a typed list or fixed tuple

#--- set_index_write
values = {1}
values[0] = 2  # error: indexed assignment requires a mutable typed list or dictionary

#--- set_first_class_iterator
values = {1}
iterator = iter(values)  # error: iter requires a supported iterator

#--- set_first_class_enumerate
values = {1}
iterator = enumerate(values)  # error: iterator values require an immediate for, comprehension, list, sum, any, or all consumer

#--- set_optional_receiver
def add(values: set[int] | None) -> None:
    values.add(1)  # error: add has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- set_optional_membership
def has(values: set[int] | None) -> bool:
    return 1 in values  # error: membership requires a concrete dictionary or set

#--- set_maybe_unbound_target
def last(values: set[int]) -> int:
    for value in values:
        pass
    return value  # error: local may be uninitialized on this path

#--- set_optional_target_invalidates_fact
def use(values: set[int] | None, sources: list[set[int] | None]) -> None:
    if values is not None:
        for values in sources:
            print(len(values))  # error: len has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- set_optional_loop_backedge
def use(values: set[int] | None) -> None:
    if values is not None:
        for index in {1, 2}:
            print(len(values))  # error: len has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
            values = None

#--- set_optional_loop_exit
def use(values: set[int] | None) -> None:
    if values is not None:
        for index in {1}:
            values = None
        print(len(values))  # error: len has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- dict_empty_wrong_context
values: set[int] = {}  # error: expected set[int], got dict[int, int]

#--- dict_empty_constructor_without_context
values = dict()  # error: an empty dictionary requires a concrete dict[K, V] context

#--- dict_bool_key_annotation
values: dict[bool, int] = {}  # error: dictionary keys must be int, str, bytes, Path, or immutable scalar tuples

#--- dict_list_key_annotation
values: dict[list[int], int] = {}  # error: dictionary keys must be int, str, bytes, Path, or immutable scalar tuples

#--- dict_mutable_tuple_key_annotation
values: dict[tuple[int, list[int]], int] = {}  # error: dictionary keys must be int, str, bytes, Path, or immutable scalar tuples

#--- dict_mixed_literal_keys
values: dict[int, int] = {1: 2, "one": 3}  # error: expected int, got str

#--- dict_mixed_literal_values
values: dict[int, int] = {1: 2, 3: "four"}  # error: expected int, got str

#--- dict_bool_int_literal_values
values: dict[int, int] = {1: 2, 3: True}  # error: expected int, got bool

#--- dict_wrong_key_write
values: dict[str, int] = {}
values[1] = 2  # error: expected str, got int

#--- dict_bool_int_key_write
values: dict[int, int] = {}
values[True] = 2  # error: expected int, got bool

#--- dict_bool_int_key_read
values = {1: 2}
print(values[True])  # error: expected int, got bool

#--- dict_bool_int_membership
values = {1: 2}
print(True in values)  # error: expected int, got bool

#--- dict_wrong_key_delete
values = {1: 2}
del values["one"]  # error: expected int, got str

#--- dict_wrong_value_write
values: dict[str, int] = {"one": 1}
values["one"] = "two"  # error: expected int, got str

#--- dict_wrong_alias_write
values: dict[str, int] = {"one": 1}
alias = values
alias["one"] = False  # error: expected int, got bool

#--- dict_wrong_nested_alias_write
values: dict[str, list[int]] = {"row": [1]}
alias = values["row"]
alias.append("bad")  # error: expected int, got str

#--- dict_wrong_get_default
values = {"one": 1}
print(values.get("one", "wrong"))  # error: expected int, got str

#--- dict_bool_int_get_default
values = {"one": 1}
print(values.get("one", True))  # error: expected int, got bool

#--- dict_none_get_wrong_default
values: dict[str, None] = {"none": None}
values.get("none", 1)  # error: expected None, got int

#--- dict_get_wrong_key
values = {"one": 1}
values.get(1)  # error: expected str, got int

#--- dict_popitem_with_arg
values = {"x": 1}
values.popitem(1)  # error: dict.popitem() takes no arguments

#--- dict_popitem_keyword
values = {"x": 1}
values.popitem(last=True)  # error: keyword arguments are unsupported for this builtin

#--- dict_get_wrong_arity
values = {"one": 1}
values.get("one", 2, 3)  # error: supported dictionary methods are clear(), copy(), update(), get(key[, default]), pop(key[, default]), popitem() on plain dictionaries, loop-head items(), and keys() in a key union

#--- dict_get_keyword
values = {"one": 1}
values.get("one", default=2)  # error: keyword arguments are unsupported for this builtin

#--- dict_get_without_narrowing
values = {"one": 1}
required: int = values.get("one")  # error: expected int, got int | None

#--- dict_get_repeated_call_narrowing
values = {"one": 1}
if values.get("one") is not None:
    required: int = values.get("one")  # error: expected int, got int | None

#--- dict_optional_element_without_narrowing
values: dict[str, int | None] = {"one": 1}
required: int = values["one"]  # error: expected int, got int | None

#--- dict_optional_receiver
def show(values: dict[int, int] | None) -> None:
    print(values[1])  # error: indexing requires a typed list or fixed tuple

#--- dict_string_augmented_assignment
values = {1: "one"}
values[1] += "two"  # error: augmented items require int or float storage

#--- dict_items_arguments
values = {"one": 1}
for key, value in values.items(1):  # error: dict.items() takes no arguments
    pass

#--- dict_first_class_iterator
values = {"one": 1}
iterator = iter(values)  # error: iter requires a supported iterator

#--- dict_wrong_items_target
values = {"one": 1}
for key, value, extra in values.items():  # error: unpacking target has the wrong number of fields
    pass

#--- dict_invariant_values
def use(values: dict[str, int | None]) -> None:
    values["none"] = None
values: dict[str, int] = {"one": 1}
use(values)  # error: expected dict[str, int | None], got dict[str, int]

#--- dict_class_cycle
class Node:  # error: cyclic heap types are unsupported; class fields must form an acyclic ownership graph
    edges: dict[str, "Node"]
    def __init__(self, edges: dict[str, "Node"]) -> None:
        self.edges = edges

#--- dict_optional_class_cycle
class Node:  # error: cyclic heap types are unsupported; class fields must form an acyclic ownership graph
    edges: dict[int, "Node | None"]
    def __init__(self, edges: dict[int, "Node | None"]) -> None:
        self.edges = edges

#--- iteration_maybe_unbound_target
def last(values: list[int]) -> int:
    for item in values:
        pass
    return item  # error: local may be uninitialized on this path

#--- iteration_maybe_unbound_enumerate_target
def last(values: list[str]) -> str:
    for index, item in enumerate(values):
        pass
    return item  # error: local may be uninitialized on this path

#--- iteration_maybe_unbound_tuple_target
def last(values: list[tuple[int, str]]) -> int:
    for number, name in values:
        pass
    return number  # error: local may be uninitialized on this path

#--- iteration_target_type_mismatch
value: str = "text"
for value in [1]:  # error: expected str, got int
    pass

#--- iteration_tuple_target_arity
for first, second in [(1, 2, 3)]:  # error: unpacking target has the wrong number of fields
    pass

#--- iteration_range_tuple_target
for (value,) in range(2):  # error: range target must be a name
    pass

#--- iteration_optional_iterable
def show(values: list[int] | None) -> None:
    for value in values:  # error: iteration requires a concrete list, dictionary, set, string, bytes, or range
        print(value)

#--- iteration_enumerate_wrong_start
for index, value in enumerate([1], "bad"):  # error: expected int, got str
    pass

#--- iteration_enumerate_bool_start
for index, value in enumerate([1], True):  # error: expected int, got bool
    pass

#--- iteration_enumerate_arity
for index, value in enumerate([1], 0, 1):  # error: enumerate requires an iterable and an optional positional integer start
    pass

#--- iteration_enumerate_keyword
for index, value in enumerate([1], start=2):  # error: enumerate requires an iterable and an optional positional integer start
    pass

#--- iteration_enumerate_escapes
iterator = enumerate([1])  # error: iterator values require an immediate for, comprehension, list, sum, any, or all consumer

#--- iteration_nested_wrong_arity
first, (second, third) = (1, ("two",))  # error: unpacking target has the wrong number of fields

#--- iteration_repeated_name_type_mismatch
same: int
same, same = (1, "two")  # error: expected int, got str

#--- iteration_rhs_precedes_target_declaration
first, second = (1, first)  # error: cannot resolve the value of "first" at this read

#--- iteration_nested_rhs_precedes_target_declaration
first, (second, third) = (1, (2, first))  # error: cannot resolve the value of "first" at this read

#--- iteration_optional_target_invalidates_fact
def show(value: int | None, values: list[int | None]) -> None:
    if value is not None:
        for value in values:
            required: int = value  # error: expected int, got int | None

#--- iteration_optional_tuple_target_invalidates_fact
def show(value: int | None, values: list[tuple[int | None, int]]) -> None:
    if value is not None:
        for value, index in values:
            required: int = value  # error: expected int, got int | None

#--- iteration_optional_unpacking_backedge
def show(value: int | None) -> None:
    if value is not None:
        for index in [1, 2]:
            required: int = value  # error: expected int, got int | None
            value, index = (None, index)

#--- iteration_optional_nested_unpacking_backedge
def show(value: int | None) -> None:
    if value is not None:
        for index in [1, 2]:
            required: int = value  # error: expected int, got int | None
            index, (value, again) = (index, (None, True))

#--- annotated_mixed_elements
values: list[str] = ["text", 1]  # error: expected str, got int

#--- concat_mixed_lists
values = [1] + ["text"]  # error: expected list[int], got list[str]

#--- wrong_string_append
values: list[str] = []
values.append(1)  # error: expected str, got int

#--- wrong_string_replace
values: list[str] = ["x"]
values[0] = False  # error: expected str, got bool

#--- bool_is_not_int
values: list[bool] = []
values.append(1)  # error: expected bool, got int

#--- int_is_not_bool
values: list[int] = []
values.append(True)  # error: expected int, got bool

#--- wrong_alias_append
values: list[str] = []
alias = values
alias.append(1)  # error: expected str, got int

#--- wrong_nested_alias_write
rows: list[list[str]] = [["x"]]
alias = rows[0]
alias[0] = 1  # error: expected str, got int

#--- wrong_nested_append
rows: list[list[str]] = []
rows.append([1])  # error: expected str, got int

#--- wrong_empty_context
def values() -> list[str]:
    return [[], []]  # error: expected str, got list[int]

#--- invariant_lists
def append_none(values: list[str | None]) -> None:
    values.append(None)
values: list[str] = ["x"]
append_none(values)  # error: expected list[str | None], got list[str]

#--- wrong_nominal_element
class Item:
    name: str
    def __init__(self, name: str) -> None:
        self.name = name

class Other:
    name: str
    def __init__(self, name: str) -> None:
        self.name = name
items: list[Item] = []
items.append(Other("same layout"))  # error: expected main.Item, got main.Other

#--- wrong_nominal_alias
class Item:
    name: str
    def __init__(self, name: str) -> None:
        self.name = name

items: list[Item] = [Item("x")]
alias = items
alias[0] = "wrong"  # error: expected main.Item, got str

#--- variable_tuple_index
pair: tuple[str, int] = ("x", 1)
index = 0
print(pair[index])  # error: a runtime tuple index requires one concrete element type

#--- tuple_mutation
pair: tuple[str, int] = ("x", 1)
pair[0] = "y"  # error: indexed assignment requires a mutable typed list or dictionary

#--- tuple_alias_mutation
pair: tuple[str, int] = ("x", 1)
alias = pair
alias[-1] = 2  # error: indexed assignment requires a mutable typed list or dictionary

#--- tuple_positive_bounds
pair: tuple[str, int] = ("x", 1)
print(pair[2])  # error: tuple index is out of bounds

#--- tuple_negative_bounds
pair: tuple[str, int] = ("x", 1)
print(pair[-3])  # error: tuple index is out of bounds

#--- wrong_tuple_return
def pair() -> tuple[str, int]:
    return (1, "x")  # error: expected str, got int

#--- optional_field_without_narrowing
class Item:
    name: str
    def __init__(self, name: str) -> None:
        self.name = name

def show(item: Item | None) -> None:
    print(item.name)  # error: field access requires a fixed class instance
show(None)

#--- optional_element_without_narrowing
class Item:
    name: str
    def __init__(self, name: str) -> None:
        self.name = name

items: list[Item | None] = [None]
print(items[0].name)  # error: field access requires a fixed class instance

#--- optional_wrong_argument
def show(value: str | None) -> None:
    pass
show(1)  # error: expected str, got int

#--- optional_rebind_invalidates_narrowing
class Item:
    name: str
    def __init__(self, name: str) -> None:
        self.name = name

def show(item: Item | None) -> None:
    if item is not None:
        item = None
        print(item.name)  # error: field access requires a fixed class instance
show(Item("x"))

#--- optional_or_true_has_no_fact
def use(value: int | None, flag: bool) -> int:
    if value is not None or flag:
        return value  # error: expected int, got int | None
    return 0
use(None, True)

#--- optional_and_false_has_no_fact
def use(value: int | None, flag: bool) -> int:
    if value is None and flag:
        return 0
    return value  # error: expected int, got int | None
use(None, False)

#--- optional_boolean_fact_does_not_escape
def use(value: int | None) -> int:
    positive = value is not None and value > 0
    return value  # error: expected int, got int | None
use(None)

#--- optional_for_backedge
def use(value: int | None) -> None:
    if value is not None:
        for index in range(2):
            required: int = value  # error: expected int, got int | None
            value = None
use(1)

#--- optional_while_backedge
def use(value: int | None) -> None:
    if value is not None:
        index = 0
        while index < 2:
            required: int = value  # error: expected int, got int | None
            value = None
            index += 1
use(1)

#--- optional_while_condition_backedge
def use(value: int | None) -> None:
    if value is not None:
        while value > 0:  # error: expected int | None, got int
            value = None
use(1)

#--- optional_nested_branch_backedge
def use(value: int | None) -> None:
    if value is not None:
        for index in range(2):
            required: int = value  # error: expected int, got int | None
            if index == 0:
                value = None
use(1)

#--- optional_nested_loop_backedge
def use(value: int | None) -> None:
    if value is not None:
        for outer in range(2):
            required: int = value  # error: expected int, got int | None
            for inner in range(1):
                value = None
use(1)

#--- optional_for_exit
def use(value: int | None) -> int:
    if value is not None:
        for index in range(1):
            value = None
        return value  # error: expected int, got int | None
    return 0
use(1)

#--- optional_while_exit
def use(value: int | None) -> int:
    while value is not None:
        value = None
    return value + 1  # error: arithmetic requires int or float operands
use(1)

#--- optional_guarded_subscript
def use(values: list[int | None]) -> int:
    if values[0] is not None:
        return values[0]  # error: expected int, got int | None
    return 0
use([1])

#--- list_class_cycle
class Node:  # error: cyclic heap types are unsupported; class fields must form an acyclic ownership graph
    children: list["Node"]
    def __init__(self, children: list["Node"]) -> None:
        self.children = children

#--- tuple_class_cycle
class Node:  # error: cyclic heap types are unsupported; class fields must form an acyclic ownership graph
    edge: tuple["Node", int]
    def __init__(self, edge: tuple["Node", int]) -> None:
        self.edge = edge

#--- optional_class_cycle
class Node:  # error: cyclic heap types are unsupported; class fields must form an acyclic ownership graph
    edge: "Node | None"
    def __init__(self, edge: "Node | None") -> None:
        self.edge = edge

#--- nested_container_class_cycle
class Node:  # error: cyclic heap types are unsupported; class fields must form an acyclic ownership graph
    edges: list[tuple[list["Node"], int]]
    def __init__(self, edges: list[tuple[list["Node"], int]]) -> None:
        self.edges = edges
