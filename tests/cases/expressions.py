# Compare conditional expressions and concrete sequence access with CPython.

#--- condition_failure
#: raises ValueError
def condition() -> bool:
    print("condition")
    raise ValueError("condition failure")
def arm() -> str:
    print("must not evaluate")
    return "unused"
print(arm() if condition() else arm())

#--- selected_arm_failure
#: raises ValueError
def selected() -> str:
    print("selected")
    raise ValueError("arm failure")
def unused() -> str:
    print("must not evaluate")
    return "unused"
print(selected() if True else unused())

#--- empty_string_index
#: raises IndexError
print("before")
print(""[0])

#--- large_string_index
#: raises IndexError
print("before")
print(("owned " + str(42))[1000000000000000000000000000000])

#--- negative_string_index
#: raises IndexError
print("é🌍"[-3])

#--- zero_string_step
#: raises ValueError
print("before")
print(("owned " + str(42))[None:None:0])

#--- zero_list_step
#: raises ValueError
print("before")
values = [[1000000000000000000000000000000], [2]][::0]

#--- slice_receiver_failure
#: raises ValueError
def receiver() -> str:
    print("receiver")
    raise ValueError("receiver failure")
def bound() -> int:
    print("must not evaluate")
    return 1
print(receiver()[bound():bound():bound()])

#--- enumerate_start_failure
#: raises ValueError
def start() -> int:
    print("start")
    raise ValueError("start failure")
for index, character in enumerate("owned " + str(42), start()):
    print("must not enter")

#--- conditional_recursion_checks
#: compiles
def recursive(value: int) -> int:
    return recursive(value) if False else value
recursive(1)

#--- conditional_indirect_recursion
#: compiles
def first(value: int) -> int:
    return second(value) if False else value
def second(value: int) -> int:
    return first(value) if True else 0
first(1)

#--- unused_conditional_recursion
#: compiles
import helper
print(1)
#+++ helper.py
def recursive(value: int) -> int:
    return value if True else recursive(value)

#--- conditional_int_string
print(1 if True else "wrong")  # error: conditional result storage has no fixed native implementation for these operands. Return the same type from both branches

#--- conditional_container_types
values = [1] if True else ["wrong"]  # error: conditional result storage has no fixed native implementation for these operands. Return the same type from both branches

#--- conditional_wrong_context
values: list[str] = [] if True else [1]  # error: expected str, got int

#--- conditional_wrong_optional
value: int | None = None if True else False  # error: expected int, got bool

#--- conditional_distinct_optionals
def bad(number: int | None, flag: bool | None, choose: bool) -> int | None:
    return number if choose else flag  # error: expected int, got bool | None

#--- conditional_narrowing_does_not_escape
def bad(value: int | None) -> int:
    result = value + 1 if value is not None else 0
    return value  # error: expected int, got int | None

#--- conditional_dead_dynamic
print(1 if True else eval("2"))  # error: builtins.eval cannot execute Python source at runtime. Define the handlers as Python functions and select one by name

#--- conditional_unused_dynamic
def unused() -> int:
    return eval("1") if False else 2  # error: builtins.eval cannot execute Python source at runtime. Define the handlers as Python functions and select one by name
print(1)

#--- string_index_bool
print("abc"[True])  # error: expected int, got bool

#--- string_index_string
print("abc"["0"])  # error: expected int, got str

#--- string_index_optional
def bad(index: int | None) -> str:
    return "abc"[index]  # error: expected int, got int | None

#--- string_assignment
value = "abc"
value[0] = "x"  # error: indexed assignment requires a mutable typed list or dictionary

#--- string_deletion
value = "abc"
del value[0]  # error: deletion requires a dictionary subscript

#--- slice_bool_start
values = [1, 2][True:]  # error: expected int, got bool

#--- slice_bool_stop
value = "abc"[:False]  # error: expected int, got bool

#--- slice_bool_step
values = [1, 2][::True]  # error: expected int, got bool

#--- slice_string_bound
value = "abc"["1":]  # error: expected int, got str

#--- slice_optional_bool
def bad(step: bool | None) -> str:
    return "abc"[::step]  # error: expected int, got bool | None

#--- tuple_slice_dynamic_bound
def cut(stop: int) -> None:
    print((1, "two")[:stop])  # error: fixed tuple slice bounds must be integer literals

#--- heterogeneous_tuple_index_out_of_bounds
values = (1, "two")
print(values[2])  # error: tuple index is out of bounds

#--- slice_existing_type_change
original: list[int] = [1]
values: list[int | None] = original[:]  # error: expected list[int | None], got list[int]

#--- slice_dictionary
values = {0: 1}[:]  # error: slicing requires a concrete list, string, or bytes

#--- slice_wrong_element
values: list[int] = [1, 2]
values[:] = [True]  # error: expected int, got bool

#--- slice_deletion
values = [1, 2]
del values[:]  # error: deletion requires a dictionary subscript

#--- slice_augmented_assignment
values = [1, 2]
values[:] += [3]  # error: unsupported expression in the Imre subset

#--- string_iterator_escape
iterator = iter("abc")  # error: iter requires a supported iterator

#--- string_loop_uninitialized_target
for character in "":
    pass
print(character)  # error: local may be uninitialized on this path

#--- inactive_conditional_dynamic
import helper
print(1)
#+++ helper.py
if __name__ == "__main__":
    print(1 if True else eval("2"))  # error: builtins.eval cannot execute Python source at runtime. Define the handlers as Python functions and select one by name

#--- dead_imported_argument_contract
from helper import checked

print(checked("wrong") if False else 1)  # error: expected int, got str
#+++ helper.py
def checked(value: int) -> int:
    return value
