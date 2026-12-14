def measure(count: int) -> int:
    print("measure", count)
    if count < 0:
        raise ValueError("negative count")
    return count * 2


class Record:
    def __init__(self, name, count=3):
        self.name = name
        self.count = count
        self.score = measure(self.count)
        self.names = [name]

    def describe(self):
        return self.names[0] + ":" + self.name


class Special(Record):
    pass


class Holder:
    def __init__(self, record):
        self.record = record


class Label:
    def __init__(self, text=None):
        self.text = text

    def current(self):
        return self.text


Alias = Record


def make(label):
    return Alias(name=label)


def named(text):
    return Label(text=text)


print(Label().current() is None)
value = named("ready").current()
if value is not None:
    print(value.upper())
first = make("first")
second = Special(count=5, name="second")
holder = Holder(first)
holder.record.name = "renamed"
names = first.names
names[0] = "edited"
print(first.describe(), first.count, first.score)
print(second.describe(), second.count, second.score)
try:
    Alias("error", -1)
except ValueError as exc:
    print(str(exc))
