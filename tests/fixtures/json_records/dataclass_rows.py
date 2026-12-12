import json
from dataclasses import asdict, dataclass
from enum import StrEnum


class Kind(StrEnum):
    EMPTY = ""
    FULL = "東京"


@dataclass
class Item:
    count: int
    name: str | None = None


def item(i: int) -> Item:
    print("item", i)
    return Item(i, "a" if i else None)


def report(kind: Kind | None) -> str:
    rows = {}
    for i in range(3):
        rows[str(i % 2)] = {
            "item": asdict(item(i)),
            "kind": kind,
            "big": 1 << 65,
        }
    return json.dumps(rows, indent=2)


print(report(Kind.FULL))
print(report(Kind.EMPTY))
print(report(None))
record = Item(1)
snapshot = asdict(record)
record.count = 9
print(json.dumps(snapshot))
print(json.dumps({"kind": Kind.FULL, "item": asdict(record)}))
