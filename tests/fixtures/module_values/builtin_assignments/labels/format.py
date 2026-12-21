def byte_count(text: str) -> int:
    input = text.encode()
    return len(input)
