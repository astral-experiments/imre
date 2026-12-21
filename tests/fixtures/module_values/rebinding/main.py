import library
from library import NAME

print(library.ORIGINAL)
print(NAME)
print(library.preview(), library.current())
print(library.DEPENDENT)
print(library.INITIAL)


def set_label():
    global label
    label = NAME


label = ""
set_label()
print(label)
