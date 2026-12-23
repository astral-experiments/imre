"""Generate the float programs that are too large or repetitive to write by hand."""

import math
import random
import struct
import sys


def literal(value: float) -> str:
    return repr(value) if math.isfinite(value) else f"float({str(value)!r})"


def generated() -> dict[str, str]:
    rng = random.Random(0x0A17F10A7)
    floats = [
        0.0,
        -0.0,
        1.0,
        -1.0,
        0.1,
        -0.1,
        0.5,
        -0.5,
        1.5,
        -1.5,
        1e-5,
        1e-4,
        1e15,
        1e16,
        9007199254740992.0,
        9007199254740994.0,
        5e-324,
        -5e-324,
        2.225073858507201e-308,
        2.2250738585072014e-308,
        1e308,
        -1e308,
        sys.float_info.max,
        -sys.float_info.max,
        float("inf"),
        float("-inf"),
        float("nan"),
    ]
    matrix = "values: list[float] = [" + ", ".join(map(literal, floats)) + "]\n"
    matrix += "for left in values:\n    for right in values:\n"
    for op in ["+", "-", "*"]:
        matrix += f"        print(left {op} right)\n"
    for op in ["/", "//", "%"]:
        matrix += f"        try:\n            print(left {op} right)\n        except ZeroDivisionError:\n            print('zero')\n"
    for op in ["==", "!=", "<", "<=", ">", ">="]:
        matrix += f"        print(left {op} right)\n"

    integers = [
        0,
        1,
        -1,
        2**53 - 1,
        2**53,
        2**53 + 1,
        -(2**53 + 1),
        2**62 - 1,
        2**62,
        2**128 + 2**75,
        2**128 + 2**75 + 2,
        -(2**128 + 2**75 + 2),
        10**400,
        -(10**400),
    ]
    mixed = "integers = [" + ", ".join(map(str, integers)) + "]\n"
    mixed += "floats: list[float] = [" + ", ".join(map(literal, floats)) + "]\n"
    mixed += "for integer in integers:\n    for floating in floats:\n"
    for op in ["==", "!=", "<", "<=", ">", ">="]:
        mixed += f"        print(integer {op} floating)\n        print(floating {op} integer)\n"
    for op in ["+", "-", "*", "/", "//", "%"]:
        for left, right in [("integer", "floating"), ("floating", "integer")]:
            mixed += f"        try:\n            print({left} {op} {right})\n        except OverflowError:\n            print('overflow')\n        except ZeroDivisionError:\n            print('zero')\n"

    random_floats: list[float] = []
    while len(random_floats) < 512:
        value = struct.unpack("!d", rng.getrandbits(64).to_bytes(8))[0]
        if math.isfinite(value):
            random_floats.append(value)
    formatting = (
        "values: list[float] = ["
        + ", ".join(map(literal, floats + [900719925474099.25] + random_floats))
        + "]\n"
    )
    formatting += "for value in values:\n    print(value)\n    print(str(value))\n    print(f'{value!s}:{value:}')\n    print(+value)\n    print(-value)\n    print(float(value))\n    print(float(str(value)))\n    try:\n        print(int(value))\n    except ValueError:\n        print('nan')\n    except OverflowError:\n        print('infinite')\n"
    formatting += "print(float())\nprint(float(True))\nprint(float(False))\n"

    max_integer = int(sys.float_info.max)
    pairs = [(10**400, 10**400), (10**400 + 1, 10**400 - 1), (0, -1), (1, 0)]
    for exponent in [-1076, -1075, -1074, -1023, -1022, -53, 0, 53, 1023, 1024]:
        for delta in [-1, 0, 1]:
            numerator = (2**1200 + delta) << max(exponent, 0)
            denominator = 2**1200 << max(-exponent, 0)
            pairs.extend(
                [
                    (numerator, denominator),
                    (-numerator, denominator),
                    (numerator, -denominator),
                ]
            )
    pairs.extend(
        (max_integer + delta, 1) for delta in [0, 2**970 - 1, 2**970, 2**970 + 1]
    )
    for delta in [-1, 0, 1]:
        for _ in range(16):
            pairs.append((2**53 + delta, rng.randrange(-(2**53), 2**53)))
    for _ in range(256):
        size = rng.randrange(100, 6000)
        numerator = rng.getrandbits(size) | 1
        denominator = rng.getrandbits(size) | 1
        exponent = rng.randrange(-1080, 1030)
        numerator <<= max(exponent, 0)
        denominator <<= max(-exponent, 0)
        pairs.append((numerator, denominator))
    ratios = (
        "pairs: list[tuple[int, int]] = [\n"
        + "\n".join(f"    ({left}, {right})," for left, right in pairs)
        + "\n]\n"
    )
    ratios += "for left, right in pairs:\n    try:\n        print(left / right)\n    except ZeroDivisionError:\n        print('zero')\n    except OverflowError:\n        print('overflow')\n"
    conversions = (
        "values = ["
        + ", ".join(
            map(
                str,
                integers
                + [max_integer, max_integer + 2**970 - 1, max_integer + 2**970],
            )
        )
        + "]\n"
    )
    conversions += "for value in values:\n    try:\n        print(float(value))\n    except OverflowError:\n        print('overflow')\n"

    text = [
        "0",
        "-0",
        "+.5",
        "1.",
        "1_0.5_0e-0_1",
        "-1e-9999",
        "1e9999",
        "INF",
        "-Infinity",
        "+NaN",
        "-nan",
        " \u2003-١_٢.٥e+٢\u00a0",
        "１２.３",
        "𝟏𝟐.𝟓",
        "\U000116d1.\U0001ccf8",
        "\U00011de0",
        "1e\U00011de9",
        "",
        "_1",
        "1_",
        "1__2",
        "1_.0",
        "1._0",
        "1e_2",
        "1e+_2",
        ".",
        "1e",
        "0x1",
        "nan(1)",
        "can't\nparse λ",
        "1\0",
        "1 2",
        "²",
        "\x1c1",
    ]
    parsing = (
        "texts = "
        + repr(text)
        + "\nfor text in texts:\n    try:\n        print(float(text))\n    except ValueError as error:\n        print(str(error))\n        print(repr(error.args))\n"
    )
    return {
        "arithmetic_matrix": matrix,
        "mixed_matrix": mixed,
        "formatting": formatting,
        "ratios": ratios,
        "conversions": conversions,
        "parsing": parsing,
    }
