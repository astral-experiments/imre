# Compare closed module graphs against CPython and exercise rejected import boundaries.

#--- conditional
if False:
    import math
print('done')

#--- parameter_function_shadow
from helper import f
def g(f: int) -> int:
    return f
print(g(7))
#+++ helper.py
def f(value: int) -> int:
    return value + 1

#--- class_initializer_calls_after_import
import scores
print(scores.First.value, scores.read())
#+++ scores.py
from math import floor
def read():
    def score(): return floor(1.8)
    try: return score()
    except NameError: return -1
class First:
    value = read()

#--- explicit_field_skips_factory_and_conversion
from config import Build, Defaults
print(Defaults.size, len(Build().target.data), Build({'id': 2}).target.data['id'])
#+++ artifacts.py
from dataclasses import dataclass, field
@dataclass(frozen=True)
class Artifact:
    data: dict[str, int] = field(default_factory=dict)
#+++ config.py
from dataclasses import dataclass, field
import artifacts
@dataclass(frozen=True)
class Build:
    target: artifacts.Artifact = field(default_factory=lambda: Artifact())
    def __post_init__(self) -> None:
        if isinstance(self.target, dict):
            object.__setattr__(self, 'target', Artifact(data=self.target))
class Defaults:
    size = len(Build(artifacts.Artifact({'id': 3})).target.data)
from artifacts import Artifact

#--- published_child_before_reexport
import pkg
print(pkg.bridge.label)
#+++ pkg/__init__.py
from . import bridge
from . import feature
#+++ pkg/bridge.py
import pkg.feature
label = pkg.feature.__name__
#+++ pkg/feature.py


#--- explicit_child_with_package_hook
import plugins.ext
#+++ plugins/__init__.py
import sys
def disabled(name: str): return 'disabled'
if len(sys.argv) == 1:
    __getattr__ = disabled
#+++ plugins/ext/__init__.py
from . import __version__
print('loaded ext', __version__.number)
#+++ plugins/ext/__version__.py
number = '0.1'

#--- explicit_child_overrides_builtin_attribute
import pkg.__subclasshook__
from pkg import __subclasshook__ as child
print(pkg.__subclasshook__.protocol, child.__name__)
#+++ pkg/__init__.py

#+++ pkg/__subclasshook__.py
protocol = 'Reader'

#--- class_method_hides_import
from helper import ord
class Width:
    @staticmethod
    def ord(s: str) -> int: return len(s)
    chars = ord(s='é')
print(Width.chars, ord('é'))
#+++ helper.py
def ord(s: str) -> int: return len(s.encode())

#--- override_module_metadata
import jobs
def main():
    jobs.describe()
    print(__package__)
__package__ = 'runner'
main()
#+++ jobs/defaults.py
DESCRIPTION = 'Runtime settings'
#+++ jobs/__init__.py
"""Job defaults."""
from .defaults import DESCRIPTION
print(__package__, __doc__)
def describe(): print(__package__, __doc__)
__package__ = 'runner.jobs'
__doc__ = DESCRIPTION

#--- imported_encoding
from helper import f
print(f(2))
#+++ helper.py
# coding: latin1
def f(value: int) -> int:
    return value + 1

#--- unreached_initializer_local
import child
print('after child')
#+++ child.py
for item in range(0):
    pass
print('started')
raise SystemExit(0)
print(item)

#--- bisect_native_integer_tuples
from bisect import bisect_left, bisect_right
from collections import namedtuple

Row = namedtuple("Row", "left right")


def search(values: tuple[int, ...], needle: int) -> None:
    print(bisect_left(values, needle), bisect_right(values, needle))
    print(
        bisect_left(values, needle, 0, -1),
        bisect_right(values, needle, lo=0, hi=None, key=None),
    )


search((), 0)
search(tuple([-2**100, 1, 2, 2, 2**100]), 2)
search(tuple([-2**100, 1, 2, 2, 2**100]), 2**100)
search(Row(1, 3), 2)

#--- definition_after_execution
from helper import f
def scale(value: int) -> int: return value * 7 + 3
print(scale(f(2)))
def bound(value: int) -> int: return scale(value)
print(bound(f(3)))
#+++ helper.py
def f(value: int) -> int:
    return value + 1

#--- class_after_execution
value = 1
print(value)
class Box:
    field = value
value = 2
print(Box.field, value)

#--- imported_tabs
from helper import f
print(f(2))
#+++ helper.py
def f(value: int) -> int:
	return value

#--- inspect_shadow
from inspect import f
print(f(2))
#+++ inspect.py
def f(value: int) -> int:
    return value + 1

#--- locale_typed_char_max
from _locale import CHAR_MAX
def typed(n: int) -> int: return n
def unused() -> int: return typed(1)
print(CHAR_MAX)

#--- imported_leading_method_mixin
from helper import Methods
class Storage:
    def __init__(self, n: int): self.number = n
    def value(self) -> int: return self.number
class Child(Methods, Storage):
    def total(self) -> int: return super().extra() + super().value()
item = Child(5)
print(item.total())
print(isinstance(item, Methods))
print(isinstance(item, Storage))
#+++ helper.py
OFFSET = 7
class Methods:
    def extra(self) -> int: return OFFSET

#--- imported_method_mixin
from helper import Methods
OFFSET = 200
class Storage:
    def __init__(self, value: int): self.value = value
    def common(self) -> int: return self.value
class Child(Storage, Methods): pass
class Override(Child):
    def extra(self) -> int: return 12
def via(m: Methods) -> int: return m.common() + m.extra()
print(via(Child(4)))
print(via(Override(4)))
print(issubclass(Override, Methods))
#+++ helper.py
OFFSET = 7
class Methods(object):
    def common(self) -> int: return 99
    def extra(self) -> int: return OFFSET

#--- entry_module_attribute_guard
import feature
if not feature.available:
    raise ValueError('guard fired')
def value() -> int:
    print('initializer')
    return 17
after = value()
def read() -> int:
    return after
print(read())
#+++ feature.py
import sys
available = 'deny' not in sys.argv
print('feature loaded')

#--- initializing_child_after_reexport
import banner
import pkg.middle
print(pkg.middle.answer)
#+++ banner/__init__.py
from .version import version
#+++ banner/version.py
version = 1
#+++ pkg/__init__.py

#+++ pkg/middle/__init__.py
import pkg.middle.leaf as first
answer = first.value
#+++ pkg/middle/leaf.py
value = 37

#--- reexported_child_module
import pkg.middle.last as alias
from pkg.middle.last import answer
print(alias.answer)
print(answer)
#+++ pkg/__init__.py
from .middle import middle
#+++ pkg/middle/__init__.py
from .. import alternate as middle
#+++ pkg/middle/last.py
answer = 41
#+++ pkg/alternate/__init__.py
from . import last
#+++ pkg/alternate/last.py
answer = 73

#--- unused_glob_module
import glob
def weight(n: int) -> int: return n * 3 + 2
print(weight(13))

#--- struct_clearcache_evaluates_rejected_arguments
from struct import _clearcache
def touch(n: int) -> int:
    print(n)
    return n
try:
    _clearcache(touch(1), key=touch(2))
except TypeError as exc:
    print(str(exc))

#--- struct_clearcache_with_typed_call
import struct
from struct import _clearcache as clear
from scores import take
assert struct._clearcache() is None and clear() is None
print(take(6))
#+++ scores.py
def take(value: int) -> int: return value + 1

#--- namespace_package
import package.child
from package.nested import sibling
print(package.child.f())
print(sibling.read())
#+++ package/child.py
def f() -> int:
    return 41
#+++ package/nested/sibling.py
from ..child import f
def read() -> int:
    return f() + 1

#--- project_typing_module
import typing
print(typing.value())
#+++ typing.py
def value() -> int:
    return 1

#--- ready_function_in_cycle
from pkg.parent import observed
print(observed)
#+++ pkg/__init__.py

#+++ pkg/parent.py
def increment(n: int) -> int:
    return n + 1
from . import child
observed = child.result
#+++ pkg/child.py
from .parent import increment
result = increment(41)

#--- published_function_in_cycle
from pkg import use
print(use(15))
#+++ pkg/__init__.py
from .origin import deliver as selected
from .child import use
#+++ pkg/child.py
from . import selected as held
def use(n: int) -> int: return held(n)
#+++ pkg/origin.py
def deliver(n: int) -> int: return n + 2

#--- published_class_in_cycle
import pkg
#+++ pkg/__init__.py
from .api import Item as Published
from .api import Item as Published, child
#+++ pkg/api/__init__.py
from .origin import Item
#+++ pkg/api/origin.py
class Item:
    def read(self) -> int:
        return 7
#+++ pkg/api/child.py
from pkg import Published
from .origin import Item
print(Published is Item, Published().read())

#--- child_export_shadows_module
import package
from package import token
import package.token as alias
from package.token import number as direct
print(package.token)
print(token)
print(alias)
print(direct)
#+++ package/__init__.py
from .token import number as token
#+++ package/token.py
number = 42

#--- partial_child_shared_storage
import pkg.parent
#+++ pkg/__init__.py

#+++ pkg/parent.py
shared = [1]
from . import child
print(shared[-1])
#+++ pkg/child.py
from . import parent as first
from . import parent as second
print(first is second)
first.shared.append(42)
print(second.shared[-1])

#--- cast_mutable
from typing import cast as view
def fresh() -> list[int]:
    print("create")
    return [1]
values = view("list[int]", fresh())
view("list[int]", values).append(7)
print(values[1])

#--- type_aliases
from pathlib import Path
from types_used import Name, named, mode, leaf
data = named(Name("alias"))
print(data[0])
print(data[1])
print(mode("read"))
print(leaf(Path("one/two")))
#+++ types_used.py
from typing import NewType, TYPE_CHECKING
if TYPE_CHECKING:
    import pathlib as p
    from typing import Literal
    Mode = Literal["read", "write"]
Name = NewType("Name", str)
Pair = tuple[Name, int]
def named(value: Name) -> Pair:
    return value, 7
def mode(value: "Mode") -> str:
    return value
def leaf(value: "p.Path") -> str:
    return value.name

#--- inferred_signature
from helper import f
print(f(2))
#+++ helper.py
def f(value):
    return value

#--- library_effect
from helper import f
print(f(2))
#+++ helper.py
print(7)
def f(value: int) -> int:
    return value + 1

#--- library_state
from helper import f, values
print(f(values[0]))
#+++ helper.py
values = [1]
def f(value: int) -> int:
    return value + 1

#--- package_effect
import package
#+++ package/__init__.py
print(1)

#--- module_expression_before_import
from provider import seen
print(seen)
#+++ state.py
values: list[int] = []
#+++ provider.py
from state import values
values.append(7)
from observer import seen
#+++ observer.py
from state import values
seen = values[0]

#--- active_library_else
from helper import f
print(f(2))
#+++ helper.py
def f(value: int) -> int:
    return value + 1
if __name__ == "__main__":
    print(1)
else:
    print(2)

#--- module_literal_before_import
from parentlib import labels
from visitorlib import shared
print(labels is shared)
print(labels[-1])
#+++ parentlib.py
labels = ["one", "two", "three", "four"]
def expose() -> list[str]:
    return labels
import visitorlib
#+++ visitorlib.py
from parentlib import expose
shared = expose()
shared.append("visited")

#--- literal_entry_prefix
"""A command-line tool."""
from __future__ import absolute_import, division, print_function, with_statement, unicode_literals
__all__ = ("main",)
from helper import f
template = "{}: {}"
import math
def main():
    rows = []
    for key in ["a", "b"]:
        rows.append([key, __all__[0]])
    print(rows)
    print(template.format(f(2), math.sqrt(9.0)))
main()
#+++ helper.py
print("initialized")
def f(value: int) -> int:
    return value + 1

#--- ordered_library_effects
from pkg.parent import value
print(value)
#+++ pkg/__init__.py

#+++ pkg/parent.py
print("parent prefix")
from . import child
print("parent suffix")
value = child.value
#+++ pkg/child.py
print("child init")
value = 42

#--- delayed_cached_alias
from pkg.parent import read
print(read())
#+++ pkg/__init__.py

#+++ pkg/child.py
print("child once")
def f(value: int) -> int:
    return value + 1
#+++ pkg/parent.py
from . import child
def read() -> int:
    return late(41)
print("before alias")
from .child import f as late

#--- guard_before_import
import pkg.guard
#+++ pkg/__init__.py

#+++ pkg/guard.py
if __name__ != "pkg.guard":
    raise ValueError("wrong module")
from . import child
#+++ pkg/child.py
print("child initialized")

#--- listdir_fd
import os as fs
fs.listdir(3)  # error: os.listdir requires a fixed text or bytes path, or None. File descriptors are unsupported

#--- bisect_accelerator_shadow
import bisect  # error: standard-library shadowing is unsupported: "_bisect"
print(bisect.bisect_right([1, 2, 2], 2))
#+++ _bisect.py
def bisect_right(a, x): return 1234

#--- concurrent_initialization
import concurrent.futures  # error: concurrent.futures requires runtime import initialization

#--- unused_optional_import
import helper  # error: helper.py:1:1: Imre: optional imports have no native lowering
#+++ helper.py
try:
    import sys
except ImportError:
    sys = None

#--- optional_from_import
try:  # error: optional imports have no native lowering
    from os.path import basename
except ImportError:
    basename = None

#--- wildcard_import
from helper import *  # error: wildcard imports require runtime binding
#+++ helper.py
def f(value: int) -> int:
    return value + 1

#--- wraps_preserves_imported_return
from functools import wraps
import scores
def wrapper(func):
    @wraps(func)
    def invoke(): return func()
    return invoke
result = wrapper(scores.measure)
print(result(), result.__name__, result.__doc__, result.__wrapped__ is scores.measure)
#+++ scores.py
def measure() -> int:
    return 'bad'  # error: expected int, got str

#--- futures_does_not_activate_unused_calendar
import features  # error: features.py:2:1: Imre: concurrent.futures requires runtime import initialization
def scale(x: float) -> float: return 1.5 * x
print(scale(2.5))
#+++ features.py
import calendar
import concurrent.futures

#--- futures_requires_initializer
from concurrent.futures import Future  # error: concurrent.futures requires runtime import initialization
print(7)

#--- unused_source_loader_preserves_typed_call
from importlib.abc import SourceLoader as Loader
from scores import take
def unused() -> int: return take('x')  # error: expected int, got str
print(take(7))
#+++ scores.py
def take(value: int) -> int: return value

#--- unused_reload_preserves_typed_call
from importlib import reload
from scores import take
def unused() -> int: return take('x')  # error: expected int, got str
print(take(7))
#+++ scores.py
def take(value: int) -> int: return value

#--- reload_needs_a_module_object
import importlib, scores
def unused() -> None: importlib.reload(scores)  # error: importlib.reload has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
print(scores.take(7))
#+++ scores.py
def take(value: int) -> int: return value

#--- decimal_float_preserves_typed_call
from decimal import Decimal
def convert(value: Decimal) -> float: return float(value)
def typed(n: int) -> int: return n
def unused() -> int: return typed('wrong')  # error: expected int, got str
print(convert(Decimal('1.25')))

#--- clock_lookup_preserves_typed_call
import time
def f(value: int) -> int:
    return value + 1
f('wrong')  # error: expected int, got str
print(getattr(time, 'monotonic_ns')())

#--- unused_strptime_preserves_typed_call
from time import strptime
def f(value: int) -> int:
    return value + 1
f('wrong')  # error: expected int, got str

#--- frozen_importer_preserves_typed_call
from importlib.machinery import FrozenImporter
from scores import take
if False: FrozenImporter.find_spec('stat')
print(take('x'))  # error: expected int, got str
#+++ scores.py
def take(value: int) -> int: return value

#--- builtin_importer_preserves_typed_call
from importlib.machinery import BuiltinImporter
from scores import take
if False: BuiltinImporter.find_spec('errno')
print(take('x'))  # error: expected int, got str
#+++ scores.py
def take(value: int) -> int: return value

#--- methodcaller_preserves_typed_call
from operator import methodcaller
def typed(n: int) -> int: return n
print(methodcaller('upper')('ok'))
typed('wrong')  # error: expected int, got str

#--- unused_is_tracked_preserves_typed_call
from gc import is_tracked
def f(value: int) -> int:
    return value + 1
f('wrong')  # error: expected int, got str

#--- later_is_tracked_preserves_missing_argument
from gc import is_tracked
def f(value: int) -> int:
    return value + 1
f()  # error: missing required argument "value"
print(is_tracked([]))

#--- unused_isclose_preserves_typed_call
from math import isclose
def typed(n: int) -> int: return n
typed('wrong')  # error: expected int, got str

#--- isclose_call_preserves_typed_call
from math import isclose
def typed(n: int) -> int: return n
print(isclose(1, 1))
typed('wrong')  # error: expected int, got str

#--- unused_float_info_preserves_typed_call
from sys import float_info
def typed(n: int) -> int: return n
typed('wrong')  # error: expected int, got str

#--- float_info_field_preserves_typed_call
from sys import float_info
def typed(n: int) -> int: return n
print(float_info.mant_dig)
typed('wrong')  # error: expected int, got str

#--- generator_local_keeps_typed_call
from helper import values, typed
print(next(values()))
typed('wrong')  # error: expected int, got str
#+++ helper.py
def values():
    def pair(left, right): return left + right
    yield pair(2, 3)
def typed(n: int) -> int: return n

#--- leading_mixin_preserves_assignment_check
from helper import invalid
class Methods:
    def extra(self) -> int: return 1
class Storage:
    def __init__(self, n: int): self.x = n
class Child(Methods, Storage): pass
print(Child(3).extra())
#+++ helper.py
def invalid() -> int:
    value: int = 'wrong'  # error: expected int, got str
    return value

#--- second_base_has_storage
class Left:
    def __init__(self, x: int): self.left = x
class Right:
    def __init__(self, y: int): self.right = y
class Both(Left, Right): pass  # error: multiple independent base classes are unsupported

#--- math_lcm_preserves_typed_call
from math import lcm
def typed(n: int) -> int: return n
print(lcm(6, 10))
typed('wrong')  # error: expected int, got str

#--- math_constants_preserve_typed_call
from math import e, inf, nan, pi, tau
def typed(value: int) -> int: return value
print(inf, pi)
typed('wrong')  # error: expected int, got str

#--- inspect_isdatadescriptor_preserves_typed_call
from inspect import isdatadescriptor
def typed(n: int) -> int: return n
print(isdatadescriptor(property()))
typed('wrong')  # error: expected int, got str

#--- inspect_classify_class_attrs_preserves_typed_call
from inspect import classify_class_attrs
class Subject: pass
def typed(n: int) -> int: return n
classify_class_attrs(Subject)
typed('wrong')  # error: expected int, got str

#--- urlopen_keeps_typed_call_check
from urllib.request import urlopen
def typed(n: int) -> int: return n
print(urlopen('data:,hello').read())
print(typed('wrong'))  # error: expected int, got str

#--- locale_char_max_keeps_unused_function_checked
from _locale import CHAR_MAX
def typed(n: int) -> int: return n
def unused() -> int: return typed('wrong')  # error: expected int, got str
print(CHAR_MAX)

#--- locale_formatting_keeps_earlier_function_checked
def typed(n: int) -> int: return n
def unused() -> int: return typed('wrong')  # error: expected int, got str
from _locale import CHAR_MAX
from locale import format_string
print(format_string('%d', CHAR_MAX))

#--- unused_randbytes_preserves_typed_call
from random import randbytes
def typed(n: int) -> int: return n
typed('wrong')  # error: expected int, got str

#--- email_message_from_bytes_preserves_typed_call
from email import message_from_bytes
def typed(n: int) -> int: return n
message_from_bytes(b'body')
typed('wrong')  # error: expected int, got str

#--- randbytes_call_preserves_typed_call
from random import randbytes
def typed(n: int) -> int: return n
randbytes(5)
typed('wrong')  # error: expected int, got str

#--- fma_preserves_typed_arguments
from math import fma
def typed(n: int) -> int: return n
fma(1.0, 2.0, 3.0)
typed('wrong')  # error: expected int, got str

#--- function_wildcard
def invalid():
    from helper import *  # error: SyntaxError: import * only allowed at module level
#+++ helper.py
def f(value: int) -> int:
    return value + 1

#--- warning_scope_keeps_call_contracts
import warnings
def identity(n: int) -> int: return n
with warnings.catch_warnings(record=True):
    identity('wrong')  # error: [invalid-argument-type] Argument to function `identity` is incorrect

#--- class_wildcard
class Invalid:
    from helper import *  # error: SyntaxError: import * only allowed at module level
#+++ helper.py
def f(value: int) -> int:
    return value + 1

#--- unused_resource_reader_keeps_return_check
from importlib.readers import MultiplexedPath
def wrong() -> int: return 'bad'  # error: expected int, got str
wrong()

#--- glob_preserves_typed_call
import glob
from scores import score
print(glob.translate('*.py'), score)
#+++ scores.py
def take(n: int) -> int: return 7
score = take('x')  # error: expected int, got str

#--- type_checking_only_export
from helper import token  # error: module "helper" has no static binding "token"
#+++ helper.py
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    token = 3

#--- weakref_of_imported_value_struct
from records import Point
from weakref import ref  # error: unsupported sealed standard-library export weakref.ref
ref(Point(1.0))
#+++ records.py
from imre import struct as layout
@layout
class Point:
    x: float

#--- deque_repr_checks_receiver_expression
from collections import deque
def queue(n: int) -> int:
    return n
deque.__repr__(queue('wrong'))  # error: expected int, got str

#--- shutdown_keeps_checked_initializer
from logging import shutdown as finish
result = finish()
invalid: int = 'wrong'  # error: expected int, got str
print(invalid)

#--- shutdown_with_supplied_weak_refs_requires_object_imports
import logging, weakref
handler = logging.NullHandler()
logging.shutdown(handlerList=[weakref.ref(handler)])  # error: native lowering of logging.shutdown supports only the no-argument form

#--- saved_deque_repr_keeps_checked_calls
from collections import deque
def identity(n: int) -> int:
    return n
render = deque.__repr__
render(deque([1]))
identity('wrong')  # error: expected int, got str

#--- handler_names_preserves_assignment
from logging import getHandlerNames
def run() -> None:
    names = getHandlerNames()
    print('handler' in names)
    value: int = 'wrong'  # error: expected int, got str
    print(value)
run()

#--- pkgutil_resolve_name_preserves_checked_calls
from pkgutil import resolve_name
def take(n: int) -> int:
    return n
print(resolve_name('builtins:int'), take('wrong'))  # error: expected int, got str

#--- platform_iot_preserves_checked_calls
import helper
def typed(value: int) -> int:
    return value + 1
print(helper.win32_is_iot(), typed('wrong'))  # error: expected int, got str
#+++ helper.py
from platform import win32_is_iot

#--- unused_queue_listener_preserves_assignment
from logging.handlers import QueueListener
def run() -> None:
    value: int = 'wrong'  # error: expected int, got str
    print(value)
run()

#--- saved_queue_handler_preserves_checked_calls
from logging.handlers import QueueHandler as Handler
def take(n: int) -> None:
    print(n)
def run() -> None:
    constructor = Handler
    print(constructor.__name__)
    take('wrong')  # error: expected int, got str
run()

#--- unused_chdir_preserves_checked_calls
from os import chdir
def path(n: int) -> int:
    return n
path('wrong')  # error: expected int, got str

#--- posix_chdir_checks_path
from posix import chdir as cd
def path(n: int) -> int:
    return n
cd(path=path('wrong'))  # error: expected int, got str

#--- captured_chdir_keeps_callback_checks
from os import chdir
def path(n: int) -> int:
    return n
move = chdir
move('.')
path('wrong')  # error: expected int, got str

#--- captured_chdir_checks_nested_missing_argument
from os import chdir
def path(n: int) -> str:
    return '.'
move = chdir
move(path())  # error: [missing-argument] No argument provided for required parameter `n` of function `path`

#--- captured_chdir_checks_user_keyword
from os import chdir
def path(n: int = 0) -> int:
    return n
move = chdir
move('.')
path(typo=1)  # error: unexpected keyword argument "typo"

#--- captured_chdir_preserves_callable_parameter
from os import chdir
from typing import Callable
def invoke(cb: Callable[[int], int]) -> int:
    move = chdir
    move('.')
    return cb('wrong')  # error: expected int, got str
def identity(n: int) -> int:
    return n
print(invoke(identity))

#--- chdir_keeps_subsequent_checks
import os
def path(n: int) -> int:
    return n
os.chdir('.')
path('wrong')  # error: expected int, got str

#--- struct_clearcache_preserves_typed_call
from struct import _clearcache as clear
from scores import take
def unused() -> int: return take('x')  # error: expected int, got str
clear()
#+++ scores.py
def take(value: int) -> int: return value

#--- unready_partial_function
import pkg.parent  # error: pkg/parent.py:3:1: Imre: pkg/child.py:1:1: Imre: module "pkg.parent" has no static binding "later"
#+++ pkg/__init__.py

#+++ pkg/parent.py
def ready() -> int:
    return 1
from . import child
def later() -> int:
    return 42
#+++ pkg/child.py
from .parent import later
print(later())

#--- unready_partial_attribute
import pkg.parent
#+++ pkg/__init__.py

#+++ pkg/parent.py
from . import child
def later(n: int) -> int:
    return n + 1
#+++ pkg/child.py
from . import parent
print(parent.later(41))  # error: this statement may use "later" before the definition at pkg/parent.py:2 runs

#--- partial_child_custom_getattr
import pkg.http  # error: pkg/http.py:1:1: Imre: pkg/child.py:1:1: Imre: cannot resolve "pkg.http" without calling the package's __getattr__
#+++ pkg/__init__.py
def __getattr__(name: str) -> str:
    print(name)
    return "custom"
#+++ pkg/http.py
import pkg.child as child
#+++ pkg/child.py
from . import http as partial
print("child finished")

#--- package_hook_can_hide_child
from plugins import ext  # error: cannot resolve "plugins.ext" without calling the package's __getattr__
#+++ plugins/__init__.py
import sys
def disabled(name: str): return 'disabled'
if len(sys.argv) == 1:
    __getattr__ = disabled
#+++ plugins/ext/__init__.py
from . import __version__
print('loaded ext', __version__.number)
#+++ plugins/ext/__version__.py
number = '0.1'

#--- from_import_checks_module_path
from plugin import version  # error: from-import checks "plugin" for __path__, which may call the module's __getattr__
print(version)
#+++ plugin.py
version = 3
def __getattr__(name: str) -> int:
    print('missing', name)
    return 0

#--- builtin_attribute_hides_child
from pkg import __repr__  # error: "__repr__" is a builtin module attribute of "pkg", so this from-import cannot select "pkg.__repr__"
#+++ pkg/__init__.py

#+++ pkg/__repr__.py
print('loaded formatter')

#--- unpublished_class_in_same_fromlist
import pkg  # error: pkg/__init__.py:1:1: Imre: pkg/api/child.py:1:1: Imre: cyclic import through "pkg"
#+++ pkg/__init__.py
from .api import Item as Published, child
#+++ pkg/api/__init__.py
from .origin import Item
#+++ pkg/api/origin.py
class Item:
    pass
#+++ pkg/api/child.py
from pkg import Published

#--- decorated_partial_function
import pkg.parent  # error: pkg/parent.py:5:1: Imre: pkg/child.py:1:1: Imre: cyclic import through "pkg.parent"
#+++ pkg/__init__.py

#+++ pkg/parent.py
from functools import cache
@cache
def earlier() -> int:
    return 42
from . import child
#+++ pkg/child.py
from .parent import earlier
print(earlier())

#--- partial_source_value
import pkg.parent  # error: pkg/parent.py:2:1: Imre: pkg/child.py:1:1: Imre: cyclic import through "pkg.parent"
#+++ pkg/__init__.py

#+++ pkg/parent.py
answer = 42
from . import child
#+++ pkg/child.py
from .parent import answer
print(answer)

#--- private_textwrap_module
import __imre_textwrap_wrapper__  # error: the private textwrap implementation is not an importable module

#--- private_textwrap_helper
from textwrap import _chunk_text  # error: unsupported sealed standard-library export textwrap._chunk_text

#--- unsupported_stdlib
import turtle  # error: unsupported standard-library import "turtle" (local shadowing is disabled)

#--- html_unescape
from html import unescape  # error: unsupported standard-library import "html.unescape" (local shadowing is disabled)

#--- html_qualified_unescape
import html as h
h.unescape('&amp;')  # error: unsupported module member `html.unescape`

#--- html_unescape_value
import html as h
unescape = h.unescape  # error: unsupported module member `html.unescape`

#--- html_parser
import html.parser  # error: unsupported standard-library import "html.parser" (local shadowing is disabled)

#--- missing
import missing_dependency  # error: cannot resolve first-party module "missing_dependency" under .

#--- dynamic
__import__("helper")  # error: __import__ has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
#+++ helper.py
def f(value: int) -> int:
    return value + 1

#--- unused_import_builtin_keeps_checked_import
__import__("helper")  # error: __import__ has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
if False:
    unused = __import__
#+++ helper.py
def f(value: int) -> int:
    return value + 1

#--- nested
def f() -> None:
    import math  # error: unsupported statement in the Imre subset
f()

#--- conditional_missing_export
from helper import chosen  # error: module "helper" has no static binding "chosen"
#+++ helper.py
if False:
    def chosen():
        return 1

#--- conditional_uninitialized_export
from helper import selected  # error: module "helper" has no static binding "selected"
#+++ helper.py
if True:
    selected: int
else:
    selected = 1

#--- inspect_descriptor_doc_preserves_typed_call
from inspect import getdoc, ismemberdescriptor
def typed(n: int) -> int: return n
getdoc(int)
ismemberdescriptor(int)
typed('wrong')  # error: expected int, got str

#--- float_fromhex_preserves_uncalled_argument_check
def typed(n: int) -> int: return n
def helper() -> float: return float.fromhex('0x1p0')
def unused() -> int: return typed('wrong')  # error: expected int, got str

#--- namedtuple_descriptor_preserves_typed_call
from collections import namedtuple
Point = namedtuple('Point', 'x y')
field = Point.x
def typed(n: int) -> int: return n + 1
typed('wrong')  # error: [invalid-argument-type] Argument to function `typed` is incorrect

#--- namedtuple_descriptor_shadowed_by_parameter
from collections import namedtuple
Point = namedtuple('Point', 'x y')
def read(Point: int) -> int: return Point.x  # error: rebinding a builtin, definition, or imported module is unsupported
print(read(5))

#--- namedtuple_descriptor_shadowed_by_comprehension_target
from collections import namedtuple
Point = namedtuple('Point', 'x')
print([1 for _ in [0] if Point.x for Point in [3]])  # error: comprehension local may be uninitialized on this path

#--- namedtuple_module_shadowed_by_parameter
import points
def read(points: int) -> int: return points.Point.x  # error: rebinding a builtin, definition, or imported module is unsupported
print(read(5))
#+++ points.py
from collections import namedtuple
Point = namedtuple('Point', 'x y')

#--- unused_bad_type
from helper import f
print(f(2))
#+++ helper.py
def f(value: int) -> int:
    return value + 1
def unused() -> int:
    return "wrong"  # error: expected int, got str

#--- unused_traceback_import
import helper
#+++ helper.py
import traceback as tb
def bad() -> int:
    return 'wrong'  # error: expected int, got str

#--- unused_traceback_formatter
from helper import bad
print(bad())
#+++ helper.py
from traceback import format_exc
def bad() -> int:
    return 'wrong'  # error: expected int, got str

#--- traceback_print_list_preserves_typed_call
from traceback import print_list
def typed(n: int) -> int: return n
print_list([])
typed('wrong')  # error: expected int, got str

#--- live_traceback_and_invalid_return
from helper import bad, render
print(render())
print(bad())
#+++ helper.py
import traceback as tb
def render():
    return tb.format_exc()
def bad() -> int:
    return 'wrong'  # error: [invalid-return-type] Return type does not match returned value

#--- unused_lzma_exports_preserve_typed_call
from lzma import decompress, LZMAError, FORMAT_AUTO, FORMAT_XZ, FORMAT_ALONE
def typed(n: int) -> int: return n
typed('wrong')  # error: expected int, got str

#--- lzma_decompress_preserves_typed_call
from lzma import decompress
def typed(n: int) -> int: return n
decompress(b']\x00\x00\x80\x00\xff\xff\xff\xff\xff\xff\xff\xff\x00\x83\xff\xfb\xff\xff\xc0\x00\x00\x00')
typed('wrong')  # error: expected int, got str

#--- unused_unsupported
from helper import f
print(f(2))
#+++ helper.py
def f(value: int) -> int:
    return value + 1
def unused() -> int:
    return eval("1")  # error: builtins.eval cannot execute Python source at runtime. Define the handlers as Python functions and select one by name

#--- inactive_guard
from helper import f
print(f(2))
#+++ helper.py
def f(value: int) -> int:
    return value + 1
if __name__ == "__main__":
    eval("1")  # error: builtins.eval cannot execute Python source at runtime. Define the handlers as Python functions and select one by name

#--- wrong_imported_argument
from helper import f
print(f("wrong"))  # error: expected int, got str
#+++ helper.py
def f(value: int) -> int:
    return value + 1

#--- cycle
import first  # error: first.py:1:1: Imre: second.py:1:1: Imre: cyclic import through "first" (the entry module cannot import itself)
#+++ first.py
import second
#+++ second.py
import first

#--- relative_beyond_root
from .helper import f  # error: relative import goes beyond the first-party package root
#+++ helper.py
def f(value: int) -> int:
    return value + 1

#--- parameter_module_shadow
import helper
def f(helper: int) -> int:  # error: rebinding a builtin, definition, or imported module is unsupported
    return helper
#+++ helper.py
def f(value: int) -> int:
    return value + 1

#--- local_module_shadow
import helper
def g() -> None:
    helper = 1  # error: rebinding a builtin, definition, or imported module is unsupported
#+++ helper.py
def f(value: int) -> int:
    return value + 1

#--- local_function_shadow
from helper import f
def g() -> None:
    f = 1  # error: rebinding a builtin, definition, or imported module is unsupported
#+++ helper.py
def f(value: int) -> int:
    return value + 1

#--- module_rebinding
from helper import f
def f(value: int) -> int:  # error: static binding "f" cannot be rebound
    return value
#+++ helper.py
def f(value: int) -> int:
    return value + 1

#--- child_reexport_keeps_call_diagnostic
from pkg import label
import scores
from importlib import import_module
print(import_module(label))
#+++ pkg/__init__.py
from .label import label
#+++ pkg/label.py
label = 'version'
#+++ scores.py
def take(x: int) -> int: return x
def unused() -> int: return take('x')  # error: expected int, got str

#--- cached_target_early_alias
import pkg.parent
#+++ pkg/__init__.py

#+++ pkg/child.py
def f(value: int) -> int:
    return value + 1
#+++ pkg/parent.py
from . import child
value = late(1)  # error: this statement may use "late" before the import on line 3 runs
from .child import f as late

#--- default_factory_before_import
from config import Build, Defaults
print(Defaults.size, len(Build().target.data), Build({'id': 2}).target.data['id'])
#+++ artifacts.py
from dataclasses import dataclass, field
@dataclass(frozen=True)
class Artifact:
    data: dict[str, int] = field(default_factory=dict)
#+++ config.py
from dataclasses import dataclass, field
import artifacts
@dataclass(frozen=True)
class Build:
    target: artifacts.Artifact = field(default_factory=lambda: Artifact())
    def __post_init__(self) -> None:
        if isinstance(self.target, dict):
            object.__setattr__(self, 'target', Artifact(data=self.target))
class Defaults:  # error: this statement may use "Artifact" before the import on line 11 runs
    size = len(Build().target.data)
from artifacts import Artifact

#--- field_conversion_before_import
from config import Build, Defaults
print(Defaults.size, len(Build().target.data), Build({'id': 2}).target.data['id'])
#+++ artifacts.py
from dataclasses import dataclass, field
@dataclass(frozen=True)
class Artifact:
    data: dict[str, int] = field(default_factory=dict)
#+++ config.py
from dataclasses import dataclass, field
import artifacts
@dataclass(frozen=True)
class Build:
    target: artifacts.Artifact = field(default_factory=lambda: Artifact())
    def __post_init__(self) -> None:
        if isinstance(self.target, dict):
            object.__setattr__(self, 'target', Artifact(data=self.target))
class Defaults:  # error: this statement may use "Artifact" before the import on line 11 runs
    size = len(Build({'id': 1}).target.data)
from artifacts import Artifact

#--- copy_before_asdict_import
from dataclasses import dataclass
from typing import Self
@dataclass(frozen=True)
class Options:
    jobs: int = 1
    def copy(self, **changes) -> Self:
        return type(self)(**{**asdict(self), **changes})
class Defaults: jobs = Options().copy(jobs=2).jobs  # error: this statement may use "asdict" before the import on line 9 runs
from dataclasses import asdict
print(Defaults.jobs)

#--- cached_target_early_alias_through_function
import pkg.parent
#+++ pkg/__init__.py

#+++ pkg/child.py
def f(value: int) -> int:
    return value + 1
#+++ pkg/parent.py
from . import child
def read() -> int:
    return late(1)
value = read()  # error: this statement may use "late" before the import on line 5 runs
from .child import f as late

#--- unpublished_child_attribute
import pkg.child
#+++ pkg/__init__.py

#+++ pkg/other.py

#+++ pkg/child.py
import pkg
def f(value: int) -> int:
    return value + 1
observed = pkg.child.f(1)  # error: this statement may use "pkg.child" before the module finishes importing
from . import other

#--- entry_reads_late_intrinsic
__all__ = ("A",)
import sys
def read(): return math.pi
class A:  # error: this statement may use "math" before the import on line 6 runs
    value = read()
import math
print(A.value)

#--- intrinsic_changes_between_calls
import scores
print(scores.First.value, scores.read())
#+++ scores.py
def read(): return complex(1.8)
class First:  # error: this statement may use "complex" before the import on line 4 runs
    value = read()
from math import floor as complex

#--- class_initializer_calls_before_import
import scores
print(scores.First.value, scores.read())
#+++ scores.py
def read():
    def score(): return floor(1.8)
    try: return score()
    except NameError: return -1
class First:  # error: this statement may use "floor" before the import on line 7 runs
    value = read()
from math import floor

#--- module_loaded_before_alias
import backend
import config
print(config.Summary.label)
#+++ backend.py
def text(): return 'ready'
#+++ config.py
def report(): return ops.text()
class Summary: label = report()  # error: this statement may use "ops" before the import on line 3 runs
import backend as ops

#--- computed_entry_prefix
label = str(7)
import sys  # error: imports must precede executable module statements

#--- entry_import_overwrite
sys = 3
import sys  # error: main.py:2:8: Imre: static binding "sys" cannot be rebound

#--- late_future
name = 'hi'
from __future__ import division  # error: from __future__ imports must occur at the beginning of the file

#--- future_feature_value
from __future__ import division as feature
print(feature)  # error: the __future__ feature object has no native representation

#--- rebound_format_template
template = "{}"
import sys
template = "{0!r}"
print(template.format("x"))  # error: positional str.format requires a literal template

#--- imports_after_execution
print(1)
import helper  # error: imports must precede executable module statements
#+++ helper.py
def f(value: int) -> int:
    return value + 1

#--- guard_reads_later_import
import helper  # error: helper.py:3:1: Imre: imports must precede executable module statements
#+++ helper.py
if __name__ == "helper":
    raise ValueError(message)
from child import message
#+++ child.py
message = "late"

#--- module_computed_before_import
import helper  # error: helper.py:2:1: Imre: imports must precede executable module statements
#+++ helper.py
labels = str(7)
import os

#--- module_rebound_before_import
import helper  # error: helper.py:3:1: Imre: imports must precede executable module statements
#+++ helper.py
labels = [1]
labels = [2]
import os

#--- library_computed_before_import
import package  # error: package/__init__.py:2:1: Imre: imports must precede executable module statements
#+++ package/__init__.py
metadata = str(7)
from .child import f
#+++ package/child.py
def f(value: int) -> int:
    return value + 1

#--- invalid_call_after_imported_initializer
import feature
feature.require(True)
def typed(value: int) -> int: return value
typed('bad')  # error: expected int, got str
#+++ feature.py
def require(enabled: bool):
    if not enabled: raise RuntimeError('unavailable')

#--- later_definition_keeps_external_signature
from helper import f
def scale(value: int) -> int: return value * 7 + 3
print(scale(f(2)))
def bound(value: int) -> int: return scale(value)
print(bound(f(3)))
#+++ helper.py
def f(value: int) -> int:
    return value + 1
def dormant(value: complex) -> complex: return value + 1j  # error: unsupported exact type annotation

#--- later_definition_keeps_scalar_argument
from helper import f
def scale(value: int) -> int: return value * 7 + 3
print(scale(f(2)))
def bound(value: int) -> int: return scale(value)
print(bound(f(3)))
scale('bad')  # error: expected int, got str
#+++ helper.py
def f(value: int) -> int:
    return value + 1

#--- missing_installed_root
from invoice_rates.lookup import rate  # error: cannot resolve first-party module "invoice_rates" under .
print(rate(7))

#--- missing_namespace_child
import package.missing  # error: cannot resolve first-party module "package.missing" under .
#+++ package/child.py
def f(value: int) -> int:
    return value + 1

#--- namespace_preserves_annotation
import helper
#+++ space/child.py
value = 3
#+++ helper.py
from space.child import value
def result() -> int:
    return 'wrong'  # error: expected int, got str
result()

#--- previously_bound_child
import package  # error: package/__init__.py:2:1: Imre: package/__init__.py:2:20: Imre: static binding "token" cannot be rebound
#+++ package/__init__.py
from . import token
from .token import token
#+++ package/token.py
token = 42

#--- child_overwrites_definition
import package.child  # error: importing "package.child" would overwrite a fixed package binding
#+++ package/__init__.py
def child() -> int:
    return 1
#+++ package/child.py
def f(value: int) -> int:
    return value + 1

#--- entry_self_import
import main  # error: cyclic import through "main" (the entry module cannot import itself)

#--- reserved_alias
from helper import f as int  # error: a static binding uses a reserved builtin name
#+++ helper.py
def f(value: int) -> int:
    return value + 1

#--- builtin_changes_between_calls
from helper import size
def read() -> int: return ord('B')
print(read())  # error: this statement may read "ord" before its module assignment runs
ord = size
print(read())
#+++ helper.py
def size(s: str) -> int: return len(s)

#--- late_class_alias_chain
class Status:
    label = 'ready'
Message = Status
def text(): return Reply.label
def report(): print(text())
report()  # error: this statement may read "Reply" before its module assignment runs
Reply = Message

#--- call_before_class_alias_assignment
from dataclasses import dataclass
@dataclass
class Letter:
    text: str
def show(): print(ord('B'))
show()  # error: this statement may read "ord" before its module assignment runs
ord = Letter
show()

#--- early_package_override
def report(): print(__package__)
report()  # error: this statement may read "__package__" before its module assignment runs
__package__ = 'worker'
report()

#--- relative_import_after_package_override
import jobs  # error: jobs/__init__.py:2:1: Imre: relative import may use a rebound __package__
print(jobs.LABEL)
#+++ jobs/__init__.py
__package__ = 'other'
from .settings import LABEL
#+++ jobs/settings.py
LABEL = 'original'
#+++ other/__init__.py

#+++ other/settings.py
LABEL = 'redirected'

#--- clear_package_search_path
import jobs.worker
print(jobs.worker.NAME)
#+++ jobs/__init__.py
__path__: list[str] = []  # error: native modules cannot change __path__
#+++ jobs/worker.py
NAME = 'local'

#--- closure_created_without_builtins
def count():
    def size(): return len('abc')
    return size()
__builtins__: dict[str, int] = {}  # error: native modules cannot change __builtins__
try: print(count())
except NameError: print('len is unavailable')

#--- child_import_replaces_builtins
import jobs.__builtins__  # error: native modules cannot change __builtins__ by importing "jobs.__builtins__"
print(jobs.count())
#+++ jobs/__init__.py
def count():
    def size(): return len('abc')
    return size()
#+++ jobs/__builtins__.py
def len(s: str): return 1

#--- class_method_hides_builtin_type
class C:
    @staticmethod
    def int(): return 2
    origin = int.__module__  # error: the class-local binding 'int' has no native value
print(C.origin)

#--- staticmethod_reads_unfinished_class
class Config:  # error: this statement may use "Config" before the definition on line 1 runs
    timeout = 30
    @staticmethod
    def read(): return Config.timeout
    default = read()
print(Config.default)

#--- normalized_reserved_alias
from helper import f as ℕone  # error: a static binding uses a reserved builtin name
#+++ helper.py
def f(value: int) -> int:
    return value + 1

#--- stdlib_shadow
import sys  # error: standard-library shadowing is unsupported: "sys"
#+++ sys.py
def f(value: int) -> int:
    return value + 1

#--- operator_provider_shadow
import consumer  # error: consumer.py:1:1: Imre: standard-library shadowing is unsupported: "_operator"
#+++ consumer.py
from _operator import _compare_digest
#+++ _operator.py
def f(value: int) -> int:
    return value + 1

#--- py_compile_shadow
import py_compile  # error: unsupported standard-library import "py_compile" (local shadowing is disabled)
#+++ py_compile.py
def f(value: int) -> int:
    return value + 1

#--- fractions_shadow
import fractions  # error: standard-library shadowing is unsupported: "fractions"
#+++ fractions.py
def f(value: int) -> int:
    return value + 1

#--- fractions_dependency_shadow
import fractions  # error: standard-library shadowing is unsupported: "numbers"
#+++ numbers.py
def f(value: int) -> int:
    return value + 1

#--- ntpath_shadow
from helper import parts  # error: helper.py:1:1: Imre: standard-library shadowing is unsupported: "ntpath"
print(parts())
#+++ helper.py
import ntpath
def parts(): return ntpath.splitdrive('C:/a')
#+++ ntpath.py
def f(value: int) -> int:
    return value + 1

#--- token_shadow
import token  # error: unsupported standard-library import "token" (local shadowing is disabled)
#+++ token.py
def f(value: int) -> int:
    return value + 1

#--- email_address_parser_unknown_name
from email._header_value_parser import missing_parser  # error: unsupported sealed standard-library export email._header_value_parser.missing_parser

#--- opcode_shadow
import _opcode  # error: standard-library shadowing is unsupported: "_opcode"
#+++ _opcode.py
def f(value: int) -> int:
    return value + 1

#--- inspect_shadow_invalid_return
from inspect import f
print(f(2))
#+++ inspect.py
def f(value: int) -> int:
    return value + 1

def uncalled() -> int:
    return 'wrong'  # error: expected int, got str

#--- opcode_unknown_operation
from _opcode import not_an_opcode_operation  # error: unsupported sealed standard-library export _opcode.not_an_opcode_operation

#--- opcode_typed_argument
import _opcode as op
def text(x: str) -> None:
    print(x)
text(op.ENABLE_SPECIALIZATION)  # error: expected str, got int

#--- unstubbed_builtin_shadow
import _types  # error: unsupported standard-library import "_types" (local shadowing is disabled)
#+++ _types.py
def f(value: int) -> int:
    return value + 1

#--- imported_surrogate
from helper import f
print(f(2))
#+++ helper.py
"\ud800"  # error: surrogate string escapes are unsupported; strings must be valid UTF-8
def f(value: int) -> int:
    return value + 1

#--- local_sys_module
import sys  # error: standard-library shadowing is unsupported: "sys"
#+++ sys.py
def value() -> int:
    return 1

#--- local_io_module
import io  # error: standard-library shadowing is unsupported: "io"
#+++ io.py
def value() -> int:
    return 1

#--- local_gzip_module
import gzip  # error: standard-library shadowing is unsupported: "gzip"
#+++ gzip.py
def value() -> int:
    return 1

#--- local_zlib_module
import zlib  # error: standard-library shadowing is unsupported: "zlib"
#+++ zlib.py
def value() -> int:
    return 1

#--- local_subprocess_module
import subprocess  # error: standard-library shadowing is unsupported: "subprocess"
print(subprocess.value())
#+++ subprocess.py
def value() -> int:
    return 1

#--- local_os_module
import os  # error: standard-library shadowing is unsupported: "os"
print(os.value())
#+++ os.py
def value() -> int:
    return 1

#--- local_pathlib_module
from pathlib import Path  # error: standard-library shadowing is unsupported: "pathlib"
print(Path('a'))
#+++ pathlib.py
def value() -> int:
    return 1

#--- local_tempfile_module
from tempfile import TemporaryDirectory  # error: standard-library shadowing is unsupported: "tempfile"
with TemporaryDirectory() as name:
    print(name)
#+++ tempfile.py
def TemporaryDirectory() -> str:
    return 'local'
