# Compare direct keyword calls and scalar defaults with CPython and ASan.

#--- late_argument
#: raises ValueError
def argument(number: int) -> int:
    print(number)
    if number == 2:
        raise ValueError("argument failure")
    return number
def target(first: int, second: int) -> int:
    print("must not call")
    return first + second
print(target(second=argument(1), first=argument(2)))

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

#--- forwarded_callee_shadowed
def target(*, x: int = 1) -> int:
    return x
def wrapper(target: int, **options) -> int:  # error: keyword rest parameters need an element annotation
    return target(**options)

#--- forwarded_option_shadows_local
def target(*, x: int = 1) -> int:
    return x
def wrapper(**options) -> int:  # error: keyword rest parameters need an element annotation
    x = 3
    return target(**options)

#--- forwarded_required_keyword
def target(*, x: int) -> int:
    return x
def wrapper(**options) -> int:  # error: keyword rest parameters need an element annotation
    print("entered")
    return target(**options)

#--- unguarded_optional_unpack
def add(first: int, second: int = 2) -> int:
    return first + second
def unchecked(row: tuple[int, int] | None) -> int:
    return add(*row)  # error: starred argument requires a fixed tuple
print(unchecked(None))

#--- invalidated_optional_unpack
def add(first: int, second: int = 2) -> int:
    return first + second
def overwritten(row: tuple[int, int] | None) -> int:
    if row is None:
        return 0
    row = None
    return add(*row)  # error: starred argument requires a fixed tuple
print(overwritten((1, 2)))

#--- spread_too_many
def add(first: int, second: int = 2) -> int:
    return first + second
print(add(*(1, 2, 3, 4)))  # error: too many positional arguments

#--- spread_wrong_type
def add(first: int, second: int = 2) -> int:
    return first + second
print(add(*("a", 2)))  # error: expected int, got str

#--- spread_keyword_conflict
def f(x: int) -> int:
    return x
print(f(*(1,), x=2))  # error: multiple values for argument "x"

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

#--- unexpected_keyword
def add(first: int, second: int = 2) -> int:
    return first + second
print(add(first=1, unknown=2))  # error: unexpected keyword argument "unknown"

#--- duplicate_positional_keyword
def add(first: int, second: int = 2) -> int:
    return first + second
print(add(1, first=2))  # error: multiple values for argument "first"

#--- duplicate_keyword
def add(first: int, second: int = 2) -> int:
    return first + second
print(add(first=1, first=2))  # error: multiple values for argument "first"

#--- missing_required_positional
def add(first: int, second: int = 2) -> int:
    return first + second
print(add(second=2))  # error: missing required argument "first"

#--- missing_required_keyword
def add(first: int, *, second: int) -> int:
    return first + second
print(add(1))  # error: missing required argument "second"

#--- too_many_positionals
def add(first: int, second: int = 2) -> int:
    return first + second
print(add(1, 2, 3))  # error: too many positional arguments

#--- keyword_only_positional
def add(first: int, *, second: int) -> int:
    return first + second
print(add(1, 2))  # error: too many positional arguments

#--- positional_only_keyword
def add(first: int, /, second: int = 2) -> int:
    return first + second
print(add(first=1))  # error: parameter "first" is positional-only

#--- positional_only_extra_keyword
def add(first: int, /, second: int = 2) -> int:
    return first + second
print(add(1, first=2))  # error: parameter "first" is positional-only

#--- bool_keyword_for_int
def add(first: int, second: int = 2) -> int:
    return first + second
print(add(first=True))  # error: expected int, got bool

#--- wrong_keyword_type
def add(first: int, second: int = 2) -> int:
    return first + second
print(add(first="wrong"))  # error: expected int, got str

#--- wrong_contextual_container
def take(*, words: list[str]) -> None:
    pass
take(words=[1])  # error: expected str, got int

#--- wrong_optional_keyword
def take(*, value: int | None = None) -> None:
    pass
take(value=False)  # error: expected int, got bool

#--- starred_arguments
def add(first: int, second: int = 2) -> int:
    return first + second
print(add(*[1, 2]))  # error: starred argument requires a fixed tuple

#--- inconsistent_variadic_shape
def take(*values) -> None:
    pass
take(1)
take(1, 2)  # error: an unannotated variadic parameter requires the same tuple shape at every call

#--- variadic_identity
def take(*values: int) -> None:
    print(values)  # error: a variadic positional parameter supports truth tests, integer reads, iteration, expansion, and len
take(1)

#--- variadic_escape
def take(*values: int) -> list[int]:
    return values  # error: a variadic positional parameter supports truth tests, integer reads, iteration, expansion, and len

#--- variadic_store
def take(*values: int) -> None:
    values[0] = 1  # error: a variadic positional parameter supports truth tests, integer reads, iteration, expansion, and len

#--- variadic_boolean_escape
def take(*values: int) -> None:
    print(values or 'empty')  # error: a variadic positional parameter supports truth tests, integer reads, iteration, expansion, and len

#--- variadic_slice
def take(*values: int) -> list[int]:
    return values[:]  # error: a variadic positional parameter supports truth tests, integer reads, iteration, expansion, and len

#--- variadic_mutation
def take(*values: int) -> None:
    values.append(3)  # error: a variadic positional parameter supports truth tests, integer reads, iteration, expansion, and len

#--- variadic_type
def take(*values: int) -> None:
    pass
take('wrong')  # error: expected int, got str

#--- expanded_duplicate
def add(first: int, second: int = 2) -> int:
    return first + second
print(add(1, **{"first": 2}))  # error: multiple values for argument "first"

#--- uninitialized_empty_pack
def add(first: int, second: int = 2) -> int:
    return first + second
def run(flag: bool) -> int:
    if flag:
        keywords = {}
    return add(1, **keywords)  # error: local may be uninitialized on this path
run(False)

#--- untyped_keyword_rest
def take(**values) -> None:  # error: keyword rest parameters need an element annotation
    pass
take(first=1)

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

#--- list_default
def take(values: list[int] = []) -> None:  # error: defaults must be int, float, bool, str, bytes, or None literals; numbers may have one sign
    pass

#--- dictionary_default
def take(values: dict[str, int] = {}) -> None:  # error: defaults must be int, float, bool, str, bytes, or None literals; numbers may have one sign
    pass

#--- set_default
def take(values: set[int] = {1}) -> None:  # error: defaults must be int, float, bool, str, bytes, or None literals; numbers may have one sign
    pass

#--- tuple_default
def take(value: tuple[int, int] = (1, 2)) -> None:  # error: defaults must be int, float, bool, str, bytes, or None literals; numbers may have one sign
    pass

#--- call_default
def take(value: int = int("1")) -> None:  # error: defaults must be int, float, bool, str, bytes, or None literals; numbers may have one sign
    pass

#--- arithmetic_default
def take(value: int = 1 + 2) -> None:  # error: defaults must be int, float, bool, str, bytes, or None literals; numbers may have one sign
    pass

#--- name_default
default = 1
def take(value: int = default) -> None:  # error: defaults must be int, float, bool, str, bytes, or None literals; numbers may have one sign
    pass

#--- fstring_default
def take(value: str = f"literal") -> None:  # error: defaults must be int, float, bool, str, bytes, or None literals; numbers may have one sign
    pass

#--- unary_bool_default
def take(value: int = -True) -> None:  # error: defaults must be int, float, bool, str, bytes, or None literals; numbers may have one sign
    pass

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

#--- method_self_keyword
class Item:
    value: int
    def __init__(self, value: int = 1) -> None:
        self.value = value
    def add(self, *, amount: int) -> int:
        return self.value + amount
item = Item()
item.add(self=item, amount=2)  # error: unexpected keyword argument "self"

#--- constructor_self_keyword
class Item:
    value: int
    def __init__(self, value: int = 1) -> None:
        self.value = value
    def add(self, *, amount: int) -> int:
        return self.value + amount
Item(self=Item())  # error: unexpected keyword argument "self"

#--- constructor_unknown_keyword
class Item:
    value: int
    def __init__(self, value: int = 1) -> None:
        self.value = value
    def add(self, *, amount: int) -> int:
        return self.value + amount
Item(unknown=1)  # error: unexpected keyword argument "unknown"

#--- method_missing_required_keyword
class Item:
    value: int
    def __init__(self, value: int = 1) -> None:
        self.value = value
    def add(self, *, amount: int) -> int:
        return self.value + amount
Item().add()  # error: missing required argument "amount"

#--- method_keyword_as_positional
class Item:
    value: int
    def __init__(self, value: int = 1) -> None:
        self.value = value
    def add(self, *, amount: int) -> int:
        return self.value + amount
Item().add(2)  # error: too many positional arguments

#--- builtin_print_keyword
print(value="text")  # error: keyword arguments are unsupported for this builtin

#--- builtin_str_keyword
print(str(object=1))  # error: keyword arguments are unsupported for this builtin

#--- builtin_append_keyword
values: list[int] = []
values.append(object=1)  # error: keyword arguments are unsupported for this builtin
