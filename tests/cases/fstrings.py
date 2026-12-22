# Compare sealed scalar f-strings with CPython, including ownership and file effects.

#--- shadowed_hex
def hex(value: int) -> str:
    return "shadow"
print(hex(15), f"{15:#x}")

#--- tab_expression_indentation
print(f"""{
	1
}""")

#--- tab_code_indentation
if True:
	print(f"{1}")

#--- continuation_padding
def message() -> str:
    	# This comment does not start a statement.
    return (
	f"{4}"
    )
print(message())

#--- blank_line_padding
if True:

    print(f"{4}")

#--- shadowed_ascii
def ascii(value: str) -> str:
    return "shadow: " + value
print(ascii("é"))
print(f"{'é'!a}")

#--- descriptor_user_repr
class Item:
    def __repr__(self) -> str:
        return "é"
print(repr([Item()]))

#--- nested_user_repr
class Item:
    def __repr__(self) -> str:
        return "é"
print(ascii([Item()]))

#--- ascii_conversion
print(f"{1!a}")

#--- repr_conversion
print(f"{1!r}:{True!r}:{None!r}")

#--- literal_control_characters
value = 7
print(f"""first
	literal tab {value}
literal form feed
last""")

#--- nested_literal_whitespace
print(f"""outer:{"""inner
	text
form feed"""}:end""")

#--- debug_field
value = 1
print(f"{value=}")

#--- debug_str_conversion
value = 1
print(f"{value=!s}")

#--- debug_empty_spec
value = 1
print(f"{value=:}")

#--- integer_width_spec
print(f"{1:+5d}")

#--- string_format_spec
print(f"{'text':s}")

#--- dynamic_empty_format_spec
spec = ""
print(f"{1:{spec}}")

#--- literal_empty_dynamic_spec
print(f"{1:{''}}")

#--- nested_empty_dynamic_spec
print(f"{1:{f''}}")

#--- excessive_precision_spec
print(f"{1:.1001f}")

#--- ascii_format_spec
#: raises ValueError
print(f"{1!a:+d}")

#--- late_field
#: raises ValueError
def field(number: int) -> int:
    print(number)
    if number == 2:
        raise ValueError("late field")
    return number
print(f"{field(1)}:{field(2)}:{field(3)}")

#--- missing_item
#: raises KeyError
values = {"present": "owned value"}
print("before")
print(f"{values['present']}:{values['missing']}")

#--- hex_noninteger
print(hex("15"))  # error: hex() requires an int or bool

#--- decimal_float
print(f"{1.5:+}")  # error: decimal integer formats require an unconverted int or bool

#--- decimal_conversion
print(f"{1!r:+d}")  # error: decimal integer formats require an unconverted int or bool

#--- numeric_string_conversion
print(f"{1!s:.2f}")  # error: numeric format specifications require an unconverted int, float, or bool

#--- numeric_string_field
print(f"{'text':.2f}")  # error: numeric format specifications require an unconverted int, float, or bool

#--- dict_field
values = {1: 2}
print(f"{values}")  # error: unsupported value type for default f-string conversion

#--- tuple_field
print(f"{(1, 2)}")  # error: unsupported value type for default f-string conversion

#--- optional_integer_field
def render(value: int | None) -> str:
    return f"{value}"  # error: unsupported value type for default f-string conversion
print(render(1))

#--- builtin_rebinding
def render() -> None:
    str = 101  # error: rebinding a builtin, definition, or imported module is unsupported
    print(f"{str!s}")
render()

#--- surrogate_literal_span
print(f"\uD800{1}")  # error: surrogate string escapes are unsupported; strings must be valid UTF-8

#--- surrogate_long_escape
print(f"{1}\U0000DFFF")  # error: surrogate string escapes are unsupported; strings must be valid UTF-8

#--- surrogate_literal_without_field
print(f"\uD800")  # error: surrogate string escapes are unsupported; strings must be valid UTF-8

#--- surrogate_adjacent_ordinary
print(rf"{1}" "\uD800")  # error: surrogate string escapes are unsupported; strings must be valid UTF-8

#--- surrogate_inner_ordinary
print(rf"{'\uD800'}")  # error: surrogate string escapes are unsupported; strings must be valid UTF-8

#--- surrogate_inner_fstring
print(rf"{f'\uD800{1}'}")  # error: surrogate string escapes are unsupported; strings must be valid UTF-8

#--- form_feed_expression_indentation
#: error main.py: line 2: form feeds are unsupported in indentation
print(f"""{
1
}""")

#--- unused_unsupported_field
def unused() -> str:
    return f"{(1, 2)}"  # error: unsupported value type for default f-string conversion
print(1)

#--- unused_dynamic_field
def unused() -> str:
    return f"{eval('1')}"  # error: builtins.eval cannot execute Python source at runtime. Define the handlers as Python functions and select one by name
print(1)
