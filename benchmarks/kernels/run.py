"""Compare native kernels against CPython and optimized Rust on Linux."""

import argparse
import json
import platform
import runpy
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from hashlib import sha256
from itertools import permutations
from pathlib import Path
from statistics import median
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
    yield "frequency_unique", 128 if smoke else 32_768, 8 if smoke else 64
    for size in (4, 1024 if smoke else 32_768):
        yield "churn", size, 32 if smoke else 65_536
    for group in SCANS:
        for kernel in group:
            yield kernel, 128 if smoke else 65_536, 2 if smoke else 64
    for kernel in ("masked", "masked_commuted", "masked_xor"):
        yield kernel, 12345, 37 if smoke else 4_194_304


def measure(commands, case, samples, stdin=b"", expected=None):
    kernel, size, rounds = case
    values = {name: [] for name in commands}
    args = [] if stdin else [kernel, str(size), str(rounds)]
    # The first warmup supplies a CPython oracle for kernels.
    for n in range(-1, samples):
        for name in ORDERS[max(0, n) % len(ORDERS)]:
            result = shared.run(commands[name] + args, stdin, timeout=120)
            actual = result["stdout"]
            if expected is None:
                expected = actual
            if actual != expected:
                raise ValueError(
                    f"{case} {name} output mismatch: {actual[:100]!r} vs {expected[:100]!r}"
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
        "checksum": sha256(expected.encode()).hexdigest() if stdin else int(expected),
        "samples_ns": values,
        "median_ns": medians,
    }


def planner(args):
    validator = HERE.parent / "dependency_validate.py"
    app = SimpleNamespace(**runpy.run_path(str(validator)))
    imre, rust = (path.resolve(strict=True) for path in args.planner)
    size = 32 if args.smoke else 8192
    tasks = app.make_workload(size, seed=42)
    lookup = tasks[size // 2].name
    stdin = app.input_text(tasks, lookup).encode()
    commands = {
        "cpython": app.python_command(sys.executable),
        "imre": [imre],
        "rust": [rust],
    }
    case = measure(
        commands,
        ("dependency_planner", size, 1),
        args.samples,
        stdin,
        app.expected_output(tasks, lookup),
    )
    reference = HERE.parent / "reference/dependency_planner"
    sources = [
        validator,
        *app.package_sources(),
        reference / "src/main.rs",
        reference / "Cargo.lock",
        reference / "Cargo.toml",
        reference / "build.py",
    ]
    case["sources"] = {
        str(p.relative_to(shared.ROOT)): shared.sha256(p) for p in sources
    }
    case["stdin_sha256"] = sha256(stdin).hexdigest()
    case["binaries"] = {"imre": shared.sha256(imre), "rust": shared.sha256(rust)}
    return case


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
        "--planner",
        type=Path,
        nargs=2,
        metavar=("IMRE", "RUST_I64"),
        help="also measure the prebuilt dependency planners",
    )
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
        "date_utc": datetime.now(UTC).isoformat(),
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
            "timer": shared.sha256(HERE.parent / "benchmark.py"),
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
    for group in (*SCANS, ("masked", "masked_commuted")):
        if len({checksums[name] for name in group}) != 1:
            raise ValueError(f"Equivalent kernels differ: {group}")
    if args.planner:
        report["cases"].append(planner(args))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
