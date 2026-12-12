"""Check and benchmark pinned, unchanged Python programs on Linux."""

import argparse
import html
import json
import math
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from collections import Counter
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import survey
import workloads
from benchmark import executable, pin_cpu, sha256

HERE = Path(__file__).resolve().parent


class Cache:
    def __init__(self, path, offline):
        self.path = path
        self.offline = offline
        path.mkdir(exist_ok=True, parents=True)

    def fetch(self, url, digest):
        if not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError(f"Invalid SHA-256 for {url}")
        dst = self.path / digest
        if not dst.exists():
            if self.offline:
                raise FileNotFoundError(f"Missing cached file {digest} for {url}")
            with tempfile.TemporaryDirectory(dir=self.path) as tmp:
                path = Path(tmp) / "download"
                subprocess.run(
                    [
                        "curl",
                        "-qfsSL",
                        "--proto",
                        "=https",
                        "--retry",
                        "3",
                        "--max-time",
                        "90",
                        "-o",
                        path,
                        url,
                    ],
                    check=True,
                )
                if sha256(path) != digest:
                    raise ValueError(f"Download checksum mismatch for {url}")
                path.replace(dst)
        elif sha256(dst) != digest:
            raise ValueError(f"Corrupt cache entry {dst} for {url}")
        return dst

    def raw(self, source, digest):
        if (
            not re.fullmatch(r"[\w.-]+/[\w.-]+/[0-9a-f]{40}/[\w./+-]+", source)
            or ".." in Path(source).parts
        ):
            raise ValueError(f"Invalid GitHub pin {source}")
        return self.fetch(f"https://raw.githubusercontent.com/{source}", digest)


def invoke(job, command, work):
    env = {"PATH": os.defpath, "HOME": str(work), "LC_ALL": "C.UTF-8"}
    for name in job.outputs:
        (work / name).unlink(missing_ok=True)
    if job.in_place:
        path, data = job.in_place
        path.write_bytes(data)
    with (
        (job.stdin or Path(os.devnull)).open("rb") as inp,
        (work / "stdout").open("wb") as out,
    ):
        start = time.perf_counter_ns()
        for args in job.calls:
            proc = subprocess.run(
                [*command, *args],
                check=False,
                cwd=work,
                env=env,
                stdin=inp,
                stdout=out,
                stderr=subprocess.PIPE,
                timeout=60,
            )
            if proc.returncode or proc.stderr:
                raise RuntimeError(
                    f"{proc.args} exited {proc.returncode}: {proc.stderr!r}"
                )
        elapsed = time.perf_counter_ns() - start
    for name, expected in job.outputs.items():
        actual = sha256(work / name)
        if actual != expected:
            raise ValueError(
                f"{job.name} ({command[0]}) {name}: {actual} != {expected}"
            )
    return elapsed


def measure(args, spec, work, cache):
    source = work / Path(spec["source"]).name
    shutil.copyfile(cache.raw(spec["source"], spec["sha256"]), source)
    binary = work / "native"
    start = time.perf_counter_ns()
    subprocess.run(
        [
            args.compiler,
            "build",
            "--no-cache",
            "--opt-level",
            "3",
            "--runtime",
            args.runtime,
            "--clang",
            args.clang,
            source,
            "-o",
            binary,
        ],
        check=True,
        stdout=subprocess.PIPE,
        timeout=120,
    )
    compile_ns = time.perf_counter_ns() - start
    commands = {"cpython": [sys.executable, "-I", source], "imre": [binary]}
    metadata = {}
    for job in workloads.prepare(spec, work, cache):
        if job.graph:
            if "rust" not in commands:
                reference = HERE / (spec["name"] + ".rs")
                rust = work / "reference"
                subprocess.run(
                    ["rustc", "--edition=2024", "-O", reference, "-o", rust],
                    check=True,
                    timeout=120,
                )
                commands["rust"] = [rust]
                metadata["rustc"] = subprocess.check_output(
                    ["rustc", "--version"], text=True
                ).strip()
            metadata["input_bytes"] = job.graph.stat().st_size
            metadata["input_sha256"] = sha256(job.graph)
            metadata["speedup_goal"] = 3 if job.name != spec["name"] else 1
            if spec["name"] == "odgi" and job.name != "odgi":
                metadata["rust_time_goal"] = 1.5
        elif job.name in (
            "espnet",
            "vg",
            "sra-tools-32x",
            "kaldi-filt",
            "kaldi-scores",
        ):
            metadata["speedup_goal"] = 3
        wall = {key: [] for key in commands}
        order = list(commands)
        for sample in range(-1, args.samples):
            # Rotate each reversed/forward pair to cover all six orders.
            if len(order) == 3 and sample > 0 and sample % 2 == 0:
                order = order[1:] + order[:1]
            for key in order if sample % 2 else reversed(order):
                ns = invoke(job, commands[key], work)
                if sample >= 0:
                    wall[key].append(ns)
        yield dict(
            name=job.name,
            source=spec["source"],
            sha256=spec["sha256"],
            calls=len(job.calls),
            outputs=job.outputs,
            compile_ns=compile_ns,
            wall_ns=wall,
            **metadata,
        )


def link(source, label):
    owner, project, ref, path = source.split("/", 3)
    return f"[{label}](https://github.com/{owner}/{project}/blob/{ref}/{path})"


def report(result):
    print("## Upstream Python scripts")
    if result["jobs"]:
        scripts = {job["source"] for job in result["jobs"]}
        print(
            f"\nVerified outputs for {len(scripts)} unchanged scripts "
            f"across {len(result['jobs'])} timed jobs."
        )
        print(
            "\nWall medians include process startup and I/O. Header generators run serially. "
            "Payback counts jobs needed to cover one uncached build.\n"
        )
        print(
            "| Job | Calls | CPython ms | Imre ms | CPython / Imre | Compile ms | Payback |"
        )
        print("|---|---:|---:|---:|---:|---:|---:|")
        for job in result["jobs"]:
            cp = median(job["wall_ns"]["cpython"])
            native = median(job["wall_ns"]["imre"])
            cost = job["compile_ns"]
            payback = math.ceil(cost / (cp - native)) if cp > native else "—"
            speed = f"{cp / native:.2f}×"
            if native > cp:
                speed = f"**{speed} (slower than CPython)**"
            elif cp / native < job.get("speedup_goal", 1):
                speed = f"**{speed} (below {job['speedup_goal']}× goal)**"
            print(
                f"| {link(job['source'], job['name'])} | {job['calls']} | "
                f"{cp / 1e6:.2f} | {native / 1e6:.2f} | {speed} | {cost / 1e6:.0f} | {payback} |"
            )
    graphs = [job for job in result["jobs"] if "rust" in job["wall_ns"]]
    if graphs:
        print("\n### Genome graph throughput\n")
        print(
            "Throughput uses input MB per wall second. Lower Imre / Rust time is better.\n"
        )
        print("| Job | CPython MB/s | Imre MB/s | Rust MB/s | Rust ms | Imre / Rust |")
        print("|---|---:|---:|---:|---:|---:|")
        for job in graphs:
            cp, native, rust = (
                median(job["wall_ns"][k]) for k in ("cpython", "imre", "rust")
            )
            size = job["input_bytes"] * 1000
            ratio = f"{native / rust:.2f}×"
            if "rust_time_goal" in job and native / rust > job["rust_time_goal"]:
                ratio = f"**{ratio} (above {job['rust_time_goal']}× goal)**"
            print(
                f"| {job['name']} | {size / cp:.1f} | {size / native:.1f} | "
                f"{size / rust:.1f} | {rust / 1e6:.2f} | {ratio} |"
            )
    rows = result["survey"]
    if not rows:
        return
    counts = Counter(r["blocker"] for r in rows)
    accepted = sum(r["default"] is None or r["reachable"] is None for r in rows)
    print(
        f"\n{accepted} of {len(rows)} previously blocked scripts pass at least one check. "
        "The survey checks without execution. Full runs also time promoted scripts.\n"
    )
    print("### First blockers on the Milestone 7 baseline\n")
    print(", ".join(f"{key} ({n})" for key, n in counts.most_common()))
    print("\n<details><summary>Current compiler diagnostics</summary>\n")
    print("| Script | Default check | Reachable only |")
    print("|---|---|---|")
    for row in rows:
        source = row["source"]
        title = f"{source.split('/')[1]}/{Path(source).name}"
        if row["default"]:
            source += "#L" + row["default"].split(":", 1)[0]
        first, second = (
            html.escape(row[k]).replace("|", "&#124;") if row[k] else "**Passed**"
            for k in ("default", "reachable")
        )
        print(
            f"| {link(source, title)} | {first} | {second if second != first else 'Same'} |"
        )
    print("\n</details>")


def main():
    specs = tomllib.loads((HERE / "workloads.toml").read_text())["script"]
    scripts = tomllib.loads((HERE / "survey.toml").read_text())["script"]
    promoted = {row["workload"]: row for row in scripts if "workload" in row}
    for spec in specs:
        if "source" not in spec:
            pin = promoted[spec["name"]]
            spec.update(source=pin["source"], sha256=pin["sha256"])
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--compiler", default="target/release/imre")
    p.add_argument(
        "--runtime", type=Path, default=Path("target/release/libimre_runtime.a")
    )
    p.add_argument("--clang", default="clang-18")
    p.add_argument("--cpu", type=int)
    p.add_argument("--samples", type=int, default=6)
    subset = p.add_mutually_exclusive_group()
    subset.add_argument(
        "--workload", choices=[s["name"] for s in specs], help="Only run this script"
    )
    subset.add_argument(
        "--survey-only",
        action="store_true",
        help="Only check previously blocked scripts",
    )
    p.add_argument("--cache", type=Path, default=HERE.parent / "local/oss")
    p.add_argument(
        "--offline", action="store_true", help="Require all pinned assets in the cache"
    )
    p.add_argument(
        "--output", type=Path, required=True, help="New file for raw JSON measurements"
    )
    args = p.parse_args()
    if args.output.exists() or args.samples < 2 or args.samples % 2:
        p.error("use a new output path and a positive even sample count")
    if sys.implementation.name != "cpython":
        p.error("use the reference CPython interpreter")
    os.environ.pop("IMREFLAGS", None)
    os.environ.pop("IMRE_ENCODED_FLAGS", None)
    args.compiler = executable(args.compiler)
    cache = Cache(args.cache, args.offline)
    result = {
        "revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=HERE, text=True
        ).strip(),
        "cpu": pin_cpu(args.cpu),
        "platform": platform.platform(),
        "python": sys.version,
        "compiler_sha256": sha256(Path(args.compiler)),
        "jobs": [],
        "survey": [],
        "harness_sha256": {
            f.name: sha256(f)
            for f in HERE.iterdir()
            if f.suffix in (".toml", ".py", ".rs")
        },
    }
    if not args.workload:
        with tempfile.TemporaryDirectory() as tmp:
            result["survey"] = survey.run(scripts, args.compiler, Path(tmp), cache.raw)
    if not args.survey_only:
        args.clang = executable(args.clang)
        result["clang"] = subprocess.check_output(
            [args.clang, "--version"], text=True
        ).splitlines()[0]
        result["runtime_sha256"] = sha256(args.runtime)
        for spec in specs:
            if args.workload and args.workload != spec["name"]:
                continue
            with tempfile.TemporaryDirectory() as tmp:
                result["jobs"].extend(measure(args, spec, Path(tmp), cache))
    with args.output.open("x") as out:
        json.dump(result, out, indent=2)
    report(result)


if __name__ == "__main__":
    main()
