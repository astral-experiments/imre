def disjoint(text: str, keys: set[str]) -> bool:
    fields = text.replace("a", " ").replace("|", " ").strip().split(" ")
    return len(keys.intersection(fields)) == 0


def modified(text: str) -> None:
    keys = {"hello"}
    fields = text.replace("+", "|").split("|")
    text = "unrelated"
    keys.add("猫")
    print(text, len(keys.intersection(fields)) == 0)


def mutable(text: str) -> None:
    keys = {"different"}
    fields = text.split(",")
    alias = fields
    alias[0] = "different"
    print(len(keys.intersection(fields)) == 0)


def checked(row: str, active: bool) -> bool:
    keys = {"no"}
    fields = row.split(",")
    parts = fields[2].strip().split(" ")
    return active and len(keys.intersection(parts)) == 0


for s in ["", "||", "b||c", "\x1c|é a東京 \u2003", "x\t猫", "\0aa🦄", "b|é"]:
    print(disjoint(s, {""}), disjoint(s, {"é", "東京", "🦄"}))
modified("abc+猫")
mutable("x,y")
print(checked("a,b,no", True))
try:
    print(checked("short", False))
except IndexError:
    print("checked even when disabled")
