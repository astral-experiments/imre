# Compare closed-program signature inference and its exact-type boundaries.

#--- optional_unchecked_loop
#: raises TypeError
def f():
    i = None
    for i, item in enumerate(range(0)): pass
    return i + 1
f()

#--- inferred_failure
#: raises ValueError
def parse(value):
    print("before conversion")
    return int(value)
print(parse("bad"))

#--- mixed_list_bucket
d = {}
d["x"] = []
d["x"].append("first")
alias = d["x"]
alias.append(9)  # error: expected str, got int

#--- optional_mixed_loop
def f():
    i = None
    for i, x in enumerate(["one"]): pass  # error: expected None, got int. Annotate "i" at its definition to allow both types, or use separate variables
    for j, i in enumerate(["one"]): pass
    print(i)
f()

#--- handler_may_return
import sys
def stop(flag):
    if flag:
        return
    sys.exit(1)
def f():
    try:
        value = int("bad")
    except Exception:
        stop(True)
    print(value)  # error: local may be uninitialized on this path
f()

#--- mixed_intersection
KNOWN = {"a"}
def matches(rows) -> list[str]:
    words = set()
    for row in rows:
        fields = row.split()
        if fields:
            words.add(fields[-1])
    alias = words
    alias.add(9)  # error: this operation needs a fixed type. Use separate variables for different types
    return sorted(words & KNOWN)
print(matches(["a"]))

#--- conflicting_returns
def choose(flag: bool):  # error: inferred returns require one supported exact or nullable type
    if flag:
        return 1
    return "one"
choose(True)

#--- mixed_appends
items = []
items.append("one")
items.append(2)  # error: this operation needs a fixed type. Use separate variables for different types

#--- conflicting_row_writes
def row(text):
    return text.split()
def collect(text):
    rows = []
    rows.append(row(text))
    rows.append([1])  # error: this operation needs a fixed type. Use separate variables for different types
collect("a b")

#--- annotated_extend
def collect(text):
    fields: list[int] = []
    fields.extend(text.partition(":"))  # error: expected int, got str
collect("a:b")

#--- typed_empty_caller
def count(items):
    return len(items)
numbers: list[int] = []
count(numbers)
count(["one"])  # error: expected int, got str

#--- live_loop_rebind
def f(xs: list[str]) -> None:
    x = 1
    for x in xs:  # error: expected int, got str. Annotate "x" at its definition to allow both types, or use separate variables
        print(x)
    print(x)
f([])

#--- annotated_loop_rebind
def f(xs: list[str]) -> None:
    x: int = 1
    for x in xs:  # error: expected int, got str
        print(x)
f([])

#--- finally_loop_rebind
def f(xs: list[str]) -> None:
    x = 1
    try:
        for x in xs:  # error: expected int, got str. Annotate "x" at its definition to allow both types, or use separate variables
            print(x)
    finally:
        print(x)
f([])

#--- captured_loop_rebind
def f() -> None:
    x = 1
    it = (str(x) + "!" for i in range(3))
    for x in it:  # error: expected int, got str. Annotate "x" at its definition to allow both types, or use separate variables
        print(x)
f()

#--- dead_mixed_append
items = []
items.append(1)
if False:
    items.append("one")  # error: this operation needs a fixed type. Use separate variables for different types

#--- aliased_append
items = []
alias = items
items.append("one")
alias.append(2)  # error: this operation needs a fixed type. Use separate variables for different types

#--- inferred_dict_alias
d = {}
alias = d
d["x"] = 1
alias["y"] = "two"  # error: this operation needs a fixed type. Use separate variables for different types

#--- inferred_dict_mixed_keys
d = dict()
d["x"] = 1
d[0] = 2  # error: this operation needs a fixed type. Use separate variables for different types

#--- inferred_dict_mixed_set
d = dict()
d[1] = set()
d[1].add("a")
d[1].add(3)  # error: expected str, got int

#--- unused_parameter
def unused(value) -> None:  # error: cannot infer parameter "value". Add an annotation or a concrete direct call
    pass

#--- unused_parameter_body_constraint
def unused(value):  # error: cannot infer parameter "value". Add an annotation or a concrete direct call
    return value + 1

#--- unused_keyword_parameter
def unused(*, value):  # error: cannot infer parameter "value". Add an annotation or a concrete direct call
    return 1

#--- conflicting_scalar_calls
def identity(value):
    return value
identity(1)
identity("one")  # error: parameter 'value' of 'identity' needs one native type across calls (expected int, got str). Use the same type at every call or split the implementation

#--- conflicting_unused_parameter
def ignore(value):
    pass
ignore(1)
ignore("one")  # error: parameter 'value' of 'ignore' needs one native type across calls (expected int, got str). Use the same type at every call or split the implementation

#--- bool_is_not_int
def identity(value):
    return value
identity(True)
identity(1)  # error: parameter 'value' of 'identity' needs one native type across calls (expected bool, got int). Use the same type at every call or split the implementation

#--- conflicting_default
def identity(value=1):
    return value
identity("one")  # error: parameter 'value' of 'identity' needs one native type across calls (expected int, got str). Use the same type at every call or split the implementation

#--- conflicting_bool_default
def identity(value=False):
    return value
identity(1)  # error: parameter 'value' of 'identity' needs one native type across calls (expected bool, got int). Use the same type at every call or split the implementation

#--- dead_conflicting_call
def identity(value):
    return value
identity(1)
if False:
    identity("one")  # error: parameter 'value' of 'identity' needs one native type across calls (expected int, got str). Use the same type at every call or split the implementation

#--- conflicting_method_calls
class Cell:
    value: int
    def __init__(self, value):
        self.value = value
    def take(self, value):
        pass
cell = Cell(1)
cell.take(1)
cell.take(False)  # error: parameter 'value' of 'take' needs one native type across calls (expected int, got bool). Use the same type at every call or split the implementation

#--- conflicting_items_consumer_calls
class Box:
    marker: int
    def __init__(self, marker: int) -> None:
        self.marker = marker
    def items(self, value):
        return [value]
box = Box(1)
first = [*box.items(2)]
second = [*box.items("wrong")]  # error: parameter 'value' of 'items' needs one native type across calls (expected int, got str). Use the same type at every call or split the implementation

#--- conflicting_container_calls
def first(values):
    return values[0]
first([1])
first(["one"])  # error: expected int, got str

#--- explicit_none_default
def take(value: None = None):
    return value
take("word")  # error: expected None, got str

#--- explicit_parameter_contract
def identity(value: int):
    return value
identity("one")  # error: expected int, got str

#--- explicit_return_contract
def identity(value) -> int:
    return value  # error: expected int, got str
identity("one")

#--- unused_explicit_return_contract
def unused() -> int:
    return "one"  # error: expected int, got str

#--- unused_dynamic_body
def unused():
    if False:
        eval("1")  # error: builtins.eval cannot execute Python source at runtime. Define the handlers as Python functions and select one by name
    return 1

#--- annotated_append
items: list[int] = []
items.append("one")  # error: expected int, got str

#--- reassigned_layout
items = []
items = [1]  # error: expected str, got int
items.append("one")

#--- mutable_default
def take(values=[]):  # error: defaults must be int, float, bool, str, bytes, or None literals; numbers may have one sign
    return len(values)
take()

#--- unknown_value
def identity(value):
    return value
identity(missing)  # error: cannot resolve the value of "missing" at this read

#--- missing_argument
def identity(value):
    return value
identity()  # error: missing required argument "value"

#--- unknown_keyword
def identity(value):
    return value
identity(other=1)  # error: unexpected keyword argument "other"

#--- direct_cycle
def recurse(value):  # error: cannot infer function return type. Add a return annotation
    return recurse(value)
recurse(1)

#--- mutual_cycle
def first(value):  # error: cannot infer function return type. Add a return annotation
    return second(value)
def second(value):
    return first(value)
first(1)

#--- inferred_constructor_field_contract
class Cell:
    value: int
    def __init__(self, value):
        self.value = value  # error: expected int, got str
Cell("one")

#--- inferred_constructor_returns_value
class Cell:
    value: int
    def __init__(self):
        self.value = 1
        return 1  # error: __init__ must contain only straight-line local and self.field assignments, assertions, docstrings, or pass
Cell()

#--- conflicting_reexports
from helper import identity
from facade import identity as alias
identity(1)
alias("one")  # error: parameter 'value' of 'identity' needs one native type across calls (expected int, got str). Use the same type at every call or split the implementation
#+++ helper.py
def identity(value):
    return value
#+++ facade.py
from helper import identity

#--- unused_imported_ambiguity
from helper import known
print(known())
#+++ helper.py
def known():
    return 1
def unused(value):  # error: cannot infer parameter "value". Add an annotation or a concrete direct call
    return 1

#--- returned_keyword_contract
from supplier import project
def take(value: int) -> int:
    return value
print(take(project(1, selected="wrong")))
import opcode  # error: imports must precede executable module statements
#+++ supplier.py
def project(first, *, selected):
    return selected

#--- unused_imported_invalid_body
from helper import known
print(known())
#+++ helper.py
def known():
    return 1
def unused():
    return eval("1")  # error: builtins.eval cannot execute Python source at runtime. Define the handlers as Python functions and select one by name
