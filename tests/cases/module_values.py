# Compare fixed module values and ordered initialization with CPython.

#--- early_branch_read
def read() -> str:
    return VALUE
BEFORE = read()  # error: this statement may read "VALUE" before its module assignment runs
if BEFORE:
    VALUE = "yes"
else:
    VALUE = "no"
def last() -> None:
    pass

#--- incomplete_branch_value
import sys
if len(sys.argv) > 1:
    VALUE = "yes"
def read() -> str:
    return VALUE  # error: cannot determine an initial value for global "VALUE". Initialize it with a top-level `VALUE = ...` assignment
print(read())

#--- branch_layout_conflict
import sys
if len(sys.argv) > 1:
    VALUE = "yes"
else:
    VALUE = 42
def read() -> str:
    return VALUE  # error: [invalid-return-type] Return type does not match returned value
print(read())

#--- metadata_local_before_import
import importlib.metadata as info
def lookup() -> str:
    result = info.version('example')  # error: "info" may be read before it is assigned
    import importlib.metadata as info
    return result
print(lookup())

#--- early_namedtuple_imported
import library
#+++ library.py
from collections import namedtuple
def early() -> str:
    return Late("before").value
VALUE = early()  # error: this statement may read "Late" before its module assignment runs
Late = namedtuple("Late", "value")

#--- early_builtin_shadow_in_callback
def relay(label: str) -> None:
    print(label)
relay('before')  # error: this statement may use "print" before the definition on line 4 runs
def print(label: str) -> None:
    pass
relay('after')

#--- entry_call_before_definition
VALUE = make()  # error: this statement may use "make" before the definition on line 2 runs
def make() -> int:
    return 1

#--- entry_early_read
def read() -> int:
    return SECOND
FIRST = read()  # error: this statement may read "SECOND" before its module assignment runs
SECOND = 2

#--- premature_local_read
def submit():
    global state
    state = 'sent'
def retry():
    print(state)  # error: "state" may be read before it is assigned
    state = 'queued'
state = 'draft'
submit()
retry()

#--- entry_early_write
def reset():
    global count
    count = 0
reset()  # error: this statement may update "count" before its module assignment runs
count = 1

#--- walrus_updates_global_in_entry
def current() -> str: return latest
latest = 'Draft'
rendered = [(latest := title) for title in ['Review', 'Release']]  # error: this target cannot update shared global "latest". Use a separate `latest = value` statement to update the global, or choose a different name for a local
print(rendered, current())

#--- walrus_updates_global_in_function
def render(titles: list[str]) -> list[str]:
    global latest
    return [(latest := title) for title in titles]  # error: this target cannot update shared global "latest". Use a separate `latest = value` statement to update the global, or choose a different name for a local
latest = 'Draft'
print(render(['Review', 'Release']), latest)

#--- global_handler_with_local_in_body
status = 0
def report():
    if False:
        global status
    try:
        raise ValueError('failed')
    except ValueError as status:  # error: this target cannot update shared global "status". Use a separate `status = value` statement to update the global, or choose a different name for a local
        print(status, [status for status in (1, 2)])
report()

#--- global_without_initializer
def current() -> str: return latest  # error: cannot determine an initial value for global "latest". Initialize it with a top-level `latest = ...` assignment
def update(title: str):
    global latest
    latest = title
print(current())

#--- loop_overwrites_docstring
"""Original title"""
def title(): return __doc__
for __doc__ in ('Draft', 'Release'): pass  # error: this target cannot update shared global "__doc__". Use a separate `__doc__ = value` statement to update the global, or choose a different name for a local
print(title())

#--- comprehension_overwrites_docstring
"""Original title"""
titles = [(__doc__ := title) for title in ('Draft', 'Release')]  # error: this target cannot update shared global "__doc__". Use a separate `__doc__ = value` statement to update the global, or choose a different name for a local
print(titles, __doc__)

#--- early_class_entry_enum
from enum import StrEnum
def read() -> str:
    return Later.ITEM.value
VALUE = read()  # error: this statement may use "Later" before the definition on line 5 runs
class Later(StrEnum):
    ITEM = "item"
print(VALUE)

#--- early_class_imported_comprehension
import library
#+++ library.py
from dataclasses import dataclass
def read() -> list[bool]:
    return [isinstance(item, Later) for item in range(2)]
VALUE = read()  # error: this statement may use "Later" before the definition on line 5 runs
@dataclass
class Later:
    value: int

#--- early_class_imported_pattern
import library
#+++ library.py
from dataclasses import dataclass
def matches(item: int) -> bool:
    match item:
        case Later():
            return True
    return False
def relay() -> bool:
    return matches(1)
VALUE = relay()  # error: this statement may use "Later" before the definition on line 10 runs
@dataclass
class Later:
    value: int

#--- entry_import_after_computation
VALUE = 1 + 2
import os  # error: imports must precede executable module statements
def last() -> None:
    pass

#--- uninitialized_rebinding
import library
#+++ library.py
VALUE: int = VALUE + 1  # error: module value is not initialized on this path
VALUE = 2

#--- annotation_without_initializer
import library
#+++ library.py
VALUE: int  # error: module values require an initializer

#--- direct_early_read
import library
#+++ library.py
FIRST = SECOND  # error: module value is not initialized on this path
SECOND = 2

#--- early_function_read
import library
#+++ library.py
def read() -> int:
    return VALUE
FIRST = read()  # error: this statement may read "VALUE" before its module assignment runs
VALUE = 2

#--- transitive_early_read
import library
#+++ library.py
def read() -> int:
    return VALUE
def relay() -> int:
    return read()
FIRST = relay()  # error: this statement may read "VALUE" before its module assignment runs
VALUE = 2

#--- comprehension_early_read
import library
#+++ library.py
def read() -> list[int]:
    return [VALUE for index in range(2)]
FIRST = read()  # error: this statement may read "VALUE" before its module assignment runs
VALUE = 2

#--- constructor_early_read
import library
#+++ library.py
class Reader:
    value: int
    def __init__(self) -> None:
        self.value = VALUE
FIRST = Reader()  # error: this statement may read "VALUE" before its module assignment runs
VALUE = 2

#--- method_early_read
import library
#+++ library.py
class Reader:
    value: int
    def __init__(self) -> None:
        self.value = 0
    def read(self) -> int:
        return VALUE
INSTANCE = Reader()
FIRST = INSTANCE.read()  # error: this statement may read "VALUE" before its module assignment runs
VALUE = 2

#--- call_before_definition
import library
#+++ library.py
VALUE = make()  # error: this statement may use "make" before the definition on line 2 runs
def make() -> int:
    return 1

#--- transitive_late_definition
import library
#+++ library.py
def first() -> int:
    return second()
VALUE = first()  # error: this statement may use "second" before the definition on line 4 runs
def second() -> int:
    return 1

#--- wrong_annotation
import library
#+++ library.py
VALUE: int = "wrong"  # error: expected int, got str

#--- wrong_mutation
import library
#+++ library.py
VALUES: dict[str, int] = {"a": 1}
def change() -> None:
    VALUES["a"] = "wrong"  # error: expected int, got str

#--- wrong_global_rebinding
import library
#+++ library.py
VALUE: int = 1
def change() -> None:
    global VALUE
    VALUE = "wrong"  # error: expected int, got str

#--- qualified_wrong_type
import library
library.VALUE = True  # error: expected int, got bool
#+++ library.py
VALUE: int = 1

#--- conditional_export
from library import VALUE  # error: module "library" has no static binding "VALUE"
#+++ library.py
if True:
    VALUE = 1
