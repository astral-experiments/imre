# Compare loop exhaustion, break paths, and finally-aware else suites with CPython.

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

#--- zero_while_fallthrough
def bad() -> int:  # error: not every path returns the declared type
    while 0:
        return 1

#--- while_else_continue_without_outer
while False:
    pass
else:
    continue  # error: unsupported statement in the Imre subset

#--- wrong_else_assignment_type
def bad(values: list[int]) -> int:
    result = 0
    for value in values:
        break
    else:
        result = "wrong"
    return result  # error: [invalid-return-type] Return type does not match returned value
