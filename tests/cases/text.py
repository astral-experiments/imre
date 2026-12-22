# Compare native text parsing, fixed regexes and bounded URL decoding with CPython.

#--- query_nontext
from urllib.parse import parse_qs
print(parse_qs(1))  # error: parse_qs requires a string or bytes query

#--- query_mixed_layouts
from urllib.parse import parse_qs
parse_qs('a=1')['a'].append(b'x')  # error: expected str, got bytes

#--- uuid_subclass_key
from uuid import UUID
class Ticket(UUID):
    pass
def lookup(key: UUID, query: UUID) -> str:
    values: dict[UUID, str] = {key: 'found'}  # error: dictionary keys must be int, str, bytes, Path, or immutable scalar tuples
    return values[query]
print(lookup(Ticket(int=1), UUID(int=1)))

#--- decimal_ordering
from decimal import Decimal
print(Decimal("1.00") < Decimal(1))  # error: native Decimal numeric comparisons are unsupported

#--- decimal_float_equality
from decimal import Decimal
print(Decimal("1.00") == 1.0)  # error: native Decimal numeric comparisons are unsupported

#--- decimal_fallback_invalid_call
from decimal import Decimal
def compare(): return Decimal('1') == '1'
def needs_int(value: int): pass
def invalid(): needs_int('invalid')  # error: [invalid-argument-type] Argument to function `needs_int` is incorrect
print(compare())

#--- formatter_unknown_export
from _string import no_such_export  # error: unsupported sealed standard-library export _string.no_such_export

#--- formatter_unknown_neighbor
import _string, missing_formatter_neighbor  # error: cannot resolve first-party module "missing_formatter_neighbor" under .

#--- formatter_nested_argument
from _string import formatter_parser
def number(item: int) -> int:
    return item
formatter_parser(number("bad"))  # error: expected int, got str

#--- isalnum_union_descriptor_receiver
def test(value: str | int) -> bool:  # error: finite unions support str | bytes and nullable exact types
    return str.isalnum(value)

#--- isalnum_nested_descriptor_argument
def required(value: int) -> int:
    return value
str.isalnum(required())  # error: missing required argument "value"

#--- ord_nested_argument
def required(x: str) -> str:
    return x
ord(c=required())  # error: missing required argument "x"

#--- quote_from_bytes_unrelated_return
from urllib.parse import quote_from_bytes as escape
def fetch() -> int:
    return "wrong"  # error: expected int, got str
print(escape(b"/"), fetch())

#--- splitlines_nested_argument
def number(value: int) -> int:
    return value
"x".splitlines(number("x"))  # error: expected int, got str

#--- isspace_nested_argument
def number(value: int) -> int:
    return value
"x".isspace(number("x"))  # error: expected int, got str

#--- splitlines_unproven_unpack
def lines(options: list[int]) -> list[str]:
    return "x".splitlines(*options)  # error: argument unpacking requires a source-defined function or method

#--- expandtabs_deprecated_index
class Width:
    def __index__(self) -> bool:
        return True
'x'.expandtabs(Width())  # error: __index__ returning bool requires Python's deprecation warning

#--- expandtabs_dynamic_args
def run(args: list[int]) -> str:
    return 'x'.expandtabs(*args)  # error: argument unpacking requires a source-defined function or method

#--- split_bytes
"abc".split(b"b")  # error: expected str, got bytes

#--- split_wrong_limit
"abc".split("b", True)  # error: expected int, got bool

#--- split_duplicate
"abc".split("b", sep="c")  # error: multiple values for argument "sep"

#--- split_unknown_keyword
"abc".split(limit=1)  # error: unexpected keyword argument "limit"

#--- split_extra
"abc".split("b", 1, 2)  # error: too many positional arguments

#--- strip_keyword
"abc".strip(chars="c")  # error: parameter "chars" is positional-only

#--- strip_wrong_type
"abc".lstrip(1)  # error: expected str, got int

#--- startswith_mixed_tuple
"abc".startswith(("x", 1))  # error: prefix or suffix tuple elements must be str

#--- startswith_bounds
"abc".startswith("a", 0)  # error: too many positional arguments

#--- endswith_keyword
"abc".endswith(suffix="c")  # error: parameter "suffix" is positional-only

#--- find_keyword
"abc".find("a", start=0)  # error: parameter "start" is positional-only

#--- find_end
"abc".find("a", 0, 1)  # error: too many positional arguments

#--- find_wrong_start
"abc".find("a", 1.5)  # error: expected int, got float

#--- partition_keyword
"abc".partition(sep="b")  # error: parameter "sep" is positional-only

#--- partition_missing
"abc".partition()  # error: missing required argument "sep"

#--- translate_sequence
def tr(table: list[str]) -> str:
    return "a".translate(table)  # error: str.translate requires an exact plain dictionary

#--- translate_counter_missing
from collections import Counter
table = Counter({97: 98})
"a".translate(table)  # error: unsupported str.translate dictionary layout or missing-key protocol

#--- translate_nested_keyword
def number(value: int, /) -> int:
    return value
"a".translate(table=number(value=1))  # error: parameter "value" is positional-only

#--- quote_safe_type
from urllib.parse import quote
quote("abc", safe=1)  # error: unsupported URL quoting type for safe

#--- unquote_codec_type
from urllib.parse import unquote
unquote("abc", encoding=1)  # error: unsupported URL quoting type for encoding

#--- unquote_unknown_keyword
from urllib.parse import unquote
unquote("abc", codec="ascii")  # error: unexpected keyword argument "codec"

#--- unknown_url_export
from urllib.parse import no_such_url_export  # error: unsupported sealed standard-library export urllib.parse.no_such_url_export

#--- escaped_unquote
from urllib.parse import unquote
callback = unquote  # error: cannot resolve the value of "unquote" at this read

#--- unused_invalid_method
def unused(value: str) -> str:
    return value.strip(chars="x")  # error: parameter "chars" is positional-only

#--- regex_unchecked_subscript
import re
print(re.match("x", "y")[0])  # error: guard the match subscript with `if match` or `if match is not None`

#--- regex_dynamic_subscript
import re
def bad(i: int):
    if m := re.match("(x)", "x"):
        print(m[i])  # error: regex groups require a literal integer index or string name

#--- regex_optional_rows
import re
print(re.findall("(yes|no)?:(.*)", ":"))  # error: re.findall has no native collector for this pattern

#--- regex_optional_subscript
import re
def bad() -> str:
    for m in re.finditer("(x)?y", "y"):
        return m[1]  # error: expected str, got str | None
    return ""

#--- regex_rebound_compile
import re
def f(new: str) -> None:
    pattern = "(a)"
    pattern = new
    re.compile(pattern)  # error: re.compile has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
f("b")

#--- regex_non_pattern
import re
re.compile(17)  # error: re.compile requires a literal str pattern

#--- regex_flags
import re
re.compile("x", re.IGNORECASE)  # error: fixed regex flags must be literal integers or re.ASCII, re.MULTILINE, re.VERBOSE or re.UNICODE, optionally combined with |

#--- regex_compiled_flags
import re
p = re.compile("x")
re.search(p, "x", re.UNICODE)  # error: cannot apply flags to a compiled pattern

#--- regex_search_bytes
import re
re.search("x", b"x")  # error: [no-matching-overload] No overload of function `search` matches arguments

#--- regex_dynamic_group
import re
def bad(index: int) -> None:
    if m := re.search("(x)", "x"):
        m.group(index)  # error: regex groups require a literal integer index or string name

#--- regex_match_bounds
import re
re.compile("x").search("text", 2)  # error: a regex pattern supports search, match, fullmatch, finditer, and sub or subn with a literal replacement

#--- regex_backreference
import re
re.compile(r"(x)\1")  # error: bad escape \1

#--- regex_interior_end_anchor
import re
re.compile("x$y")  # error: the $ anchor is supported only at the end of a pattern

#--- regex_branch_group_arity
import re
def bad(first: bool) -> None:
    if first:
        match = re.match("(a)", "a")
    else:
        match = re.match("(a)(b)", "ab")
    print(match.groups())  # error: groups() requires a statically known fixed pattern

#--- regex_optional_group_as_str
import re
def bad() -> str:
    if m := re.search("(?P<x>x)?z", "z"):
        a, = m.groups()
        return a  # error: expected str, got str | None
    return ""

#--- regex_aliased_dict_as_str
import re
def bad() -> str:
    match = re.search("(?P<x>x)", "x")
    if match is None:
        return ""
    groups = match.groupdict()
    alias = groups
    alias["x"] = None
    return groups["x"]  # error: expected str, got str | None

#--- regex_nested_repeat
import re
re.compile("(x?)*")  # error: repeating a nullable expression or capture is not supported

#--- findall_dynamic
import re
def bad(p: str) -> None:
    print(re.findall(p, "a"))  # error: re.findall requires a literal pattern to determine the result type

#--- fullmatch_dynamic
import re
def bad(p: str) -> None:
    print(re.fullmatch(p, "x"))  # error: expected a literal or compiled regex pattern

#--- fullmatch_lookahead
import re
re.fullmatch("(?=a)a", "a")  # error: unsupported regex group, assertion, or inline flag

#--- finditer_nullable
import re
re.finditer("a?", "a")  # error: finditer requires a known fixed pattern that cannot match an empty string

#--- sub_nullable_choice
import re
re.sub("a?|b", "", "x")  # error: regex substitution requires a fixed pattern that cannot match an empty string

#--- subn_nullable_choice
import re
re.compile("(a+|b)?").subn("!", "x")  # error: regex substitution requires a fixed pattern that cannot match an empty string

#--- finditer_nullable_choice
import re
re.finditer("a?|b", "x")  # error: finditer requires a known fixed pattern that cannot match an empty string

#--- repeat_nullable_choice
import re
re.compile("(?:a?|b)+")  # error: repeating a nullable expression or capture is not supported

#--- sub_count_is_not_flags
import re
re.sub("a", "b", "a", 8)  # error: re.sub expects a literal str pattern, a literal str replacement, and a str input

#--- subn_nullable
import re
re.subn("a*", "x", "a")  # error: regex substitution requires a fixed pattern that cannot match an empty string

#--- subn_invalid_group
import re
re.subn("(a)", r"\2", "none")  # error: unknown replacement group

#--- escape_invalid_type
import re
re.escape(42)  # error: re.escape expects str or bytes

#--- purge_invalid_arity
import re
re.purge("a")  # error: re.purge takes no arguments

#--- sub_nullable
import re
re.sub("x*", "!", "xxx")  # error: regex substitution requires a fixed pattern that cannot match an empty string

#--- sub_text_after_bytes_layout
#: why Only the text pattern can consume a character outside the byte range.
import re
bytes_pat = re.compile(br'(?:(?P<a>x)|[^\x00-\xff])?')
text_pat = re.compile(r'(?:(?P<a>x)|[^\x00-\xff])?')
print(text_pat.sub('m', ''))  # error: regex substitution requires a fixed pattern that cannot match an empty string

#--- sub_invalid_group
import re
re.sub("(x)", r"\2", "none")  # error: unknown replacement group

#--- sub_unclosed_group
import re
re.sub("(x)", r"\g<1", "none")  # error: unterminated replacement group

#--- sub_dynamic_template
import re
def bad(s: str) -> str:
    return re.sub("x", s, "x")  # error: re.sub expects a literal str pattern, a literal str replacement, and a str input

#--- regex_invalid_before_split
import re
re.compile("[")  # error: unclosed regex character class
pattern = re.compile(b"x")
print(pattern.split(b"xy"))

#--- regex_invalid_unused
import re
def unused() -> None:
    re.compile("[")  # error: unclosed regex character class
