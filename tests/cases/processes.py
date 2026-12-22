# Compare sealed synchronous processes, deadline byte snapshots, and ownership.

#--- raw_environ
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
run(['command'], capture_output=True, encoding='utf-8', env=os.environ)  # error: environment mapping has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- rebound_async_capture
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
import asyncio
async def outer() -> int:
    value = 1
    async def read() -> int:  # error: asynchronous capture 'value' may be rebound before the coroutine runs
        return value
    future = read()
    value = 2
    return await future
print(asyncio.run(outer()))

#--- platform_option_first_party_contract
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
def needs_int(value: int) -> int:
    return value
run(['command'], creationflags=0)
print(needs_int('wrong'))  # error: expected int, got str

#--- missing_args
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
run(capture_output=True, encoding='utf-8')  # error: missing required argument "args"

#--- duplicate_args
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
run(['command'], args=['other'], capture_output=True, encoding='utf-8')  # error: multiple values for argument "args"

#--- extra_positional
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
run(['command'], True, capture_output=True, encoding='utf-8')  # error: expected int, got bool

#--- integer_args
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
run([1], capture_output=True, encoding='utf-8')  # error: command requires str, bytes, Path, or a list or tuple of these

#--- optional_args
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
args: list[str] | None = None
run(args, capture_output=True, encoding='utf-8')  # error: command requires str, bytes, Path, or a list or tuple of these

#--- expanded_args
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
run(*[['command']], capture_output=True, encoding='utf-8')  # error: argument unpacking requires a source-defined function or method

#--- expanded_kwargs
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
run(['command'], capture_output=True, encoding='utf-8', **{'check': True})  # error: [no-matching-overload] No overload of function `run` matches arguments

#--- dynamic_capture
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
capture = True
run(['command'], capture_output=capture, encoding='utf-8')  # error: process capture_output and text require literal bool or None

#--- other_encoding
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
run(['command'], capture_output=True, encoding='latin-1')  # error: process encoding requires literal 'utf-8'

#--- dynamic_encoding
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
encoding = 'utf-8'
run(['command'], capture_output=True, encoding=encoding)  # error: process encoding requires literal 'utf-8'

#--- dynamic_text
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
text = True
run(['command'], capture_output=True, encoding='utf-8', text=text)  # error: process capture_output and text require literal bool or None

#--- wrong_check
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
run(['command'], capture_output=True, encoding='utf-8', check=1)  # error: expected bool, got int

#--- wrong_env
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
run(['command'], capture_output=True, encoding='utf-8', env={'KEY': 1})  # error: expected str, got int

#--- wrong_env_key
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
run(['command'], capture_output=True, encoding='utf-8', env={1: 'value'})  # error: expected str, got int

#--- environ_index_type
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
print(os.environ[42])  # error: expected str, got int

#--- environ_assignment_type
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
os.environ['KEY'] = 42  # error: expected str, got int

#--- environ_copy_args
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
os.environ.copy(1)  # error: unsupported environment mapping method or arguments

#--- environ_wrong_key
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
print(os.getenv(1))  # error: expected str, got int

#--- stored_run
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
callback = run  # error: cannot resolve the value of "run" at this read
callback(['command'])

#--- construct_result
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
CompletedProcess(['command'], 0, '', '')  # error: a module is not callable

#--- construct_failure
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
CalledProcessError(1, ['command'])  # error: this exception category is catch-only

#--- construct_parent_error
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
SubprocessError('message')  # error: this exception category is catch-only

#--- construct_timeout
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
TimeoutExpired(['command'], 1.0)  # error: this exception category is catch-only

#--- raise_timeout_class
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
raise TimeoutExpired  # error: this exception category is catch-only

#--- timeout_annotation
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
def seconds(error: TimeoutExpired) -> float:  # error: unsupported exact type annotation
    return error.timeout

#--- mixed_timeout_field
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
try:
    run(['command'], capture_output=True, text=True, timeout=1)
    run(['command'], capture_output=True, text=True, timeout=1.0)
except TimeoutExpired as error:
    print(error.timeout)  # error: TimeoutExpired.timeout has both int and float deadlines in this program

#--- boolean_timeout
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
run(['command'], capture_output=True, encoding='utf-8', timeout=True)  # error: process timeout requires an integer literal or float | None seconds

#--- string_timeout
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
run(['command'], capture_output=True, encoding='utf-8', timeout='1.0')  # error: process timeout requires an integer literal or float | None seconds

#--- optional_integer_timeout
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
def launch(duration: int | None) -> None:
    run(['command'], capture_output=True, encoding='utf-8', timeout=duration)  # error: process timeout requires an integer literal or float | None seconds

#--- timeout_text_projection
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
try:
    run(['command'], capture_output=True, encoding='utf-8')
except TimeoutExpired as error:
    text: str = error.stdout  # error: expected str, got bytes | None

#--- timed_base_text_projection
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
try:
    run(['command'], capture_output=True, text=True, timeout=1.0, check=True)
except SubprocessError as error:
    text: str = error.stdout  # error: expected str, got str | bytes | None

#--- timeout_returncode
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
try:
    run(['command'], capture_output=True, encoding='utf-8')
except TimeoutExpired as error:
    print(error.returncode)  # error: unsupported exception attribute

#--- write_timeout_field
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
try:
    run(['command'], capture_output=True, encoding='utf-8')
except TimeoutExpired as error:
    error.timeout = 1.0  # error: field access requires a fixed class instance

#--- failure_annotation
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
def code(error: CalledProcessError) -> int:  # error: unsupported exact type annotation
    return error.returncode

#--- bytes_result
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
result: CompletedProcess[bytes] = run(['command'], capture_output=True, encoding='utf-8')  # error: expected subprocess.CompletedProcess[bytes], got subprocess.CompletedProcess[str]

#--- extra_type_arguments
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
result: CompletedProcess[str, int] = run(['command'], capture_output=True, encoding='utf-8')  # error: unsupported type annotation

#--- unknown_result_attribute
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
result = run(['command'], capture_output=True, encoding='utf-8')
print(result.pid)  # error: unsupported CompletedProcess attribute

#--- check_method_args
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
result = run(['command'], capture_output=True, encoding='utf-8')
result.check_returncode(1)  # error: CompletedProcess supports only check_returncode() without arguments

#--- stored_check_method
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
result = run(['command'], capture_output=True, encoding='utf-8')
callback = result.check_returncode  # error: unsupported CompletedProcess attribute
callback()

#--- optional_result
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
result: CompletedProcess[str] | None = None
print(result.stdout)  # error: field access requires a fixed class instance

#--- result_subclass
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
class Custom(CompletedProcess):  # error: the base must be a known fixed-layout class
    pass

#--- write_args
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
result = run(['command'], capture_output=True, encoding='utf-8')
result.args = ['other']  # error: field access requires a fixed class instance

#--- write_returncode
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
result = run(['command'], capture_output=True, encoding='utf-8')
result.returncode = 0  # error: field access requires a fixed class instance

#--- write_stdout
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
result = run(['command'], capture_output=True, encoding='utf-8')
result.stdout = 'text'  # error: field access requires a fixed class instance

#--- write_stderr
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
result = run(['command'], capture_output=True, encoding='utf-8')
result.stderr = 'text'  # error: field access requires a fixed class instance

#--- write_error_field
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
error: Exception = ValueError('message')
error.stdout = 'text'  # error: field access requires a fixed class instance

#--- indirect_error_stream
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
from sys import stderr
def redirect() -> None:
    run(['command'], stdout=stderr, check=True)
try:
    redirect()
except CalledProcessError as error:
    print(len(error.stderr))  # error: len has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- rebound_error_stream
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
from sys import stderr
def redirect() -> None:
    run(['command'], stdout=stderr, check=True)
try:
    redirect()
except CalledProcessError as redirected:
    try:
        run(['command'], capture_output=True, text=True, check=True)
    except CalledProcessError as captured:
        captured = redirected
        print(len(captured.stderr))  # error: len has no fixed native implementation for these operands. Rewrite this operation with supported concrete types

#--- reraised_error_stream
import os
import subprocess
from subprocess import run, CompletedProcess, CalledProcessError, SubprocessError, TimeoutExpired
from pathlib import Path
from sys import stderr
def redirect() -> None:
    run(['command'], stdout=stderr, check=True)
try:
    redirect()
except CalledProcessError:
    try:
        raise
    except CalledProcessError as again:
        print(len(again.output))  # error: len has no fixed native implementation for these operands. Rewrite this operation with supported concrete types
