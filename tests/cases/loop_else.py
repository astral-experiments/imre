# Compare loop exhaustion, break paths, and finally-aware else suites with CPython.

#--- break_before_finally
#: raises UnboundLocalError
def choose(run: bool, early: bool) -> str:
    while run:
        if early:
            break
        try:
            break
        finally:
            word = 'late'
    else:
        word = 'else'
    return word

print(choose(False, True))
print(choose(True, False))
print(choose(True, True))

#--- finally_break_leaves_unbound
#: raises UnboundLocalError
def bad(values: list[int]) -> int:
    for value in values:
        try:
            continue
        finally:
            if value == 1:
                break
    else:
        result = 2
    return result
bad([1])

#--- while_else_body_binding_unbound
#: raises UnboundLocalError
def bad(flag: bool) -> int:
    while flag:
        result = 1
        flag = False
    else:
        return result
bad(False)

#--- while_break_leaves_unbound
#: raises UnboundLocalError
def bad(flag: bool) -> int:
    while flag:
        break
    else:
        result = 2
    return result
bad(True)

#--- for_break_leaves_unbound
#: raises UnboundLocalError
def bad(values: list[int]) -> int:
    for value in values:
        if value == 1:
            break
    else:
        result = 2
    return result
bad([1])

#--- range_zero_step_skips_else
#: raises ValueError
for value in range(0, 0, 0):
    print(value)
else:
    print("must not execute")

#--- dictionary_changed_after_last_item
#: raises RuntimeError
mapping = {"only": 1}
for key in mapping:
    print(key)
    mapping["added"] = 2
else:
    print("must not execute")

#--- iterator_failure_skips_else
#: raises ValueError
def source() -> list[int]:
    print("source")
    raise ValueError("iterator")
for value in source():
    print(value)
else:
    print("must not execute")

#--- condition_failure_skips_else
#: raises ValueError
def condition() -> bool:
    print("condition")
    raise ValueError("condition")
while condition():
    print("body")
else:
    print("must not execute")

#--- for_else_failure
#: raises ValueError
for value in range(0):
    print(value)
else:
    print("else")
    raise ValueError("for else")

#--- while_else_failure
#: raises ValueError
while False:
    print("body")
else:
    print("else")
    raise ValueError("while else")

#--- constant_while_break
def bad(stop: bool) -> int:  # error: not every path returns the declared type
    while True:
        if stop:
            break
        return 1

#--- constant_while_finally_break
def bad(stop: bool) -> int:  # error: not every path returns the declared type
    while 1:
        try:
            return 1
        finally:
            if stop:
                break

#--- zero_while_fallthrough
def bad() -> int:  # error: not every path returns the declared type
    while 0:
        return 1

#--- for_else_target_unbound
for value in range(0):
    pass
else:
    print(value)  # error: local may be uninitialized on this path

#--- except_target_deleted_on_break
def bad(values: list[int]) -> str:
    for value in values:
        try:
            raise ValueError("caught")
        except ValueError as error:
            break
    else:
        error = ValueError("empty")
    return str(error)  # error: local may be uninitialized on this path

#--- for_else_break_without_outer
for value in range(1):
    pass
else:
    break  # error: unsupported statement in the Imre subset

#--- while_else_continue_without_outer
while False:
    pass
else:
    continue  # error: unsupported statement in the Imre subset

#--- dead_for_else_dynamic
for value in range(1):
    break
else:
    eval("1")  # error: builtins.eval cannot execute Python source at runtime. Define the handlers as Python functions and select one by name

#--- dead_while_else_dynamic
while True:
    break
else:
    eval("1")  # error: builtins.eval cannot execute Python source at runtime. Define the handlers as Python functions and select one by name

#--- wrong_else_assignment_type
def bad(values: list[int]) -> int:
    result = 0
    for value in values:
        break
    else:
        result = "wrong"
    return result  # error: [invalid-return-type] Return type does not match returned value
