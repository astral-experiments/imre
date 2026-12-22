# Compare sealed POSIX paths, directory consumption, and filesystem effects.

#--- missing_nested_walk_option
from pathlib import Path
def option(required: bool) -> bool:
    return required
Path('a').relative_to(walk_up=option())  # error: missing required argument "required"

#--- missing_nested_constructor_value
from pathlib import Path
def required(x: int) -> int:
    return x
Path(wrong=required())  # error: missing required argument "x"

#--- missing_nested_fspath_value
from pathlib import Path
import os
def required(x: int) -> str:
    return 'a'
os.fspath(required())  # error: missing required argument "x"

#--- expanded_segments
from pathlib import Path
Path(*['a', 'b'])  # error: argument unpacking requires a source-defined function or method

#--- wrong_join
from pathlib import Path
Path('a') / 1  # error: a filesystem path requires str or pathlib.Path, got int

#--- unknown_nested_joinpath_value
from pathlib import Path
def real(x: int) -> int:
    return x
Path('a').joinpath(wrong=real(unknown=1))  # error: unexpected keyword argument "unknown"

#--- with_name_type
from pathlib import Path
Path('a').with_name(Path('b'))  # error: expected str, got pathlib.Path

#--- open_repeated_update
from pathlib import Path
Path('a').open('r++')  # error: unsupported native Path.open mode

#--- open_binary_encoding
from pathlib import Path
Path('a').open('rb', encoding='utf-8')  # error: binary Path.open does not accept an encoding

#--- open_dynamic_mode
from pathlib import Path
mode = 'r'
Path('a').open(mode)  # error: Path.open requires a literal mode

#--- open_other_errors
from pathlib import Path
open('a', errors='surrogateescape')  # error: text open requires errors=None, 'strict' or 'backslashreplace' as a literal

#--- open_binary_policy
from pathlib import Path
open('a', 'rb', errors='backslashreplace')  # error: keyword arguments are unsupported for this builtin

#--- mkdir_descriptor
from pathlib import Path
import os
os.mkdir('new', dir_fd=3)  # error: unexpected keyword argument "dir_fd"

#--- glob_dynamic
from pathlib import Path
import glob, sys
glob.glob(sys.argv[1])  # error: glob.glob requires a literal pathname and fixed boolean flags

#--- glob_no_recursion
from pathlib import Path
import glob
glob.glob('**/*.h')  # error: glob.glob supports a filename pattern after a fixed directory and optional **/ with recursive=True

#--- glob_extra_wildcard
from pathlib import Path
import glob
glob.glob('include/*/**/thing', recursive=True)  # error: glob.glob supports a filename pattern after a fixed directory and optional **/ with recursive=True

#--- glob_root
from pathlib import Path
import glob
glob.glob('*.h', root_dir='include')  # error: unexpected keyword argument "root_dir"

#--- os_walk_bytes
from pathlib import Path
import os
list(os.walk(b'a'))  # error: a filesystem path requires str or pathlib.Path, got bytes

#--- listdir_index
from pathlib import Path
import os
class FD:
    def __index__(self) -> int: return 3
    def __fspath__(self) -> str: return '.'
os.listdir(FD())  # error: os.listdir requires a fixed text or bytes path, or None. File descriptors are unsupported

#--- os_walk_error_handler
from pathlib import Path
import os
list(os.walk('.', onerror=print))  # error: os.walk requires onerror=None

#--- chdir_fd
from pathlib import Path
import os
os.chdir(3)  # error: expected str, bytes or pathlib.Path

#--- disk_usage_fd
from pathlib import Path
import shutil
shutil.disk_usage(1)  # error: expected str, bytes or pathlib.Path

#--- open_repeated_mode
from pathlib import Path
Path('a').open('r', mode='w')  # error: unexpected or repeated Path.open argument

#--- incorrect_union_alias
from pathlib import Path
from typing import Union
TextPath = Union[Path, str]
def f(p: TextPath) -> None:
    p = Path(p)
    p = 12  # error: expected str | pathlib.Path, got int
f('a')

#--- path_narrowing_in_loop
from pathlib import Path
def f(p: Path | str) -> None:
    p = Path(p)
    for i in range(2):
        print(p.name)  # error: field access requires a fixed class instance
        p = 'a'
f('b')

#--- invalid_union_member
from pathlib import Path
from typing import Union, Literal
Bad = Union[str, Literal]  # error: cannot resolve the value of "Union" at this read

#--- wrong_annotation
from pathlib import Path
value: Path = 'a'  # error: expected pathlib.Path, got str

#--- wrong_list_element
from pathlib import Path
values: list[Path] = [Path('a'), 'b']  # error: expected pathlib.Path, got str

#--- wrong_field_write
from pathlib import Path
class Item:
    path: Path
    def __init__(self, path: Path) -> None:
        self.path = path
item = Item(Path('a'))
item.path = 'b'  # error: expected pathlib.Path, got str

#--- optional_access
from pathlib import Path
value: Path | None = None
print(value.name)  # error: field access requires a fixed class instance

#--- mutable_attribute
from pathlib import Path
value = Path('a')
value.name = 'b'  # error: field access requires a fixed class instance

#--- unknown_attribute
from pathlib import Path
print(Path('a').drives)  # error: unsupported native path attribute

#--- path_index
from pathlib import Path
print(Path('a')[0])  # error: indexing requires a typed list or fixed tuple

#--- path_length
from pathlib import Path
print(len(Path('a')))  # error: len has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- mixed_flavor_order
from pathlib import Path
from pathlib import PureWindowsPath
print(Path('a') < PureWindowsPath('b'))  # error: unsupported comparison for these types

#--- windows_sort
from pathlib import Path
from pathlib import PureWindowsPath
sorted([PureWindowsPath('b'), PureWindowsPath('a')])  # error: comparing Python sort keys has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- mixed_path_set
from pathlib import Path
values: set[Path] = {Path('a'), 'a'}  # error: expected pathlib.Path, got str

#--- mixed_path_dict_key
from pathlib import Path
values: dict[Path, int] = {Path('a'): 1, 'a': 2}  # error: expected pathlib.Path, got str

#--- which_mode_type
from pathlib import Path
import shutil
shutil.which('tool', mode='x')  # error: expected int, got str

#--- path_constructor_value
from pathlib import Path
constructor = Path  # error: cannot resolve the value of "Path" at this read
print(constructor('a'))

#--- subclass
from pathlib import Path
class Custom(Path):  # error: the base must be a known fixed-layout class
    pass

#--- reversed_iterator
from pathlib import Path
for value in reversed(Path('.').iterdir()):  # error: reversed requires a list, tuple, string, bytes, or range
    print(value)

#--- iterdir_arguments
from pathlib import Path
for value in Path('.').iterdir(1):  # error: Path.iterdir takes no arguments
    print(value)

#--- predicate_positional
from pathlib import Path
print(Path('.').exists(False))  # error: too many positional arguments

#--- predicate_unknown_keyword
from pathlib import Path
print(Path('.').is_dir(follow_links=False))  # error: unexpected keyword argument "follow_links"

#--- read_argument
from pathlib import Path
Path('a').read_text(1, encoding='utf-8')  # error: expected str, got int

#--- unsupported_method
from pathlib import Path
Path('.').expanduser()  # error: unsupported native Path method

#--- realpath_bytes
from pathlib import Path
import os
os.path.realpath(b'.')  # error: realpath requires a text path

#--- resolve_integer_strict
from pathlib import Path
Path('.').resolve(strict=1)  # error: expected bool, got int

#--- resolve_optional_strict
from pathlib import Path
strict: bool | None = None
Path('.').resolve(strict=strict)  # error: expected bool, got None

#--- resolve_extra_argument
from pathlib import Path
Path('.').resolve(True, False)  # error: too many positional arguments

#--- resolve_extra_keyword
from pathlib import Path
Path('.').resolve(missing_ok=True)  # error: unexpected keyword argument "missing_ok"

#--- resolve_duplicate_strict
from pathlib import Path
Path('.').resolve(True, strict=False)  # error: multiple values for argument "strict"

#--- absolute_argument
from pathlib import Path
Path('.').is_absolute(True)  # error: Path.is_absolute requires 0 positional arguments

#--- builtin_class_pattern
from pathlib import Path
match Path('a'):
    case Path():  # error: class patterns require a statically resolved declared class
        print(1)

#--- unsupported_import
from pathlib import Path
from pathlib import Win32Path  # error: unsupported sealed standard-library export pathlib.Win32Path
Win32Path('a')
