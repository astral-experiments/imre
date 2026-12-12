import sys

def count_gc(path: str) -> int:
    with open(path, encoding="utf-8") as rows:
        return sum(sum(c in "GC" for c in line) for i, line in enumerate(rows) if i % 4 == 1)

print(count_gc(sys.argv[1]))
