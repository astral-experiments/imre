# Compare direct keyword calls and scalar defaults with CPython and ASan.

#--- receiver_failure
#: raises ValueError
class Item:
    def __init__(self) -> None:
        pass
    def take(self, *, value: int) -> None:
        print(value)
def receiver() -> Item:
    print("receiver")
    raise ValueError("receiver failure")
def argument() -> int:
    print("must not evaluate")
    return 1
receiver().take(value=argument())

#--- forwarded_cached_target
from functools import cache
@cache  # error: cached functions require exact immutable positional keys and an annotated synchronous result
def target(*, x: int = 1) -> int:
    return x
def wrapper(**options) -> int:
    return target(**options)
print(wrapper())

#--- forwarded_unknown_keyword
def target(*, x: int = 1) -> int:
    return x
def wrapper(**options) -> int:
    return target(**options)
print(wrapper(missing=2))  # error: unexpected keyword argument "missing"

#--- forwarded_keyword_mapping_escapes
def target(*, x: int = 1) -> int:
    return x
def wrapper(**options) -> int:  # error: keyword rest parameters need an element annotation
    print(repr(options))
    return target(**options)

#--- forwarded_option_shadows_local
def target(*, x: int = 1) -> int:
    return x
def wrapper(**options) -> int:  # error: keyword rest parameters need an element annotation
    x = 3
    return target(**options)

#--- mutated_keyword_mapping_remains_dynamic
def accept(x: int) -> str:
    return "ok"
def f(x: int | None) -> str:
    options = {"x": x}
    options["x"] = 5
    return accept(**options)  # error: expected int, got int | None
print(f(None))

#--- spread_keywords_stay_closed
def f(x: int) -> int:
    return x
kwargs = {"x": 2}
print(f(*(), **kwargs))  # error: keyword argument unpacking is unsupported

#--- inconsistent_variadic_shape
def take(*values) -> None:
    pass
take(1)
take(1, 2)  # error: an unannotated variadic parameter requires the same tuple shape at every call

#--- variadic_store
def take(*values: int) -> None:
    values[0] = 1  # error: a variadic positional parameter supports truth tests, integer reads, iteration, expansion, and len

#--- variadic_type
def take(*values: int) -> None:
    pass
take('wrong')  # error: expected int, got str

#--- uninitialized_empty_pack
def add(first: int, second: int = 2) -> int:
    return first + second
def run(flag: bool) -> int:
    if flag:
        keywords = {}
    return add(1, **keywords)  # error: local may be uninitialized on this path
run(False)

#--- wrong_keyword_rest_mapping
def take(**values: int) -> None:
    pass
options: dict[str, str] = {"x": "bad"}
options["y"] = "other"
take(**options)  # error: expected dict[str, int], got dict[str, str]

#--- wrong_keyword_rest_type
def take(**values: int) -> None:
    pass
take(first="bad")  # error: expected int, got str

#--- bool_default_for_int
def take(value: int = True) -> None:  # error: default requires exact type int, got bool
    pass

#--- int_default_for_bool
def take(value: bool = 1) -> None:  # error: default requires exact type bool, got int
    pass

#--- string_default_for_int
def take(value: int = "1") -> None:  # error: default requires exact type int, got str
    pass

#--- none_default_for_int
def take(value: int = None) -> None:  # error: default requires exact type int, got None
    pass

#--- bool_default_for_optional_int
def take(value: int | None = False) -> None:  # error: default requires exact type optional#0, got bool
    pass

#--- surrogate_default
def take(value: str = "\ud800") -> None:  # error: surrogate string escapes are unsupported; strings must be valid UTF-8
    pass

#--- builtin_print_keyword
print(value="text")  # error: keyword arguments are unsupported for this builtin

#--- builtin_append_keyword
values: list[int] = []
values.append(object=1)  # error: keyword arguments are unsupported for this builtin

#--- late_default
def take(value: int = default) -> None:  # error: defaults must be int, float, bool, str, bytes, or None literals; numbers may have one sign
    pass
default = 1

#--- rebound_default
default = 1
def take(value: int = default) -> None:  # error: defaults must be int, float, bool, str, bytes, or None literals; numbers may have one sign
    pass
default = 2

#--- mutable_default
items = [1]
def take(value: list[int] = items) -> None:  # error: defaults must be int, float, bool, str, bytes, or None literals; numbers may have one sign
    pass

#--- wrong_named_default
default = True  # error: default requires exact type int, got bool
def take(value: int = default) -> None:
    pass
