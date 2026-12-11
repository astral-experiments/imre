"""Compare native kernels against CPython and optimized Rust on Linux."""

import argparse
from datetime import datetime, timezone
from itertools import permutations
import json
from pathlib import Path
import platform
import runpy
from statistics import median
import subprocess
import sys
import tempfile
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
shared = SimpleNamespace(**runpy.run_path(str(HERE.parent / "benchmark.py")))
PY = HERE / "workload.py"
RS = HERE / "workload.rs"
ORDERS = list(permutations(("cpython", "imre", "rust")))
SCANS = (
    ("indexed", "indexed_len", "iterated"),
    ("count_indexed", "count_iterated"),
)


def cases(smoke):
    yield "startup", 0, 0
    for factor in (1, 2, 4):
        yield "long_keys", 512 * factor, (4 if smoke else 65_536) * factor
    yield "frequency", 4096, 2 if smoke else 512
    for size in (4, 1024 if smoke else 32_768):
        yield "churn", size, 32 if smoke else 65_536
    for group in SCANS:
        for kernel in group:
            yield kernel, 128 if smoke else 65_536, 2 if smoke else 64
    yield "masked", 12345, 37 if smoke else 4_194_304


def measure(commands, case, samples):
    kernel, size, rounds = case
    values = {name: [] for name in commands}
    expected = None
    # Round -1 warms each executable and obtains CPython's reference output.
    for n in range(-1, samples):
        for name in ORDERS[max(0, n) % len(ORDERS)]:
            command = [*commands[name], kernel, str(size), str(rounds)]
            result = shared.run(command, b"", timeout=120)
            actual = result["stdout"]
            if expected is None:
                expected = actual
            if actual != expected:
                raise ValueError(
                    f"{case} {name} returned {actual!r}, expected {expected!r}"
                )
            if n >= 0:
                values[name].append(result["elapsed_ns"])
    medians = {name: median(ns) for name, ns in values.items()}
    display = "  ".join(f"{name} {ns / 1e6:.2f} ms" for name, ns in medians.items())
    print(f"{kernel} {size} {rounds}  {display}", flush=True)
    return {
        "kernel": kernel,
        "size": size,
        "rounds": rounds,
        "checksum": int(expected),
        "samples_ns": values,
        "median_ns": medians,
    }


def output(*command):
    return subprocess.check_output(command, text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", default="target/release/imre")
    parser.add_argument(
        "--runtime", type=Path, default="target/release/libimre_runtime.a"
    )
    parser.add_argument("--clang", default="clang-18")
    parser.add_argument(
        "--cpu", type=int, help="Linux CPU to pin (default: first allowed)"
    )
    parser.add_argument(
        "--samples", type=shared.positive_int, default=6, help="multiple of six"
    )
    parser.add_argument(
        "--smoke", action="store_true", help="use tiny inputs for correctness only"
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.samples % len(ORDERS):
        parser.error("--samples must be a multiple of six")
    if sys.implementation.name != "cpython":
        parser.error("run the harness under the reference CPython interpreter")
    if args.output.exists():
        parser.error("--output must be a new file")

    compiler = shared.executable(args.compiler)
    runtime = args.runtime.resolve(strict=True)
    clang = shared.executable(args.clang)
    python = json.loads(output(sys.executable, "-I", "-c", shared.PYTHON_INFO))
    del python["executable"]
    report = {
        "date_utc": datetime.now(timezone.utc).isoformat(),
        "git": {
            "revision": output("git", "-C", shared.ROOT, "rev-parse", "HEAD"),
            "dirty": bool(output("git", "-C", shared.ROOT, "status", "--porcelain")),
        },
        "platform": platform.platform(),
        "cpu": shared.pin_cpu(args.cpu),
        "tools": {
            "cpython": python,
            "imre": output(compiler, "--version"),
            "clang": output(clang, "--version").splitlines()[0],
            "rustc": output("rustc", "-vV"),
        },
        "sha256": {
            "compiler": shared.sha256(Path(compiler)),
            "runtime": shared.sha256(runtime),
            "python_source": shared.sha256(PY),
            "rust_source": shared.sha256(RS),
            "harness": shared.sha256(Path(__file__)),
        },
        "smoke": args.smoke,
        "timing": "Fresh-process wall time including startup, setup, output and shutdown",
        "warmup_order": ORDERS[0],
        "sample_orders": ORDERS * (args.samples // len(ORDERS)),
    }
    with tempfile.TemporaryDirectory() as tmp:
        native = str(Path(tmp) / "native")
        rust = str(Path(tmp) / "rust")
        subprocess.run(
            [
                compiler,
                "build",
                PY,
                "--opt-level",
                "3",
                "--no-cache",
                "--runtime",
                runtime,
                "--clang",
                clang,
                "-o",
                native,
            ],
            check=True,
        )
        subprocess.run(["rustc", "--edition=2024", "-O", RS, "-o", rust], check=True)
        commands = {
            "cpython": [sys.executable, "-I", str(PY)],
            "imre": [native],
            "rust": [rust],
        }
        report["cases"] = [
            measure(commands, case, args.samples) for case in cases(args.smoke)
        ]
    checksums = {case["kernel"]: case["checksum"] for case in report["cases"]}
    for group in SCANS:
        if len({checksums[name] for name in group}) != 1:
            raise ValueError(f"Equivalent scans differ: {group}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
