# Compare scoped workspaces and path mutations with CPython 3.14+.

#--- nullcontext_dormant_poison
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import nullcontext  # error: unsupported sealed standard-library export contextlib.nullcontext
def dormant():
    status: int = True

#--- nullcontext_wrong_instance
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import nullcontext  # error: unsupported sealed standard-library export contextlib.nullcontext
def consume(value: nullcontext[int]): pass
consume(True)

#--- cleanup_option_bad_call
from pathlib import Path
from tempfile import TemporaryDirectory
def size(count: int) -> int:
    return count
with TemporaryDirectory(delete=True):
    size('bad')  # error: [invalid-argument-type] Argument to function `size` is incorrect

#--- async_temporary_directory
from pathlib import Path
from tempfile import TemporaryDirectory
async def f() -> None:
    async with TemporaryDirectory():  # error: async with requires a TaskGroup or Semaphore
        pass

#--- async_shadowed_nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import nullcontext  # error: unsupported sealed standard-library export contextlib.nullcontext
async def f(nullcontext: int) -> None:
    async with nullcontext():
        pass

#--- constructor_value
from pathlib import Path
from tempfile import TemporaryDirectory
factory = TemporaryDirectory  # error: cannot resolve the value of "TemporaryDirectory" at this read

#--- manager_annotation
from pathlib import Path
from tempfile import TemporaryDirectory
def use(value: TemporaryDirectory) -> None:  # error: unsupported exact type annotation
    pass

#--- manual_enter
from pathlib import Path
from tempfile import TemporaryDirectory
print(TemporaryDirectory().__enter__())  # error: __enter__ has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- manual_cleanup
from pathlib import Path
from tempfile import TemporaryDirectory
TemporaryDirectory().cleanup()  # error: cleanup has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- manager_attribute
from pathlib import Path
from tempfile import TemporaryDirectory
print(TemporaryDirectory().name)  # error: field access requires a fixed class instance

#--- unknown_option
from pathlib import Path
from tempfile import TemporaryDirectory
with TemporaryDirectory(encoding='utf-8'):  # error: unexpected keyword argument "encoding"
    pass

#--- wrong_directory
from pathlib import Path
from tempfile import TemporaryDirectory
with TemporaryDirectory(dir=1):  # error: expected str, got int
    pass

#--- bytes_directory
from pathlib import Path
from tempfile import TemporaryDirectory
with TemporaryDirectory(dir=b'.'):  # error: expected str, got bytes
    pass

#--- wrong_prefix
from pathlib import Path
from tempfile import TemporaryDirectory
with TemporaryDirectory(prefix=1):  # error: expected str, got int
    pass

#--- nullable_prefix
from pathlib import Path
from tempfile import TemporaryDirectory
with TemporaryDirectory(prefix=None):  # error: expected str, got None
    pass

#--- wrong_suffix
from pathlib import Path
from tempfile import TemporaryDirectory
with TemporaryDirectory(suffix=Path('tail')):  # error: expected str, got pathlib.Path
    pass

#--- unpacked_target
from pathlib import Path
from tempfile import TemporaryDirectory
with TemporaryDirectory() as (left, right):  # error: with targets must be local names
    pass

#--- changed_target_type
from pathlib import Path
from tempfile import TemporaryDirectory
name: Path = Path('.')
with TemporaryDirectory() as name:  # error: expected pathlib.Path, got str
    pass

#--- mkdir_wrong_mode
from pathlib import Path
from tempfile import TemporaryDirectory
Path('a').mkdir(mode='700')  # error: expected int, got str

#--- mkdir_bool_mode
from pathlib import Path
from tempfile import TemporaryDirectory
Path('a').mkdir(mode=True)  # error: expected int, got bool

#--- mkdir_wrong_parents
from pathlib import Path
from tempfile import TemporaryDirectory
Path('a').mkdir(parents='yes')  # error: expected bool, got str

#--- mkdir_wrong_exist_ok
from pathlib import Path
from tempfile import TemporaryDirectory
Path('a').mkdir(exist_ok=1)  # error: expected bool, got int

#--- mkdir_extra_argument
from pathlib import Path
from tempfile import TemporaryDirectory
Path('a').mkdir(0o700, True, False, True)  # error: too many positional arguments

#--- mkdir_duplicate
from pathlib import Path
from tempfile import TemporaryDirectory
Path('a').mkdir(0o700, mode=0o755)  # error: multiple values for argument "mode"

#--- mkdir_unknown_keyword
from pathlib import Path
from tempfile import TemporaryDirectory
Path('a').mkdir(follow_symlinks=False)  # error: unexpected keyword argument "follow_symlinks"

#--- unlink_wrong_flag
from pathlib import Path
from tempfile import TemporaryDirectory
Path('a').unlink(missing_ok='yes')  # error: expected bool, got str

#--- unlink_extra_argument
from pathlib import Path
from tempfile import TemporaryDirectory
Path('a').unlink(True, False)  # error: too many positional arguments

#--- unlink_unknown_keyword
from pathlib import Path
from tempfile import TemporaryDirectory
Path('a').unlink(parents=True)  # error: unexpected keyword argument "parents"

#--- rmdir_argument
from pathlib import Path
from tempfile import TemporaryDirectory
Path('a').rmdir(True)  # error: Path.rmdir requires 0 positional arguments

#--- rmdir_keyword
from pathlib import Path
from tempfile import TemporaryDirectory
Path('a').rmdir(missing_ok=True)  # error: keyword arguments are unsupported for this builtin

#--- replace_missing_target
from pathlib import Path
from tempfile import TemporaryDirectory
Path('a').replace()  # error: missing required argument "target"

#--- replace_wrong_target
from pathlib import Path
from tempfile import TemporaryDirectory
Path('a').replace(1)  # error: a filesystem path requires str or pathlib.Path, got int

#--- replace_optional_target
from pathlib import Path
from tempfile import TemporaryDirectory
def move(target: Path | None) -> Path:
    return Path('a').replace(target)  # error: a filesystem path requires str or pathlib.Path, got pathlib.Path | None

#--- replace_duplicate
from pathlib import Path
from tempfile import TemporaryDirectory
Path('a').replace('b', target='c')  # error: multiple values for argument "target"

#--- replace_unknown_keyword
from pathlib import Path
from tempfile import TemporaryDirectory
Path('a').replace(destination='b')  # error: unexpected keyword argument "destination"
