def read(events: list[int]) -> str:
    events.append(1)
    return "|é||末|"


def captured(events: list[int]) -> list[str]:
    fields = read(events).split("|")
    events.append(2)
    result: list[str] = []
    for field in fields:
        result.append(field)
    return result


def until_stop(text: str) -> list[str]:
    fields = text.split("|")
    text = "replaced"
    result: list[str] = []
    for field in fields:
        if field == "stop":
            break
        if field == "skip":
            continue
        result.append(field)
    else:
        result.append("exhausted")
    return result


def aliased(text: str) -> list[str]:
    fields = text.split("|")
    alias = fields
    alias[0] = "changed"
    result: list[str] = []
    for field in fields:
        result.append(field)
    return result


def twice(text: str) -> list[str]:
    fields = text.split("|")
    result: list[str] = []
    for field in fields:
        result.append(field)
    for field in fields:
        result.append(field)
    return result


def limited(text: str, separator: str) -> list[str]:
    fields = text.split(separator, 1)
    result: list[str] = []
    for field in fields:
        result.append(field)
    return result


def accept(line: str, selected: set[str], excluded: set[str]) -> bool:
    fields = line.strip().split("|")
    for node in fields[1].split(" "):
        if "cut" in node:
            excluded.add(fields[0])
    return int(fields[2]) > 0 and fields[3] in selected and fields[3] not in excluded


def check_columns() -> None:
    selected = {"r", "é", ""}
    excluded: set[str] = set()
    for line in ["r|a|1|r", "r|cut cut|0", "é|a|1|é", "é|cut|bad", "é|a|1|é", "x|cut|1", "r|a|1|", ""]:
        try:
            print(accept(line, selected, excluded))
        except (IndexError, ValueError) as exc:
            print(str(exc))
        print(sorted(excluded))


events: list[int] = []
print("~".join(captured(events)))
print(events[0])
print(events[1])
print("~".join(until_stop("a|skip|é|stop|z")))
print("~".join(until_stop("")))
print("~".join(aliased("first|last")))
print("~".join(twice("a||b")))
print("~".join(limited("a||b", "|")))
check_columns()
