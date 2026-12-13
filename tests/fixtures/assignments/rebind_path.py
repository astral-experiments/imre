from pathlib import Path


def parts(path: Path) -> list[str]:
    return [path.name, path.stem]


def main() -> None:
    path = Path("abc.txt")
    original = path
    path = parts(path)
    path.append("extra")
    print(original.name, path)


main()
