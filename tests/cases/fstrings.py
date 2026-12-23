# Compare sealed scalar f-strings with CPython, including ownership and file effects.

#--- nested_literal_whitespace
print(f"""outer:{"""inner
	text
form feed"""}:end""")

#--- literal_empty_dynamic_spec
print(f"{1:{''}}")

#--- ascii_format_spec
#: raises ValueError
print(f"{1!a:+d}")

#--- hex_noninteger
print(hex("15"))  # error: hex() requires an int or bool

#--- decimal_conversion
print(f"{1!r:+d}")  # error: decimal integer formats require an unconverted int or bool

#--- numeric_string_conversion
print(f"{1!s:.2f}")  # error: numeric format specifications require an unconverted int, float, or bool

#--- tuple_field
print(f"{(1, 2)}")  # error: unsupported value type for default f-string conversion

#--- surrogate_literal_without_field
print(f"\uD800")  # error: surrogate string escapes are unsupported; strings must be valid UTF-8

#--- form_feed_expression_indentation
#: error main.py: line 2: form feeds are unsupported in indentation
print(f"""{
1
}""")
