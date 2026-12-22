# Compare exception propagation and cleanup with CPython, including sanitizer runs.

#--- empty_exception_tuple
def select(value: int) -> int:
    try:
        if value:
            raise ValueError("raised")
    except ():
        return 1
    except:
        return 2
    return 3

print(select(0), select(1))

#--- private_forwarded_exception_fields
class Root(Exception):
    def __init__(self, value, *rest):
        self.__value = value
        super().__init__(value, *rest)

    def __str__(self):
        return self.__value

class _Leaf(Root):
    def __init__(self, first, second):
        super().__init__(first)
        self.__value = second

error = _Leaf("root", "leaf")
print(str(error))
print(repr(error._Root__value))
print(repr(error._Leaf__value))

#--- context_key_message
from contextvars import Context, ContextVar

default = [1]
key = ContextVar("mutable", default=default)
try:
    Context()[key]
except KeyError as error:
    print(str(error) == repr(key))
    default.append(2)
    print(str(error) == repr(key))

#--- payload_object_views
"""An inherited exception retains the same object views used by errno and Template."""
import errno
from difflib import ndiff
from string import Template


class Message(Exception):
    def __init__(self, value, *args):
        self.value = value
        super().__init__(value, *args)

    def __str__(self):
        return self.value


class Child(Message):
    pass


def member(name: str) -> object:
    return getattr(errno, name)


def show_list(values: list[str]) -> None:
    error = Child(values)
    mapping = member("errorcode")
    print(error.value is values)
    print(error.args[0] is values)
    print(error.value is None)
    print(error.value == values)
    print(values == error.value)
    print(mapping == values)
    print(values == mapping)
    print(mapping == error.value)
    print(error.value == mapping)
    values.append("second")
    print(error.value[1])
    print(len(error.value))
    print(Template('$value').substitute(value=error.value))
    print(error.args[0] == ["first", "second"])


show_list(["first"])
changes = list(ndiff(["old", "same"], ["new", "same"]))
deferred = Child(changes)
print(len(deferred.value))
print(deferred.value[1])
print(deferred.value == changes)
print(repr(deferred.value) == repr(changes))
metadata = member("__spec__")
error = Child(metadata)
print(error.value is None)
print(repr(error.args[0]) == repr(metadata))
print(repr(error.args) == "(" + repr(metadata) + ",)")
print(error.args == (member("__spec__"),))
try:
    print(str(error))
except TypeError as exc:
    print(str(exc))

huge = Child([10 ** 4300])
try:
    print(Template("$value").substitute(value=huge.value))
except ValueError as exc:
    print(str(exc))

#--- retained_field_str
from dataclasses import dataclass

events: list[str] = []


@dataclass(frozen=True)
class Ticket:
    number: int

    def __str__(self) -> str:
        events.append("str")
        if self.number < 0:
            raise ValueError("invalid ticket")
        return "ticket " + str(self.number)

    def __repr__(self) -> str:
        events.append("repr")
        return "Ticket(" + str(self.number) + ")"


tickets = {Ticket(1): "paid"}
for query in (Ticket(2), Ticket(-1)):
    try:
        tickets[query]
    except KeyError as missing:
        try:
            print(str(missing.args[0]))
        except ValueError as error:
            print(str(error))
        print(str(missing.args))
        print(str(missing))
print(events)

#--- inherited_payload
from collections import namedtuple


Pair = namedtuple("Pair", "first second")


class MixedIndentation(TabError):
    pass


class InvalidFloat(FloatingPointError):
    pass


class Display(Exception):
    def __init__(self, msg, *args):
        self.msg = msg
        super().__init__(msg, *args)

    def __str__(self):
        return self.msg


class Family(ValueError):
    def __init__(self, message: str, code: int) -> None:
        self.message = message
        self.code = code
        super().__init__(message, code)

    def __str__(self) -> str:
        return f"{self.message}: {self.code}"


class Extra(Family):
    def __init__(self, message: str, code: int, details: str) -> None:
        self.details = details
        super().__init__(message, code)


class Passive(Extra):
    pass


class Left(Passive):
    pass


class Right(Passive):
    pass


class Joined(Left, Right):
    pass


def exercise() -> None:
    try:
        raise MixedIndentation("mixed indentation")
    except SyntaxError:
        pass
    try:
        raise InvalidFloat("invalid float")
    except ArithmeticError:
        pass
    problem = Passive("☃", 17, "detail")
    print(str(problem))
    print(repr(problem))
    print(repr(problem.args))
    print(problem.message)
    print(problem.code)
    print(problem.details)
    try:
        raise problem
    except Extra as caught:
        print(caught is problem)
        print(caught.details)
    try:
        raise problem
    except Family as parent:
        print(parent.message)
        print(parent.code)
        print(repr(parent.args))
        print(repr(parent))


class Original(Exception):
    def __init__(receiver, first, *rest, summary=None):
        receiver.value = first
        super().__init__(first, *rest)


class Replaced(Original):
    def __init__(self, before, after="after", *, detail):
        self.value = after
        super().__init__(before, after, summary=detail)
        self.value = detail


exercise()
try:
    print(str(Display(Pair("a", "b"))))
except TypeError as caught:
    print(str(caught))
joined = Joined("shared", 3, "detail")
print(isinstance(joined, Left))
print(isinstance(joined, Right))
print(str(joined))
print(joined.details)
changed = Replaced("before", detail="final")
print(str(changed))
print(repr(changed.args))
print(changed.value)
try:
    Replaced("a", "b", "c", detail="d")
except TypeError as caught:
    print(str(caught))
try:
    Replaced("only")
except TypeError as caught:
    print(str(caught))

#--- property_setter
class CountError(Exception):
    def __init__(self, value: int) -> None:
        super().__init__("count")
        self._count: int = value

    @property
    def count(self) -> int:
        print("get", self._count)
        return self._count

    @count.setter
    def count(self, value: int) -> None:
        print("set", value)
        self._count = value


class Child(CountError):
    pass


def set_count(error: CountError) -> None:
    error.count = 3


def update(error: Child) -> None:
    set_count(error)
    error.count += 2


error = Child(1)
update(error)
print(error.count)
print(error.args)

#--- generic_args_processes
import subprocess


def show(exc: BaseException) -> None:
    print(repr(exc))
    print(repr(exc.args))


cmd = ["/bin/sh", "-c", "printf out; printf err >&2; exit 3"]
try:
    subprocess.run(cmd, capture_output=True, text=True, check=True)
except subprocess.CalledProcessError as e:
    show(e)
    cmd.append("mutated after raising")
    show(e)

p = subprocess.run(cmd, capture_output=True, text=True)
try:
    p.check_returncode()
except subprocess.SubprocessError as e:
    show(e)
p2 = subprocess.run(cmd, capture_output=True)
try:
    p2.check_returncode()
except BaseException as e:
    show(e)

try:
    subprocess.run(["/bin/sh", "-c", "printf 'a\\377'"], capture_output=True, text=True)
except UnicodeDecodeError as e:
    show(e)

try:
    subprocess.run(["/bin/sleep", "3"], capture_output=True, timeout=0.03)
except subprocess.TimeoutExpired as e:
    show(e)

try:
    subprocess.run(["/bin/sleep", "3"], timeout=0.03)
except subprocess.TimeoutExpired as e:
    print(repr(e.args[0]))
    budget = e.args[1]
    print(isinstance(budget, float))
    print(repr(budget) != repr(e.timeout))
    print(e.timeout == 0.03)

#--- generic_args_groups
import asyncio


class BadDisplay(Exception):
    def __init__(self, label: str) -> None:
        super().__init__(label)
        self.label = label

    def __repr__(self) -> str:
        raise ValueError(self.label)


class TracedDisplay(Exception):
    def __init__(self, events: list[str]) -> None:
        super().__init__()
        self.events = events

    def __repr__(self) -> str:
        self.events.append("rendered")
        return "TracedDisplay()"


class Envelope(Exception):
    def __init__(self, first, *rest):
        self.first = first
        super().__init__(first, *rest)


async def fail() -> None:
    raise ValueError("child")


async def bad() -> None:
    raise BadDisplay("repr failed")


async def traced(events: list[str]) -> None:
    raise TracedDisplay(events)


async def ordinary() -> None:
    try:
        async with asyncio.TaskGroup() as group:
            group.create_task(fail())
    except ExceptionGroup as failures:
        print(repr(failures))
        print(repr(failures.args))
        saved = failures.args
        print(isinstance(saved[1], list))
        print(isinstance(saved[1], dict))
        member = saved[1][0]
        print(len(saved[1]))
        print(str(member))
        print(repr(member))
        print(bool(member))
        print(isinstance(member, Exception))
        print(isinstance(member, ValueError))
        print(isinstance(member, (str, TypeError)))
        print(isinstance(member, (str, BaseException)))
        try:
            len(member)
        except TypeError as error:
            print(str(error))
        try:
            member[0]
        except TypeError as error:
            print(str(error))
        try:
            raise failures.exceptions[0] from failures
        except ValueError as child:
            print(repr(saved))
            print(repr(child.args))
            parent = child.__cause__
            assert parent is not None
            print(repr(parent.args))


async def failed_repr() -> None:
    try:
        async with asyncio.TaskGroup() as group:
            group.create_task(bad())
    except ExceptionGroup as failures:
        try:
            repr(failures.args)
        except ValueError as error:
            print(str(error))
        try:
            str(failures.args)
        except ValueError as error:
            print(str(error))


async def mutations() -> None:
    events: list[str] = []
    try:
        async with asyncio.TaskGroup() as group:
            group.create_task(traced(events))
    except ExceptionGroup as failures:
        print(len(events))
        print(str(failures.args))
        print(len(events))
        print(repr(failures.args))
        print(events)
        member = failures.args[1][0]
        limit = 10 ** 4300
        # Python invokes an earlier formatter before detecting a later 4,301-digit integer.
        for wrapped in [Envelope(member, limit), Envelope(limit, member)]:
            try:
                repr(wrapped.args)
            except ValueError as error:
                print(str(error))
            print(len(events))


asyncio.run(ordinary())
asyncio.run(failed_repr())
asyncio.run(mutations())

#--- generic_args_records
import asyncio
from dataclasses import dataclass, field


@dataclass(slots=True)
class Ticket:
    value: int
    hidden: int = field(repr=False, compare=False)


class Envelope(Exception):
    def __init__(self, first, *rest):
        self.first = first
        super().__init__(first, *rest)


def carry(obj: object) -> object:
    return obj


def examine(error: BaseException, ticket: Ticket) -> None:
    args = error.args
    print(args is error.args)
    item = args[0]
    print(repr(item))
    print(isinstance(item, Ticket))
    print(isinstance(item, tuple))
    print(isinstance(item, dict))
    print(isinstance(item, ValueError))
    print(isinstance(item, (Ticket, ValueError)))
    print(item is ticket)
    if isinstance(item, Ticket):
        print(item.value)
    print(repr(args))


async def fail() -> None:
    raise ValueError("child")


async def observe_group() -> None:
    try:
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(fail())
    except ExceptionGroup as group:
        # A projected child has nominal exception identity, even beside a dataclass in a class tuple.
        member = group.args[1][0]
        print(isinstance(member, (ValueError, Ticket)))
        print(isinstance(member, dict))
        print(isinstance(member, tuple))
        try:
            raise group.exceptions[0]
        except ValueError as child:
            print(repr(child.args))


ticket = Ticket(42, 10**4300)
examine(Envelope(carry(ticket)), ticket)
examine(ValueError((42, 7)), ticket)

# The fixed-tuple argument owns its member through exception capture.
field_from_tuple = ValueError((ticket,)).args[0][0]
print(field_from_tuple is ticket)
print(isinstance(field_from_tuple, Ticket))
print(repr(field_from_tuple))
try:
    print(repr(Envelope(carry(Ticket(10**4300, 42))).args))
except ValueError as error:
    print(str(error))
asyncio.run(observe_group())
original_error = Envelope(carry(ticket))
ticket.value = 43
examine(original_error, ticket)

status = SystemExit(63)
assert repr(carry(status)) == "SystemExit(63)"
assert carry(status) != 63
assert carry(status.code) == 63

#--- import_error
class Missing(ModuleNotFoundError):
    pass


def describe(err: ImportError) -> None:
    print(str(err))
    print(repr(err))
    print(repr(err.args))
    print(len(err.args))
    print(repr(err.msg))
    print(repr(err.name))
    print(repr(err.path))
    print(repr(err.name_from))
    print(f"{err!r}: {err.msg!r}")


def check_guard() -> None:
    try:
        raise ImportError('support must be imported from the test package')
    except ModuleNotFoundError:
        print("unexpected sibling")
    except ImportError as err:
        print(err.args == ('support must be imported from the test package',))
        print(err.name is None)
        print(err.path is None)
        print(isinstance(err, Exception))
        print(isinstance(err, OSError))
        print(str(err))
        print(repr(err))


def record(n: int, calls: list[int]) -> int:
    calls.append(n)
    return n


def expanded_keywords() -> None:
    calls: list[int] = []
    try:
        ImportError(
            record(1, calls), name=record(2, calls),
            **{'name': record(3, calls), 'path': record(4, calls)},
            **{'name_from': record(5, calls)},
        )
    except TypeError as err:
        print(str(err))
    print(repr(calls))
    # Replacing an entry in one display still evaluates both values.
    describe(ImportError(**{'name': record(6, calls), 'name': record(7, calls)}))
    describe(ImportError(**{'name': [0], 'name': 'retained'}))
    print(repr(calls))
    try:
        Missing(name=record(8, calls), **{'name': record(9, calls)}, **{'path': record(10, calls)})
    except TypeError as err:
        print(str(err))
    print(repr(calls))
    try:
        ModuleNotFoundError(**{'path': 'one'}, **{'path': 'two'})
    except TypeError as err:
        print(str(err))
    try:
        ImportError(**{1: 'bad'})
    except TypeError as err:
        print(str(err))
    try:
        ImportError(**1)
    except TypeError as err:
        print(str(err))
    old = ImportError('old', name='pkg', path='file', name_from='symbol')
    try:
        old.__init__('new', **{'name': 'first'}, name='second')
    except TypeError as err:
        print(str(err))
    describe(old)
    prior = old.args
    try:
        old.__init__('number key', **{1: 'bad'}, **{'unknown': 'later'})
    except TypeError as err:
        print(str(err))
    print(repr(prior))
    describe(old)
    try:
        old.__init__('unknown first', **{'unknown': 'first'}, **{1: 'later'})
    except TypeError as err:
        print(str(err))
    describe(old)
    try:
        old.__init__('duplicate', **{1: 'first'}, **{1: 'second'})
    except TypeError as err:
        print(str(err))
    describe(old)
    try:
        old.__init__('new', **{'name': 'first', 'unexpected': 'second'})
    except TypeError as err:
        print(str(err))
    describe(old)


def exercise() -> None:
    describe(ImportError())
    describe(ImportError(**{'name': 'pkg'}))
    describe(ModuleNotFoundError('missing', **{'path': b'archive'}, **{'name': 'pkg', 'name_from': 'symbol'}))
    describe(ImportError(None))
    describe(ImportError(b'x\xff', name='a.b', path='m.py', name_from='b'))
    describe(ImportError('bad', 1237940039285380274899124224, False, name=b'name', path=None, name_from=(3,)))
    old = ModuleNotFoundError('old', path='archive')
    previous = old.args
    old.__init__('new', name='mod')
    print(repr(previous))
    print(repr(old.args))
    old.__init__()
    print(old.args == ())
    print(old.name is None)
    print(old.path is None)
    print(old.msg is None)
    for message in ["original", ""]:
        old.__init__(message, name="pkg", path="module.py", name_from="symbol")
        prior = old.args
        seen: list[int] = []
        try:
            old.__init__(
                record(1, seen), record(2, seen),
                unexpected=record(3, seen), name=record(4, seen),
            )
        except TypeError:
            print(repr(seen))
            print(repr(prior))
            describe(old)
    old.__init__(42)
    try:
        old.__init__("new", unexpected=True)
    except TypeError:
        describe(old)
    try:
        raise Missing('missing', name='pkg')
    except OSError:
        print("unexpected")
    except ImportError as err:
        print(isinstance(err, Missing))
        print(isinstance(err, ModuleNotFoundError))
        print(repr(err))
        print(err.name == "pkg")
    try:
        raise ImportError
    except Exception as err:
        if isinstance(err, ImportError):
            print(repr(err.args))
    calls: list[int] = []
    try:
        ImportError(record(1, calls), path=record(2, calls), wrong=record(3, calls), other=record(4, calls))
    except TypeError as err:
        print(str(err))
    print(repr(calls))
    numbered=ImportError(record(5,calls), path=record(6,calls), name=record(7,calls))
    print(repr(calls))
    print(repr(numbered.name))
    print(repr(numbered.path))
    parts=ImportError(True, 'éx', b'az', (False, 4)).args
    print(parts == (1, 'éx', b'az', (0, 4)))
    print(parts == ('1', 'éx', b'az', (0, 4)))
    print(isinstance(parts, tuple))
    print(isinstance(parts[0], int))
    print(isinstance(parts[2], bytes))
    print(repr(parts[1][-2]))
    print(repr(parts[2][-1]))
    print(repr(parts[-1]))
    try:
        print(repr(parts[100]))
    except IndexError as err:
        print(str(err))
    try:
        print(len(parts[0]))
    except TypeError as err:
        print(str(err))


check_guard()
expanded_keywords()
exercise()

#--- private_forwarding_parameter_names
class Problem(Exception):
    def __init__(__self, __message, *args, __detail="detail"):
        __self.value = __message
        super().__init__(__message, __detail, *args)

class Child(Problem):
    def __init__(self, value, detail):
        super().__init__(value, _Problem__detail=detail)

try:
    print(repr(Problem(_Problem__message="yes", _Problem__detail="extra").args))
except TypeError as e:
    print(str(e))
try:
    print(repr(Problem(__message="wrong").args))
except TypeError as e:
    print(str(e))
try:
    Problem("positional", _Problem__self="duplicate")
except TypeError as e:
    print(str(e))
try:
    Problem()
except TypeError as e:
    print(str(e))

print(repr(Child("nested", "forwarded").args))

#--- builtin_exception_forwarding_formats
class Item(KeyError):
    def __init__(self, tag, *args):
        self.tag = tag
        super().__init__(*args)

class Root(ValueError):
    def __init__(self, value, *rest):
        self.tag = value
        super().__init__(value, *rest)

class Mixed(Root, KeyError):
    pass

class One(OSError):
    def __init__(self, value, *rest):
        self.tag = value
        super().__init__(value, *rest)

class OrdinaryOS(One, KeyError):
    pass

print(str(Item("marker")))
print(str(Item("marker", "missing")))
print(str(Item("marker", 17)))
print(str(Item("marker", "x", "y")))
print(repr(Item("marker", "missing").args))
print(str(Mixed("through the MRO")))
print(str(One("ordinary message")))
print(str(OrdinaryOS("OSError takes precedence")))

#--- classvar_exception_constructor
from typing import ClassVar

class ValidationProblem(ValueError):
    def __init__(self, issues: list[str]) -> None:
        super().__init__("failed")
        self.issues = issues
    def __repr__(self) -> str:
        return f"ValidationProblem(issues={self.issues!r})"

class Reader:
    error: ClassVar[type[Exception]] = ValueError
    def fail(self, issues: list[str]) -> None:
        raise self.error(issues)

class Child(Reader):
    error = ValidationProblem

def check(reader: Reader) -> None:
    values = ["a"]
    try:
        reader.fail(values)
    except ValueError as err:
        values.append("b")
        print(str(err))
        print(repr(err))
        print(isinstance(err, ValidationProblem))

class ExitPolicy:
    error: ClassVar[type[BaseException]] = SystemExit

check(Reader())
check(Child())
try:
    raise ExitPolicy.error(7)
except SystemExit as error:
    print(error.code == 7)

print(repr(Reader.error(1)))
print(str(Child.error(["x"])))

#--- exception_field_conversions
from dataclasses import dataclass

@dataclass
class InvalidRow(Exception):
    issues: list[str]
    def __post_init__(self) -> None:
        super().__init__(", ".join(self.issues))

class Report(ValueError):
    def __init__(self, text: str) -> None:
        self.text = text
        super().__init__("base message")
    def __str__(self) -> str:
        return f"reported {self.text}"
    def __repr__(self) -> str:
        return f"Report(detail={self.text!r})"

def show(err: Exception) -> None:
    try:
        raise err
    except Exception as caught:
        print(f"detail: {caught!r} | {caught!s} | {caught}")
        print(repr(caught))

show(ValueError("can't open"))
show(KeyError("field"))
show(ValueError(["count", "hash"]))
show(InvalidRow(["bad hash", "size"]))
show(Report("item"))

#--- checked_unbound_local
class MissingValue(ValueError, UnboundLocalError):
    pass


class MissingName(UnboundLocalError, ValueError):
    pass


def show_handler(error: Exception) -> None:
    try:
        raise error
    except NameError as caught:
        print(str(caught))
        print(isinstance(caught, ValueError))
    except ValueError:
        print("missed NameError")


def parsed(text: str, known: bool, empty: bool) -> int | None:
    if not known:
        try:
            value: int | None = int(text)
        except ValueError:
            if empty:
                value = None
    else:
        value = None
    return value


def rebind(text: str) -> int:
    value = 9
    try:
        value: int = int(text)
    except ValueError:
        pass
    return value


def show(text: str, known: bool, empty: bool) -> None:
    try:
        result = parsed(text, known, empty)
        if result is None:
            print("None")
        else:
            print(result)
    except UnboundLocalError as e:
        print(str(e))


show("12", False, False)
show("bad", False, False)
show("bad", True, False)
show("bad", False, True)
print(rebind("x"))
try:
    parsed("bad", False, False)
except NameError as e:
    print(str(e))

show_handler(MissingValue("secondary base"))
show_handler(MissingName("primary base"))

#--- nominal_exception_hierarchy
class ParseError(ValueError):
    "A failure while reading input."

class MissingField(ParseError):
    pass

class InvalidField(ParseError):
    pass

try:
    try:
        raise InvalidField("unknown key")
    except ParseError as original:
        raise MissingField("missing name") from original
except InvalidField:
    raise AssertionError("a sibling matched the handler")
except ParseError as error:
    print(str(error))
    print(isinstance(error, MissingField))
    print(isinstance(error, InvalidField))
    print(isinstance(error, ValueError))
    print(error.__suppress_context__)
    cause = error.__cause__
    assert cause is not None
    print(str(cause))
    print(isinstance(cause, InvalidField))
    print(isinstance(cause, MissingField))

#--- cause_evaluation
def message() -> str:
    print("exception expression")
    return "outer"

def cause(fail: bool) -> Exception:
    print("cause expression")
    if fail:
        raise IndexError("cause failed")
    return ValueError("inner")

for fail in [False, True]:
    try:
        raise RuntimeError(message()) from cause(fail)
    except Exception as problem:
        print(str(problem))
        print(problem.__suppress_context__)
        original = problem.__cause__
        if original is not None:
            print(str(original))

#--- context_default_decimal_limit
from contextvars import ContextVar

for number in [10**4299, 10**4300]:
    key = ContextVar("digits", default=[number])
    try:
        repr(key)
    except ValueError:
        print("limited")
    else:
        print("unlimited")
    token = key.set([0])
    key.reset(token)
    try:
        key.reset(token)
    except ValueError:
        print("limited token")
    except RuntimeError:
        print("reused token")

#--- runtime_failures
for turn in range(3):
    try:
        print(int("bad"))
    except ValueError:
        print("conversion")
    try:
        print(12 // turn)
    except ArithmeticError:
        print("division")
    try:
        print(12 % turn)
    except ZeroDivisionError:
        print("modulo")
    values: list[int] = []
    words: list[str] = []
    try:
        print(values.pop())
    except IndexError:
        print("int pop")
    try:
        print(words.pop())
    except LookupError:
        print("str pop")
    try:
        values[0] = 10
    except IndexError:
        print("int store")
    try:
        words[0] = "word"
    except IndexError:
        print("str store")
    try:
        print(values[10000000000000000000000000000000000])
    except IndexError:
        print("huge index")
    try:
        print(words[-1])
    except IndexError:
        print("negative index")
    try:
        for value in range(0, 3, 0):
            print(value)
    except ValueError:
        print("range")
    try:
        assert False
    except AssertionError as problem:
        print(str(problem))
    try:
        print(input())
    except EOFError:
        print("eof")

#--- context_recursive_default
from contextvars import Context, ContextVar

data: list[object] = []
key = ContextVar("guard", default=data)
ctx = Context()
try:
    ctx[key]
except KeyError as error:
    data.append(error.args[0])
    print("default=[<ContextVar name=" in repr(error.args[0]))
    data.clear()
    print("default=[]" in repr(error.args[0]))

#--- integer_list_error_results
def read(values: list[int], index: int) -> int:
    return values[index]

def write(values: list[int], index: int, value: int) -> None:
    values[index] = value

def consume(first: list[int], second: int) -> None:
    print("wrong call")

values = [0, 1000000000000000000000000000000]
print(read(values, 0))
print(values[0] == values[0])
write(values, -1, 1000000000000000000000000000001)
values[0] = values[1]
values[1] = 0
values[0] = values[0]
print(read(values, 0))
print(values.pop())
print(values.pop())
for turn in range(3):
    try:
        print(values.pop())
    except IndexError:
        print("empty pop")
    values.append(1000000000000000000000000000002 + turn)
    try:
        print(values[0] < values[9])
    except IndexError:
        print("borrow failure")
    try:
        consume([1000000000000000000000000000003], read(values, -2))
    except IndexError:
        print("argument cleanup")
    try:
        print(read(values, 1000000000000000000000000000000))
    except IndexError:
        print("huge index")
    try:
        values[0] = values[9]
    except IndexError:
        print("copy source")
    try:
        values[9] = values[0]
    except IndexError:
        print("copy target")
    try:
        values[9] = 1000000000000000000000000000004
    except IndexError:
        print("decoded store")
    try:
        write(values, -2, 1000000000000000000000000000005)
    except IndexError:
        print("signed store")
    saved = values[0]
    values[0] = 0
    print(saved)
    print(values.pop())

flags: list[bool] = [False]
nones: list[None] = [None]
optionals: list[int | None] = [None]
mapping: dict[str, None] = {"present": None}
print(flags[0])
print(nones[0])
print(optionals[0] is None)
print(optionals.pop() is None)
print(mapping["present"])
try:
    print(flags[1])
except IndexError:
    print("generic false remains checked")
try:
    print(mapping["missing"])
except KeyError:
    print("generic none remains checked")

#--- fixed_mapped_digit_traceback
#: raises ValueError
def successor_sum(text: str) -> int:
    digits = list(map(int, text))
    return sum([digit * (digit + 1) for digit in digits])


print(successor_sum("1x"))

#--- unhandled_key_repr_globals
#: raises KeyError
from dataclasses import dataclass

labels = ["invoice-"]

@dataclass(frozen=True)
class Ticket:
    number: int

    def __repr__(self) -> str:
        return labels[0] + str(self.number)

ledger = {Ticket(1): "paid"}
ledger[Ticket(2)]

#--- unhandled_json_class
#: raises json.decoder.JSONDecodeError
import json
json.loads("{")

#--- handler_optional_arithmetic
#: last-exception-only
#: raises TypeError
value: int | None = 1
try:
    value = None
    raise ValueError()
except ValueError:
    print(value + 1)

#--- unhandled_reversed_context
#: raises ValueError
first = ValueError("first")
last = RuntimeError("last")
try:
    raise first
except ValueError:
    try:
        raise last
    except RuntimeError:
        raise first

#--- unhandled_suppressed_context
#: raises ValueError
try:
    raise KeyError("hidden predecessor")
except KeyError:
    raise ValueError("visible") from None

#--- exception_descriptor_annotated_field
class Problem(StopIteration):  # error: a record field cannot store the inherited exception descriptor 'value'
    value: str
    def __init__(self, before: str, after: str):
        self.value = before
        super().__init__(after)
Problem("before", "after")

#--- exception_descriptor_inherited_field_ImportError
class Ordinary(Exception):
    def __init__(self, before, after, *rest):
        self.msg = before
        super().__init__(after, *rest)
class Mixed(Ordinary, ImportError):  # error: a record field cannot store the inherited exception descriptor 'msg'
    pass
Mixed("before", "after")

#--- exception_descriptor_inherited_field_UnicodeEncodeError
class Ordinary(Exception):
    def __init__(self, before, after, *rest):
        self.reason = before
        super().__init__(after, *rest)
class Mixed(Ordinary, UnicodeEncodeError):  # error: a record field cannot store the inherited exception descriptor 'reason'
    pass
Mixed("before", "ascii", "x", 0, 1, "after")

#--- forwarding_exception_NameError_name
class Parent(NameError):
    pass
class Problem(Parent):  # error: a record field cannot store the inherited exception descriptor 'name'
    def __init__(self, before, after, *rest):
        self.name = before
        super().__init__(after, *rest)
Problem("before", "after")

#--- forwarding_exception_AttributeError_obj
class Parent(AttributeError):
    pass
class Problem(Parent):  # error: a record field cannot store the inherited exception descriptor 'obj'
    def __init__(self, before, after, *rest):
        self.obj = before
        super().__init__(after, *rest)
Problem("before", "after")

#--- forwarding_exception_OSError_errno
class Parent(OSError):
    pass
class Problem(Parent):  # error: a record field cannot store the inherited exception descriptor 'errno'
    def __init__(self, before, after, *rest):
        self.errno = before
        super().__init__(after, *rest)
Problem("before", "after")

#--- forwarding_exception_OSError_strerror
class Parent(OSError):
    pass
class Problem(Parent):  # error: a record field cannot store the inherited exception descriptor 'strerror'
    def __init__(self, before, after, *rest):
        self.strerror = before
        super().__init__(after, *rest)
Problem("before", "after")

#--- forwarding_exception_OSError_filename
class Parent(OSError):
    pass
class Problem(Parent):  # error: a record field cannot store the inherited exception descriptor 'filename'
    def __init__(self, before, after, *rest):
        self.filename = before
        super().__init__(after, *rest)
Problem("before", "after")

#--- forwarding_exception_OSError_filename2
class Parent(OSError):
    pass
class Problem(Parent):  # error: a record field cannot store the inherited exception descriptor 'filename2'
    def __init__(self, before, after, *rest):
        self.filename2 = before
        super().__init__(after, *rest)
Problem("before", "after")

#--- forwarding_exception_OSError_characters_written
class Parent(OSError):
    pass
class Problem(Parent):  # error: a record field cannot store the inherited exception descriptor 'characters_written'
    def __init__(self, before, after, *rest):
        self.characters_written = before
        super().__init__(after, *rest)
Problem("before", "after")

#--- unsupported_forwarding_OSError
class Problem(OSError):
    def __init__(self, leading, *rest):
        self.tag = leading
        super().__init__(leading, *rest)
e = Problem(2, "missing", "path")  # error: forwarding these arguments to a specialized builtin exception initializer is unsupported
print(repr(e.args))
print(str(e))

#--- forwarding_exception_descriptor_args
class Problem(Exception):  # error: a record field cannot store the inherited exception descriptor 'args'
    def __init__(self, value, *rest):
        super().__init__(value, *rest)
        self.args = value
Problem("ab")

#--- forwarding_exception_descriptor___cause__
class Problem(Exception):  # error: a record field cannot store the inherited exception descriptor '__cause__'
    def __init__(self, value, *rest):
        super().__init__(value, *rest)
        self.__cause__ = value
Problem("ab")

#--- forwarding_exception_descriptor___context__
class Problem(Exception):  # error: a record field cannot store the inherited exception descriptor '__context__'
    def __init__(self, value, *rest):
        super().__init__(value, *rest)
        self.__context__ = value
Problem("ab")

#--- forwarding_exception_descriptor___traceback__
class Problem(Exception):  # error: a record field cannot store the inherited exception descriptor '__traceback__'
    def __init__(self, value, *rest):
        super().__init__(value, *rest)
        self.__traceback__ = value
Problem("ab")

#--- forwarding_exception_descriptor___suppress_context__
class Problem(Exception):  # error: a record field cannot store the inherited exception descriptor '__suppress_context__'
    def __init__(self, value, *rest):
        super().__init__(value, *rest)
        self.__suppress_context__ = value
Problem("ab")

#--- forwarding_exception_descriptor___dict__
class Problem(Exception):  # error: a record field cannot store the inherited exception descriptor '__dict__'
    def __init__(self, value, *rest):
        super().__init__(value, *rest)
        self.__dict__ = value
Problem("ab")

#--- forwarding_exception_descriptor___class__
class Problem(Exception):  # error: a record field cannot store the inherited exception descriptor '__class__'
    def __init__(self, value, *rest):
        super().__init__(value, *rest)
        self.__class__ = value
Problem("ab")

#--- forwarding_exception_descriptor___weakref__
class Problem(Exception):  # error: a record field cannot store the inherited exception descriptor '__weakref__'
    def __init__(self, value, *rest):
        super().__init__(value, *rest)
        self.__weakref__ = value
Problem("ab")

#--- separate_payload_layouts
class Left(ValueError):
    def __init__(self, x: int) -> None:
        self.x = x
        super().__init__(x)
class Right(ValueError):
    def __init__(self, y: str) -> None:
        self.y = y
        super().__init__(y)
class Both(Left, Right):  # error: multiple independent exception payload layouts are unsupported
    pass

#--- exception_forwarding_object
class Box:
    def __init__(self, item: int) -> None:
        self.item = item
class Report(Exception):
    def __init__(self, msg, *args):
        self.msg = msg
        super().__init__(msg, *args)
print(Report(Box(1)))  # error: forwarding exception fields require native scalars, fixed tuples, or typed lists of these values

#--- exception_shadowed_super
class Report(Exception):
    def __init__(self, super, *tail):
        self.value = super
        super().__init__(super, *tail)  # error: an indirect call requires a nonoptional exact Callable value
print(Report("argument"))

#--- exception_intercepted_field
class Report(Exception):
    def __setattr__(self, key: str, value: str) -> None:  # error: unsupported special method on a fixed-layout class (__setattr__)
        raise TypeError(key)
    def __init__(self, message, *tail):
        self.message = message
        super().__init__(message, *tail)
print(Report("message"))

#--- explicit_base_missing_inherited_field
class Parent(Exception):
    def __init__(self, text: str):
        super().__init__(text)
        self.text = text
class Child(Parent):
    def __init__(self, text: str):  # error: __init__ does not initialize fields: text, <exception message>
        BaseException.__init__(self, text)
print(Child("error"))

#--- import_error_unsupported_argument
ImportError([1, 2])  # error: import exception arguments support None, bool, int, str, bytes, and fixed tuples of these values

#--- import_error_unnarrowed_field
def f(e: Exception) -> None:
    print(e.name)  # error: unsupported exception attribute

#--- handler_target_deleted
try:
    raise ValueError("error")
except ValueError as problem:
    print(problem)
print(problem)  # error: local may be uninitialized on this path

#--- finally_optional_fact
value: int | None = 1
try:
    value = None
finally:
    number: int = value  # error: expected int, got int | None

#--- multiple_messages
raise ValueError("a", "b")  # error: builtin exceptions accept zero arguments or one typed argument

#--- subclass_annotation
value: ValueError = ValueError("error")  # error: unsupported exact type annotation

#--- existing_exception_cause
error = ValueError("error")
raise error from None  # error: explicit causes require a freshly constructed builtin exception

#--- nonexception_cause
raise ValueError("error") from "wrong"  # error: expected Exception, got str

#--- writable_exception_cause
error = ValueError("error")
error.__cause__ = None  # error: field access requires a fixed class instance

#--- dynamic_handler
kind = ValueError
try:
    pass
except kind:  # error: exception handlers require fixed builtin categories
    pass

#--- inconsistent_exception_mro
class First(Exception):
    pass
class Second(First):
    pass
class Reversed(First, Second):  # error: inconsistent exception method resolution order
    pass
raise Reversed()
