# Compare immediate lazy iterator pipelines and their observable effects.

#--- generator_add_none
#: raises TypeError: unsupported operand type(s) for +: 'NoneType' and 'int'
def bad(values: list[int | None]) -> int:
    return sum(value + 1 for value in values)
bad([None])

#--- generator_export_add_none
#: raises TypeError: unsupported operand type(s) for +: 'NoneType' and 'int'
value: int | None = 1
print(any((value := None) for index in range(1)))
print(value + 1)

#--- generator_after_start_add_none
#: raises TypeError: unsupported operand type(s) for +: 'NoneType' and 'int'
value: int | None = None
print(sum(((value := None) or 0 for index in [1]), (value := 1)))
print(value + 1)

#--- generator_after_strict_add_none
#: raises TypeError: unsupported operand type(s) for +: 'NoneType' and 'int'
value: int | None = None
for left, right in zip(((value := None) or 0 for index in [1]), [2], strict=(value := 1)):
    print(value + 1)

#--- generator_resume_add_none
#: raises TypeError: unsupported operand type(s) for +: 'NoneType' and 'int'
value: int | None = 1
for result in (value + item for outer in [0] if value is not None for item in range(2)):
    value = None

#--- generator_sibling_resume_add_none
#: raises TypeError: unsupported operand type(s) for +: 'NoneType' and 'int'
value: int | None = 1
for result, ignored in zip((value + item for outer in [0] if value is not None for item in range(2)), ((value := None) for index in range(2))):
    print(result)

#--- outer_range_before_start
#: raises ValueError
def start() -> int:
    print("unexpected start")
    return 7
print(sum((value for value in range(0, 3, 0)), start()))

#--- inner_range_after_start
#: raises ValueError
def start() -> int:
    print("start")
    return 7
print(sum((inner for outer in range(1) for inner in range(0, 3, 0)), start()))

#--- generator_element_failure
#: raises ZeroDivisionError
def item(index: int) -> int:
    print(index)
    return 10 // (2 - index)
print(sum(item(index) for index in range(4)))

#--- zip_conversion_failure
#: raises ValueError
def observe(value: int) -> int:
    print(value)
    return value
values = list(zip((observe(value) for value in range(3)), map(int, "1x2"), strict=True))

#--- reversed_zero_step
#: raises ValueError
print("before")
values = list(reversed(range(0, 3, 0)))

#--- required_next_adapter
print(next(filter(None, enumerate(map(int, ['1'])))))  # error: next without a default cannot preserve StopIteration through this adapter. Use a direct map/filter chain or pass a default

#--- invalid_call_inside_invalid_range
def require_int(value: int) -> int:
    return value
range(1, 2, 3, require_int('x'))  # error: expected int, got str

#--- producer_escape
from collections.abc import Iterator
def values() -> Iterator[int]:
    for i in range(2):
        yield i
saved = values()  # error: generator functions require direct iteration

#--- producer_two_yields
from collections.abc import Iterator
def values() -> Iterator[int]:  # error: a generator requires a single terminal for loop with a final yield of a value
    for i in range(2):
        if i:
            yield i
            yield i + 1
print(sum(values()))

#--- producer_wrong_item
from collections.abc import Iterator
def values() -> Iterator[str]:
    for i in range(2):
        if i:
            yield i  # error: expected str, got int
print(any(values()))

#--- producer_handler
from collections.abc import Iterator
def values() -> Iterator[int]:  # error: a generator requires a single terminal for loop with a final yield of a value
    for i in range(2):
        try:
            yield i
        finally:
            print(i)
for x in values():
    print(x)

#--- sentinel_escaped
saved = iter(lambda: 'x', 'x')  # error: iter has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- sentinel_types
for x in iter(lambda: b'x', 'x'):  # error: iter requires a producer and sentinel of the same exact str or bytes type
    print(x)

#--- sentinel_optional_capture
def f(value: str | None) -> None:
    if value is not None:
        for x in iter(lambda: value, ''):  # error: iter requires a producer and sentinel of the same exact str or bytes type
            value = None

#--- sentinel_unbound_iter
def f() -> None:
    for x in iter(lambda: '', ''):  # error: cannot determine which binding of 'iter' this read uses
        print(x)
    iter = 3
f()

#--- sentinel_deleted_capture
def f() -> None:
    error = ValueError('first')
    for i, word in enumerate(iter(lambda: str(error), 'stop')):  # error: iterator may read 'error' after the loop body deletes it
        print(i, word)
        try:
            raise ValueError('second')
        except ValueError as error:
            pass
f()

#--- chain_heterogeneous
from itertools import chain
items = list(chain([1], ['s']))  # error: expected int, got str

#--- chain_escaped
from itertools import chain
items = chain([1], [2])  # error: a module is not callable

#--- chain_from_iterable_escaped
from itertools import chain
items = chain.from_iterable([[1]])  # error: cannot resolve the value of "chain" at this read

#--- chain_from_iterable_keyword
from itertools import chain
items = list(chain.from_iterable(iterable=[[1]]))  # error: keyword arguments are unsupported for this builtin

#--- chain_keyword
from itertools import chain
items = list(chain(source=[1]))  # error: keyword arguments are unsupported for this builtin

#--- min_float_generator
print(min(float(i) for i in range(2)))  # error: expected int, got float

#--- max_generator_default
print(max((i for i in range(2)), default=0))  # error: keyword arguments are unsupported for this builtin

#--- min_mixed_values
print(min(1, 2.5))  # error: expected int, got float

#--- min_default_wrong_return
def result() -> int:
    return min(['z'], default='?')  # error: expected int, got str
result()

#--- max_default_wrong_argument
def require_int(value: int) -> int:
    return value
max([1], default=require_int('bad'))  # error: expected int, got str

#--- groupby_stored
from itertools import groupby
runs = groupby([1])  # error: groupby requires direct for iteration with an immediate list(group)

#--- zip_longest_stored
from itertools import zip_longest
saved = zip_longest([1], [2])  # error: zip_longest requires immediate iteration

#--- batched_wrong_size
from itertools import batched
print(list(batched([1, 2], 'two')))  # error: expected int, got str

#--- pairwise_stored
from itertools import pairwise
saved = pairwise([1, 2])  # error: this itertools iterator requires an immediate consumer such as for or list

#--- starmap_arity
from itertools import starmap
print(list(starmap(lambda x: x, [(1, 2)])))  # error: lambda parameter count does not match its Callable context

#--- starmap_variable_rows
from itertools import starmap
print(list(starmap(lambda x: x, [[1], [2]])))  # error: starmap requires fixed tuple items

#--- groupby_group_escapes
from itertools import groupby
for key, group in groupby([1]):
    members = list(group)
    saved = group  # error: local may be uninitialized on this path

#--- groupby_group_delayed
from itertools import groupby
for key, group in groupby([1]):
    print(key)  # error: a groupby loop must first iterate over its group or consume list(group)
    members = list(group)

#--- groupby_group_reused
from itertools import groupby
for key, group in groupby([1]):
    members = list(group)
    remainder = list(group)  # error: local may be uninitialized on this path

#--- groupby_ambiguous_target
from itertools import groupby
for group, group in groupby([1]):
    members = list(group)  # error: groupby requires distinct key and group names

#--- groupby_float_key
from itertools import groupby
for key, group in groupby([0.0]):  # error: groupby keys require exact immutable scalar equality
    members = list(group)

#--- groupby_file_source
from itertools import groupby
with open("source", "r", encoding="utf-8") as stream:
    for key, group in groupby(stream):  # error: groupby does not support source iterators that can own files or dynamic callbacks
        members = list(group)

#--- named_generator_escaped
def f():
    values = (i for i in range(3))  # error: consume this generator expression directly or assign a fresh function local used only by the next generator, for loop, sum, any, or all
    return values

#--- named_generator_reused
def f():
    values = (i for i in range(3))  # error: consume this generator expression directly or assign a fresh function local used only by the next generator, for loop, sum, any, or all
    print(any(values))
    return sum(values)

#--- named_generator_alias
def f():
    values = (i for i in range(3))  # error: consume this generator expression directly or assign a fresh function local used only by the next generator, for loop, sum, any, or all
    alias = values
    return sum(alias)

#--- named_generator_inner
def f():
    values = (i for i in range(3))  # error: consume this generator expression directly or assign a fresh function local used only by the next generator, for loop, sum, any, or all
    return sum(v for x in range(2) for v in values)

#--- named_generator_delayed
def f():
    values = (i for i in range(3))  # error: consume this generator expression directly or assign a fresh function local used only by the next generator, for loop, sum, any, or all
    print('before')
    return sum(values)

#--- named_generator_shadowed
def sum(x: int) -> int:
    return x
def f() -> int:
    values = (i for i in range(3))  # error: consume this generator expression directly or assign a fresh function local used only by the next generator, for loop, sum, any, or all
    return sum(values)
print(f())

#--- shadowed_reducer_call
def f(min: int) -> int:
    return min(x for x in range(2))  # error: an indirect call requires a nonoptional exact Callable value
print(f(2))

#--- generator_returned
def values():
    return (value for value in range(3))  # error: consume this generator expression directly or assign a fresh function local used only by the next generator, for loop, sum, any, or all
print(1)

#--- generator_stored
values = [(value for value in range(3))]  # error: consume this generator expression directly or assign a fresh function local used only by the next generator, for loop, sum, any, or all

#--- generator_argument
def take(value: int) -> int:
    return value
print(take(value for value in range(3)))  # error: consume this generator expression directly or assign a fresh function local used only by the next generator, for loop, sum, any, or all

#--- generator_target_leaks
values = list(target for target in range(3))
print(target)  # error: cannot resolve the value of "target" at this read

#--- generator_later_target_unbound
def bad() -> list[int]:
    later = 9
    return list(later for first in range(1) if later > 0 for later in range(2))  # error: comprehension local may be uninitialized on this path
bad()

#--- generator_optional_unchecked
def require_int(value: int) -> int:
    return value
def bad(values: list[int | None]) -> int:
    return sum(require_int(value) for value in values)  # error: expected int, got int | None
bad([None])

#--- generator_wrong_context
values: list[int] = list(value for value in ["wrong"])  # error: expected int, got str

#--- generator_dynamic_dead_element
print(any(eval("1") for value in range(0)))  # error: builtins.eval cannot execute Python source at runtime. Define the handlers as Python functions and select one by name

#--- generator_target_rebound
print(any((value := 1) for value in range(3)))  # error: SyntaxError: assignment expression cannot rebind comprehension iteration variable 'value'

#--- generator_target_index_walrus
values = [0, 0]
saved = 0
print(any(0 for values[(saved := 1)] in [4, 5]))  # error: SyntaxError: comprehension inner loop cannot rebind assignment expression target 'saved'

#--- generator_uninitialized_export
print(any((saved := value) for value in range(0)))
print(saved)  # error: local may be uninitialized on this path

#--- generator_short_circuit_export
print(any(value > 0 or (saved := value) > 0 for value in [1]))
print(saved)  # error: local may be uninitialized on this path

#--- generator_constructor_partial_self
class Item:
    value: int
    def __init__(self) -> None:
        self.value = sum(self.value + value for value in range(0))  # error: __init__ cannot expose self before construction or read an uninitialized field
Item()

#--- generator_constructor_partial_source
class Item:
    values: list[int]
    def __init__(self) -> None:
        self.values = list(self for self in self.values)  # error: __init__ cannot expose self before construction or read an uninitialized field
Item()

#--- generator_async
async def bad(values: list[int]):
    return any(value async for value in values)  # error: asynchronous generator expressions are unsupported

#--- zip_escaped
values = zip([1], [2])  # error: iterator values require an immediate for, comprehension, list, sum, any, or all consumer

#--- zip_scalar
values = list(zip([1], 2))  # error: iteration requires a concrete container, homogeneous tuple, string, bytes, or range

#--- zip_unknown_keyword
values = list(zip([1], exact=True))  # error: zip accepts positional iterables and optional strict=

#--- zip_iterable_keyword
values = list(zip(iterable=[1]))  # error: zip accepts positional iterables and optional strict=

#--- zip_duplicate_strict
values = list(zip([1], strict=True, strict=False))  # error: zip accepts positional iterables and optional strict=

#--- reversed_escaped
values = reversed([1])  # error: iterator values require an immediate for, comprehension, list, sum, any, or all consumer

#--- reversed_missing
values = list(reversed())  # error: reversed requires one positional sequence

#--- reversed_extra
values = list(reversed([1], [2]))  # error: reversed requires one positional sequence

#--- reversed_keyword
values = list(reversed(sequence=[1]))  # error: reversed requires one positional sequence

#--- reversed_scalar
values = list(reversed(1))  # error: iteration requires a concrete container, homogeneous tuple, string, bytes, or range

#--- reversed_generator
values = list(reversed(value for value in range(3)))  # error: reversed requires a list, tuple, string, bytes, or range

#--- reversed_zip
values = list(reversed(zip([1], [2])))  # error: reversed requires a list, tuple, string, bytes, or range

#--- reversed_set
values = list(reversed({1, 2}))  # error: reversed requires a list, tuple, string, bytes, or range

#--- reversed_heterogeneous_tuple
values = list(reversed((1, "two")))  # error: iteration requires a concrete container, homogeneous tuple, string, bytes, or range

#--- any_missing
print(any())  # error: any and all require one positional iterable

#--- any_extra
print(any([1], [2]))  # error: any and all require one positional iterable

#--- any_keyword
print(any(iterable=[1]))  # error: any and all require one positional iterable

#--- any_scalar
print(any(1))  # error: iteration requires a concrete list, dictionary, set, string, bytes, or range

#--- all_missing
print(all())  # error: any and all require one positional iterable

#--- all_extra
print(all([1], [2]))  # error: any and all require one positional iterable

#--- all_keyword
print(all(iterable=[1]))  # error: any and all require one positional iterable

#--- all_scalar
print(all(None))  # error: iteration requires a concrete list, dictionary, set, string, bytes, or range

#--- any_not_optional_guard
def bad(value: int | None) -> None:
    if any(value is not None for index in range(1)):
        required: int = value  # error: expected int, got int | None
bad(None)

#--- generator_backedge_optional
value: str | None = "ok"
print(all((value := None) for index in range(2) if len(value) > 0))  # error: len has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- generator_inner_backedge_optional
value: str | None = "ok"
print(any((value := None) for outer in range(1) if value is not None for inner in range(2) if len(value) > 0))  # error: len has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- generator_export_invalidates_optional
value: int | None = 1
print(any((value := None) for index in range(1)))
required: int = value  # error: expected int, got int | None

#--- generator_after_start_optional
value: int | None = None
print(sum(((value := None) or 0 for index in [1]), (value := 1)))
required: int = value  # error: expected int, got int | None

#--- generator_after_strict_optional
value: int | None = None
for left, right in zip(((value := None) or 0 for index in [1]), [2], strict=(value := 1)):
    required: int = value  # error: expected int, got int | None

#--- generator_suspended_optional
def require_int(value: int) -> int:
    return value
value: int | None = 1
for result in (require_int(value) + item for outer in [0] if value is not None for item in range(2)):  # error: expected int, got int | None
    value = None

#--- generator_sibling_suspended_optional
def require_int(value: int) -> int:
    return value
value: int | None = 1
for result, ignored in zip((require_int(value) + item for outer in [0] if value is not None for item in range(2)), ((value := None) for index in range(2))):  # error: expected int, got int | None
    print(result)
