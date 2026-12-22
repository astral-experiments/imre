# Compare exact callable values, callback pipelines, and ownership with CPython.

#--- indirect_cycle
#: raises RecursionError
from typing import Callable
def apply(fn: Callable[[int], int], value: int) -> int:
    return fn(value)
def again(value: int) -> int:
    return apply(again, value)
print(apply(again, 1))

#--- empty_handler_lookup
#: raises KeyError
from typing import Callable
def argument() -> int:
    print("argument")
    return 21
def run() -> None:
    handlers: dict[str, Callable[[int], int]] = {}
    print("select")
    print(handlers["missing"](argument()))
run()

#--- argument_failure
#: raises ValueError
from typing import Callable
def target(value: int) -> int:
    print("must not call")
    return value
def choose() -> Callable[[int], int]:
    print("callee")
    return target
def argument() -> int:
    print("argument")
    raise ValueError("argument failed")
print(choose()(argument()))

#--- callback_failure
#: raises ValueError
def convert(value: str) -> int:
    print(value)
    return int(value)
print(sum(map(convert, ["1", "bad", "must not run"])))

#--- partial_noninteger_base
from functools import partial
print(partial(pow, 0.5)(3))  # error: expected int, got float

#--- partial_early_read
from functools import partial
def add(n: int) -> int: return n + DELTA
f = partial(add, 1)
FIRST = f()  # error: this statement may read "DELTA" before its module assignment runs
DELTA = 2
def last() -> None: pass

#--- reduce_wrong_seed
from functools import reduce
import operator
print(reduce(operator.add, [2], 'x'))  # error: arithmetic requires int or float operands

#--- bare_tuple_scalar
def run() -> None:
    def key(n: int) -> tuple: return n  # error: a bare tuple return needs one fixed tuple layout
    print(sorted([2, 1], key=key))
run()

#--- bare_tuple_inconsistent
def run() -> None:
    def key(n: int) -> tuple:  # error: local function return storage has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
        if n: return (n,)
        return (1, 2)
    print(sorted([2, 1], key=key))
run()

#--- redefined_first_return
def f(n: int) -> int:
    return "bad"  # error: expected int, got str
old = f
def f(n: int) -> int:
    return n
print(old(1), f(1))

#--- redefined_second_return
def f(n: int) -> int:
    return n
old = f
def f(n: int) -> int:
    return "bad"  # error: expected int, got str
print(old(1), f(1))

#--- overload_result_annotation
from typing import get_overloads
values: list[int] = get_overloads(sum)  # error: expected list[int], got list[function]

#--- overload_bound_or_plain
#: error imre: typing overloads require plain source functions for every possible argument
from typing import Callable, overload
def register(callback: Callable[[], int]) -> None:
    overload(callback)
def source() -> int: return 1
class Reader:
    def read(self) -> int: return 2
register(source)
register(Reader().read)

#--- local_callback_captured_map
def outer(x: int) -> int:
    def add(y: int) -> int:
        return x + y
    return sum(map(add, [1]))  # error: local callbacks must be noncapturing and have positional parameters

#--- local_recursive
def outer(x: int) -> int:
    def inner(y: int) -> int:
        return inner(y)  # error: forward and recursive local function references are unsupported
    return inner(x)

#--- local_forward
def outer() -> int:
    value = inner()  # error: forward and recursive local function references are unsupported
    def inner() -> int:
        return 1
    return value

#--- local_conditional
def outer(flag: bool) -> int:
    if flag:
        def inner() -> int:  # error: local definitions must appear directly in the enclosing function's suite
            return 1
    return inner()

#--- local_uninitialized_capture
def outer(flag: bool) -> int:
    x: int
    def get() -> int:
        return x
    if flag:
        x = 1
    return get()  # error: captured local may be uninitialized at this call

#--- local_nonlocal
def outer(x: int) -> int:
    def inner() -> int:
        nonlocal x  # error: unsupported statement in the Imre subset
        x += 1
        return x
    return inner()

#--- local_rebound
def outer() -> int:
    def f() -> int:
        return 1
    f = 1  # error: rebinding a builtin, definition, or imported module is unsupported
    return f

#--- ellipsis_signature
from typing import Callable
def use(fn: Callable[..., int]) -> int:  # error: Callable requires Callable[[T, ...], R]; ellipsis is unsupported
    return fn(1)

#--- wrong_parameter
from typing import Callable
def identity(value: int) -> int:
    return value
def run() -> None:
    fn: Callable[[str], int] = identity  # error: expected Callable[[str], int], got Callable[[int], int]
run()

#--- wrong_return
from typing import Callable
def identity(value: int) -> int:
    return value
def run() -> None:
    fn: Callable[[int], str] = identity  # error: expected Callable[[int], str], got Callable[[int], int]
run()

#--- bool_is_not_int
from typing import Callable
def identity(value: int) -> int:
    return value
def run() -> None:
    fn: Callable[[int], int] = identity
    print(fn(True))  # error: expected int, got bool
run()

#--- raising_before_declared_argument
from typing import Callable
def identity(value: int) -> int:
    return value
def stop() -> int:
    raise ValueError("stop")
def pair(x: int, y: int) -> int:
    return x + y
def run(f: Callable[[int, int], int]) -> int:
    return f(stop(), identity('x'))  # error: expected int, got str
print(run(pair))

#--- indirect_keyword
from typing import Callable
def identity(value: int) -> int:
    return value
def run() -> None:
    fn: Callable[[int], int] = identity
    print(fn(value=1))  # error: indirect calls require the full positional Callable signature; keywords and omitted defaults are unsupported
run()

#--- indirect_missing
from typing import Callable
def identity(value: int) -> int:
    return value
def run() -> None:
    fn: Callable[[int], int] = identity
    print(fn())  # error: indirect calls require the full positional Callable signature; keywords and omitted defaults are unsupported
run()

#--- indirect_extra
from typing import Callable
def identity(value: int) -> int:
    return value
def run() -> None:
    fn: Callable[[int], int] = identity
    print(fn(1, 2))  # error: indirect calls require the full positional Callable signature; keywords and omitted defaults are unsupported
run()

#--- indirect_default
from typing import Callable
def add(value: int = 1) -> int:
    return value
def run() -> None:
    fn: Callable[[int], int] = add
    print(fn())  # error: indirect calls require the full positional Callable signature; keywords and omitted defaults are unsupported
run()

#--- keyword_only_value
from typing import Callable
def take(*, value: int) -> int:
    return value
def run() -> None:
    fn: Callable[[int], int] = take  # error: function values require fixed positional parameters
run()

#--- capturing_parameter
from typing import Callable
def make(offset: int) -> Callable[[int], int]:
    return lambda value: value + offset  # error: this lambda captures a changing value. Pass it explicitly to a named function

#--- capturing_local
from typing import Callable
def run() -> None:
    offset = 1
    fn: Callable[[int], int] = lambda value: value + offset  # error: this lambda captures a changing value. Pass it explicitly to a named function
run()

#--- capturing_map
def run(offset: int) -> int:
    return sum(map(lambda value: value + offset, [1]))  # error: this lambda captures a changing value. Pass it explicitly to a named function
print(run(2))

#--- lambda_arity
from typing import Callable
def run() -> None:
    fn: Callable[[int], int] = lambda left, right: left + right  # error: lambda parameter count does not match its Callable context
run()

#--- lambda_result
from typing import Callable
def run() -> None:
    fn: Callable[[int], int] = lambda value: "wrong"  # error: expected int, got str
run()

#--- callable_field
from typing import Callable
def identity(value: int) -> int:
    return value
class Holder:
    fn: Callable[[int], int]  # error: class fields cannot contain callable values
    def __init__(self) -> None:
        self.fn = identity

#--- incomplete_bound_receiver
from typing import Callable
def apply(fn: Callable[[int], int], value: int) -> int:
    return fn(value)
class Item:
    value: int
    def __init__(self) -> None:
        self.value = apply(self.read, 1)  # error: __init__ cannot expose self before construction or read an uninitialized field
    def read(self, value: int) -> int:
        return value

#--- callable_list
#: error imre: callable values cannot be stored in containers or tuples
from typing import Callable
def use(values: list[Callable[[int], int]]) -> None:
    pass

#--- callable_tuple
#: error imre: callable values cannot be stored in containers or tuples
from typing import Callable
def use(values: tuple[Callable[[int], int], int]) -> None:
    pass

#--- unselected_callable_storage
from typing import Callable
def identity(value: int) -> int:
    return value
def cold(values: dict[str, Callable[[int], int]]) -> None: pass
handlers = {'id': identity}
print(handlers['id'](value=21))  # error: indirect calls require the full positional Callable signature; keywords and omitted defaults are unsupported

#--- callable_dictionary
#: error imre: callable values cannot be stored in containers or tuples
from typing import Callable
def use(values: dict[str, Callable[[int], int]]) -> None:
    pass

#--- optional_without_guard
from typing import Callable
def use(fn: Callable[[int], int] | None) -> int:
    return fn(1)  # error: an indirect call requires a nonoptional exact Callable value

#--- lambda_default
from typing import Callable
def run() -> None:
    fn: Callable[[int], int] = lambda value=1: value  # error: lambda parameters must be positional and required. Use a named function for defaults
run()

#--- map_wrong_input
def identity(value: int) -> int:
    return value
print(sum(map(identity, ["1"])))  # error: expected int, got str

#--- map_multiple_sources
def identity(value: int) -> int:
    return value
print(sum(map(identity, [1], [2])))  # error: this iterator requires a callback and one concrete iterable

#--- filter_wrong_input
def identity(value: int) -> int:
    return value
print(len(list(filter(identity, ["1"]))))  # error: expected int, got str

#--- filter_wrong_predicate
print(len(list(filter(1, [1]))))  # error: this iterator requires a callable with one positional parameter

#--- filter_missing_source
def identity(value: int) -> int:
    return value
print(len(list(filter(identity))))  # error: this iterator requires a callback and one concrete iterable

#--- filter_extra_source
def identity(value: int) -> int:
    return value
print(len(list(filter(identity, [1], [2]))))  # error: this iterator requires a callback and one concrete iterable

#--- filter_keyword
def identity(value: int) -> int:
    return value
print(len(list(filter(identity, iterable=[1]))))  # error: this iterator requires a callback and one concrete iterable

#--- filter_escaping
def run() -> None:
    values = filter(None, [1])  # error: iterator values require an immediate for, comprehension, list, sum, any, or all consumer
run()

#--- callable_imported_argument
import callbacks
print(callbacks.fn('wrong'))  # error: expected int, got str
#+++ callbacks.py
from typing import Callable
def identity(value: int) -> int:
    return value
fn: Callable[[int], int] = identity
