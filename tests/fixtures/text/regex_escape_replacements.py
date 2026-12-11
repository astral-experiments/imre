# Escaped replacement and backreference cases from CPython 3.14.5, Lib/test/test_re.py.
import re

assert re.sub(r'(\S)\s+(\S)', r'\1 \2', 'hello  there') == 'hello there'
assert re.sub(r'(?P<unk>x)', r'\g<1>\g<1>\b', 'xx') == 'xx\bxx\b'
assert re.sub(r'\r\n', r'\n', 'abc\r\ndef\r\n') == 'abc\ndef\n'
assert re.sub('\r\n', r'\n', 'abc\r\ndef\r\n') == 'abc\ndef\n'
assert re.sub(r'\r\n', '\n', 'abc\r\ndef\r\n') == 'abc\ndef\n'
assert re.sub('\r\n', '\n', 'abc\r\ndef\r\n') == 'abc\ndef\n'
