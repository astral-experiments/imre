# Compare guarded lookup, byte decoding, and integer loop optimizations with CPython.

#--- mapping_shadowed_by_target
def bad(mapping: dict[str, int]) -> list[int]:
    return [mapping[mapping] for mapping in "aa"]  # error: expected int, got str
