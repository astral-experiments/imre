# Compare integer bit operations, divmod, list.extend, and str.rstrip with CPython.

#--- negative_left_shift
#: raises ValueError
print("before")
print(1 << -1)

#--- negative_right_shift
#: raises ValueError
print("before")
print(1 >> -1)

#--- divmod_zero
#: raises ZeroDivisionError
print("before")
pair = divmod(3, 0)

#--- float_divmod_zero
#: raises ZeroDivisionError
print("before")
pair = divmod(1.0, 0)

#--- extend_zero_step
#: raises ValueError
values = [1]
print("before")
values.extend(range(0, 3, 0))

#--- bitwise_bool
print(True & False)  # error: expected int, got bool

#--- bitwise_float
print(1.0 | 2)  # error: expected int, got float

#--- bitwise_string
print("x" ^ 1)  # error: expected int, got str

#--- shift_float
print(1 << 2.0)  # error: expected int, got float

#--- invert_float
print(~1.0)  # error: expected int, got float

#--- invert_bool
print(~True)  # error: expected int, got bool

#--- optional_integer
def bad(value: int | None) -> int:
    return value & 3  # error: expected int, got int | None

#--- divmod_bool
pair = divmod(True, 2)  # error: expected int, got bool

#--- divmod_missing
pair = divmod(1)  # error: divmod has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- divmod_extra
pair = divmod(1, 2, 3)  # error: divmod has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- divmod_keyword
pair = divmod(1, y=2)  # error: keyword arguments are unsupported for this builtin

#--- divmod_not_callable
divmod = 1
print(divmod(8, 2))  # ty: ignore[call-non-callable]  # error: an indirect call requires a nonoptional exact Callable value

#--- extend_integer
values = [1]
values.extend(2)  # error: iteration requires a concrete list, dictionary, set, string, bytes, or range

#--- extend_wrong_type
values: list[int] = [1]
values.extend(["wrong"])  # error: expected int, got str

#--- extend_heterogeneous_tuple
values: list[int] = [1]
values.extend((2, "wrong"))  # error: expected int, got str

#--- extend_bool
values: list[int] = [1]
values.extend((True,))  # error: expected int, got bool

#--- extend_missing
values = [1]
values.extend()  # error: extend: supported list methods are append(value), insert(index, value), extend(iterable), pop(), and clear()

#--- extend_extra
values = [1]
values.extend([2], [3])  # error: extend: supported list methods are append(value), insert(index, value), extend(iterable), pop(), and clear()

#--- extend_keyword
values = [1]
values.extend(iterable=[2])  # error: keyword arguments are unsupported for this builtin

#--- extend_optional
def bad(values: list[int] | None) -> None:
    values.extend([1])  # error: extend has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- rstrip_integer
print("x".rstrip(1))  # error: expected str, got int

#--- rstrip_bytes
print("x".rstrip(b"x"))  # error: expected str, got bytes

#--- rstrip_extra
print("x".rstrip("x", "y"))  # error: too many positional arguments

#--- rstrip_keyword
print("x".rstrip(chars="x"))  # error: parameter "chars" is positional-only

#--- sorted_float_key
values = sorted([1, 2], key=lambda value: float(value))  # error: sorted keys require int, bool, str, bytes, POSIX paths, or fixed tuples of ordered scalar fields. Float fields are supported only in flat tuples

#--- sorted_optional_key
def key(value: int) -> int | None:
    return value
values = sorted([1], key=key)  # error: sorted keys require int, bool, str, bytes, POSIX paths, or fixed tuples of ordered scalar fields. Float fields are supported only in flat tuples

#--- sorted_mutable_composite_key
values = sorted([1], key=lambda value: (value, [value]))  # error: sorted keys require int, bool, str, bytes, POSIX paths, or fixed tuples of ordered scalar fields. Float fields are supported only in flat tuples

#--- sorted_reverse_integer
values = sorted([1], reverse=1)  # error: expected bool, got int

#--- sorted_extra_positional
values = sorted([1], None)  # error: sorted requires one positional iterable

#--- list_sort_positional
values = [1]
values.sort(None)  # error: list.sort accepts only keyword arguments

#--- list_sort_float_key
values = [1]
values.sort(key=lambda i: float(i))  # error: sorted keys require int, bool, str, bytes, POSIX paths, or fixed tuples of ordered scalar fields. Float fields are supported only in flat tuples

#--- list_sort_mutable_tuple_key
values = [1]
values.sort(key=lambda i: (i, [i]))  # error: sorted keys require int, bool, str, bytes, POSIX paths, or fixed tuples of ordered scalar fields. Float fields are supported only in flat tuples

#--- list_sort_keyword
values = [1]
values.sort(direction=True)  # error: sort accepts key and reverse once each

#--- list_sort_reverse_type
values = [1]
values.sort(reverse=1)  # error: expected bool, got int

#--- join_wrong_element
print(",".join([1]))  # error: expected str, got int

#--- join_keyword
print(",".join(iterable=["x"]))  # error: keyword arguments are unsupported for this builtin

#--- replace_wrong_type
print("x".replace("x", 1))  # error: expected str, got int
