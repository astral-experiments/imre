# Compare compiled dataclasses and statically bound descriptors with CPython.

#--- property_failure
#: raises ValueError
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
    @property
    def bad(self) -> int:
        print("getter")
        raise ValueError("getter failed")
print("before")
print(Item(1).bad)

#--- staticmethod_receiver_failure
#: raises ValueError
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
    @staticmethod
    def identity(value: int) -> int:
        return value
def receiver() -> Item:
    print("receiver")
    raise ValueError("receiver failed")
def argument() -> int:
    print("must not evaluate argument")
    return 1
print(receiver().identity(argument()))

#--- classmethod_receiver_failure
#: raises ValueError
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
    @classmethod
    def make(cls, value: int) -> "Item":
        return cls(value)
def receiver() -> Item:
    print("receiver")
    raise ValueError("receiver failed")
def argument() -> int:
    print("must not evaluate argument")
    return 1
print(receiver().make(argument()))

#--- classmethod_recursion_called
#: raises RecursionError
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
    @classmethod
    def make(cls, value: int) -> "Item":
        return cls.make(value)
Item.make(3)

#--- constructor_argument_failure
#: raises ValueError
from dataclasses import dataclass, field
@dataclass
class Item:
    name: str
    value: int
def name() -> str:
    print("name")
    return "owned name beyond compact string storage"
def value() -> int:
    print("value")
    raise ValueError("argument failed")
Item(name(), value())

#--- object_unchecked_attribute
from dataclasses import dataclass, field
@dataclass(slots=True)
class Item:
    value: int
def observe(value: object) -> int:
    return value.other  # error: field access requires a fixed class instance
observe(Item(2))

#--- object_bad_index
from dataclasses import dataclass, field
@dataclass(slots=True)
class Item:
    value: int

def hold(value: object) -> object:
    return value
def observe(value: object) -> object:
    return value['invalid']  # error: expected int, got str
observe(hold(Item(2)))

#--- struct_identity
from imre import struct
@struct
class Point:
    x: float
p = Point(1.0)
print(p is p)  # error: imre.struct values have no observable identity; compare them with ==

#--- struct_id
from imre import struct
@struct
class Point:
    x: float
print(id(Point(1.0)))  # error: id has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- struct_field_write
from imre import struct
@struct
class Point:
    x: float
p = Point(1.0)
p.x = 2.0  # error: frozen dataclass fields cannot be reassigned

#--- struct_subclass
from imre import struct
@struct
class Point:
    x: float
class Child(Point):  # error: an imre.struct is final and cannot inherit fields
    pass

#--- struct_owning_field
from imre import struct
@struct
class Point:
    x: list[float]  # error: imre.struct fields must be float or bool

#--- struct_python_int
from imre import struct
@struct
class Point:
    x: int  # error: imre.struct fields must be float or bool

#--- struct_weakref
from imre import struct
@struct
class Point:
    x: float
from weakref import ref  # error: unsupported sealed standard-library export weakref.ref
ref(Point(1.0))

#--- struct_optional_identity
from imre import struct
@struct
class Point:
    x: float
def same(a: Point | None, b: Point | None) -> bool:
    return a is b  # error: imre.struct values have no observable identity; compare them with ==

#--- struct_wrong_argument
from imre import struct
@struct
class Point:
    x: float
Point(True)  # error: expected float, got bool

#--- struct_custom_eq
from imre import struct
@struct
class Point:
    x: float
    def __eq__(self, other: object) -> bool:  # error: imre.struct supports required fields and ordinary instance methods
        return True

#--- struct_post_init
from imre import struct
@struct
class Point:
    x: float
    def __post_init__(self) -> None:  # error: imre.struct supports required fields and ordinary instance methods
        print(self.x)

#--- struct_erased_identity
from imre import struct
@struct
class Point:
    x: float

def hold(value: object) -> object:
    return value
p = Point(1.0)
print(hold(p) is hold(p))  # error: operand has no fixed native type. Use a concrete type

#--- unproven_post_init_conversion
from dataclasses import dataclass
@dataclass(frozen=True)
class Wrapper:
    value: dict[str, int]
    def __post_init__(self) -> None:
        print("wrapper callback")
@dataclass(frozen=True)
class Holder:
    data: Wrapper
    def __post_init__(self) -> None:
        if isinstance(self.data, dict):
            object.__setattr__(self, "data", Wrapper(value=self.data))  # error: __setattr__ has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
Holder({"a": 1})

#--- asdict_copy_unknown_keyword
from dataclasses import asdict, dataclass
from typing import Self
@dataclass(frozen=True)
class Option:
    preview: bool = False
    def updated(self: Self, **kwargs) -> Self:
        return type(self)(**{**asdict(self), **kwargs})
Option().updated(unknown=True)  # error: unknown field in asdict constructor expansion

#--- post_init_parameter
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
    def __post_init__(self, argument: int) -> None:  # error: __post_init__ must be an instance method taking only self
        pass

#--- post_init_return
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
    def __post_init__(self) -> int:  # error: __post_init__ must return None
        return 1

#--- post_init_static
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
    @staticmethod  # error: __post_init__ must be an instance method taking only self
    def __post_init__(self: int) -> None:
        pass

#--- wrong_default
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int = True  # error: default requires exact type int, got bool

#--- wrong_field_assignment
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
item = Item(1)
item.value = False  # error: expected int, got bool

#--- wrong_constructor
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
item = Item(True)  # error: expected int, got bool

#--- missing_field
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
item = Item()  # error: missing required argument "value"

#--- extra_field
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
item = Item(1, extra=2)  # error: unexpected keyword argument "extra"

#--- keyword_only_positional
from dataclasses import dataclass, field
@dataclass(kw_only=True)
class Item:
    value: int
Item(1)  # error: too many positional arguments

#--- field_keyword_only
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int = field(kw_only=True)
Item(1)  # error: too many positional arguments

#--- non_default_after_default
from dataclasses import dataclass, field
@dataclass
class Item:
    first: int = 1
    second: int  # error: a required positional dataclass field cannot follow a field with a default

#--- mutable_default
from dataclasses import dataclass, field
@dataclass
class Item:
    values: list[int] = []  # error: dataclass defaults must be scalar literals; use field(default_factory=list, dict, or set) for fresh containers

#--- wrong_factory
from dataclasses import dataclass, field
@dataclass
class Item:
    values: list[int] = field(default_factory=dict)  # error: a default factory must match its exact list, dict, set, or Counter field type

#--- default_and_factory
from dataclasses import dataclass, field
@dataclass
class Item:
    values: list[int] = field(default=None, default_factory=list)  # error: field cannot specify both default and default_factory

#--- field_init_false
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int = field(default=1, init=False)  # error: unsupported dataclass field option "init"

#--- field_metadata
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int = field(metadata={})  # error: unsupported dataclass field option "metadata"

#--- field_hash
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int = field(hash=False)  # error: unsupported dataclass field option "hash"

#--- nonliteral_option
from dataclasses import dataclass, field
@dataclass(frozen=bool(1))  # error: dataclass flags require literal True or False
class Item:
    value: int

#--- ordering
from dataclasses import dataclass, field
@dataclass(order=True)  # error: unsupported dataclass option "order"
class Item:
    value: int

#--- unsafe_hash
from dataclasses import dataclass, field
@dataclass(unsafe_hash=True)  # error: unsupported dataclass option "unsafe_hash"
class Item:
    value: int

#--- weakref_slot
from dataclasses import dataclass, field
@dataclass(slots=True, weakref_slot=True)  # error: unsupported dataclass option "weakref_slot"
class Item:
    value: int

#--- no_initializer
from dataclasses import dataclass, field
@dataclass(init=False)  # error: a fixed class requires an explicit or generated __init__ method
class Item:
    value: int

#--- duplicate_decorator
from dataclasses import dataclass, field
@dataclass  # error: class decorators cannot be stacked
@dataclass
class Item:
    value: int

#--- frozen_assignment
from dataclasses import dataclass, field
@dataclass(frozen=True)
class Item:
    value: int
item = Item(1)
item.value = 2  # error: frozen dataclass fields cannot be reassigned

#--- frozen_augmentation
from dataclasses import dataclass, field
@dataclass(frozen=True)
class Item:
    value: int
item = Item(1)
item.value += 2  # error: frozen dataclass fields cannot be reassigned

#--- frozen_unpacked_target
from dataclasses import dataclass, field
@dataclass(frozen=True)
class Item:
    value: int
item = Item(1)
item.value, other = (2, 3)  # error: frozen dataclass fields cannot be reassigned

#--- frozen_method_assignment
from dataclasses import dataclass, field
@dataclass(frozen=True)
class Item:
    value: int
    def change(self) -> None:
        self.value = 2  # error: frozen dataclass fields cannot be reassigned

#--- frozen_explicit_initializer
from dataclasses import dataclass, field
@dataclass(frozen=True)  # error: frozen dataclasses require a generated initializer
class Item:
    value: int
    def __init__(self, value: int) -> None:
        self.value = value

#--- property_assignment
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
    @property
    def double(self) -> int:
        return self.value * 2
item = Item(1)
item.double = 3  # error: properties are read-only

#--- property_augmentation
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
    @property
    def double(self) -> int:
        return self.value * 2
item = Item(1)
item.double += 3  # error: properties are read-only

#--- property_call
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
    @property
    def double(self) -> int:
        return self.value * 2
Item(1).double()  # error: an indirect call requires a nonoptional exact Callable value

#--- property_extra_parameter
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
    @property  # error: a property getter must take only self
    def double(self, extra: int) -> int:
        return self.value * 2

#--- frozen_property_setter_assignment
from dataclasses import dataclass, field
@dataclass(frozen=True)
class Item:
    value: int
    @property
    def double(self) -> int:
        return self.value * 2
    @double.setter
    def double(self, value: int) -> None:
        print(value)
Item(1).double = 4  # error: frozen dataclass fields cannot be reassigned

#--- cached_property_has_no_setter
from functools import cached_property
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
    @cached_property
    def double(self) -> int:
        return self.value * 2
    @double.setter  # error: a property setter needs its preceding getter
    def double(self, value: int) -> None:
        self.value = value // 2

#--- property_wrong_return
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
    @property
    def double(self) -> int:
        return "wrong"  # error: expected int, got str

#--- property_wrong_return_read
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
    @property
    def double(self) -> int:
        return "wrong"  # error: expected int, got str
print(Item(3).double)

#--- classmethod_wrong_return
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
    @classmethod
    def make(cls, value: int) -> "Item":
        return "wrong"  # error: expected main.Item, got str

#--- classmethod_missing_receiver
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
    @classmethod  # error: this method's first positional parameter must be named "cls"
    def make(value: int) -> "Item":
        return cls(value)

#--- classmethod_wrong_receiver
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
    @classmethod  # error: this method's first positional parameter must be named "cls"
    def make(self, value: int) -> "Item":
        return Item(value)

#--- classmethod_receiver_rebind
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
    @classmethod
    def make(cls, value: int) -> "Item":
        cls = Item  # error: rebinding a builtin, definition, or imported module is unsupported
        return cls(value)

#--- mixed_descriptors
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
    @staticmethod  # error: method decorators cannot be stacked
    @classmethod
    def make(cls, value: int) -> "Item":
        return cls(value)

#--- self_outside_method
from typing import Self
def identity(value: Self) -> Self:  # error: Self is supported only inside a fixed class
    return value

#--- compared_float_list
from dataclasses import dataclass, field
@dataclass
class Item:
    values: list[float]  # error: generated dataclass equality cannot compare float-containing containers; use field(compare=False) or dataclass(eq=False)

#--- compared_float_tuple
from dataclasses import dataclass, field
@dataclass
class Item:
    values: tuple[float, int]  # error: generated dataclass equality cannot compare float-containing containers; use field(compare=False) or dataclass(eq=False)

#--- compared_optional_float_map
from dataclasses import dataclass, field
@dataclass
class Item:
    values: dict[str, float | None]  # error: generated dataclass equality cannot compare float-containing containers; use field(compare=False) or dataclass(eq=False)

#--- loop_method_starred_arguments
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
    def items(self, value: int) -> list[int]:
        return [value]
for value in Item(1).items(*[2]):  # error: starred argument requires a fixed tuple
    print(value)

#--- loop_method_expanded_keywords
from dataclasses import dataclass, field
@dataclass
class Item:
    value: int
    def items(self, value: int) -> list[int]:
        return [value]
for value in Item(1).items(**{'value': 2}):  # error: keyword argument unpacking is unsupported
    print(value)

#--- dataclasses_shadow
from dataclasses import dataclass  # error: standard-library shadowing is unsupported: "dataclasses"
#+++ dataclasses.py
def dataclass(value: int) -> int:
    return value

#--- unknown_export
from dataclasses import unknown_export  # error: unsupported sealed standard-library export dataclasses.unknown_export
