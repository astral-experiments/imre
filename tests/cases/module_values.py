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

#--- annotation_without_initializer
import library
#+++ library.py
VALUE: int  # error: module values require an initializer

#--- direct_early_read
import library
#+++ library.py
FIRST = SECOND  # error: module value is not initialized on this path
SECOND = 2

#--- comprehension_early_read
import library
#+++ library.py
def read() -> list[int]:
    return [VALUE for index in range(2)]
FIRST = read()  # error: this statement may read "VALUE" before its module assignment runs
VALUE = 2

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

#--- early_namedtuple_imported
import library
#+++ library.py
from collections import namedtuple
def early() -> str:
    return Late("before").value
VALUE = early()  # error: this statement may read "Late" before its module assignment runs
Late = namedtuple("Late", "value")
