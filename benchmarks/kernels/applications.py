"""Run the existing road and search CLIs on reproducible inputs."""

import json
import random
import subprocess
import sys
import tempfile
from contextlib import chdir
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APPS = ROOT / "benchmarks/applications"
EXAMPLES = ROOT / "examples"
TARGET = ROOT / "target/apps"


def grid(path, width):
    rng = random.Random(42)
    nodes = width * width
    arcs = 4 * width * (width - 1)
    with path.open("w") as graph:
        print("p sp", nodes, arcs, file=graph)
        for a in range(1, nodes + 1):
            for b in (a + 1, a + width):
                if b > nodes or (b == a + 1 and a % width == 0):
                    continue
                weight = rng.randint(1, 1000)
                print("a", a, b, weight, file=graph)
                print("a", b, a, weight, file=graph)
    return nodes, arcs


def ruff_sources(manifest, smoke):
    host = subprocess.check_output(
        ["rustc", "--print", "host-tuple"], text=True
    ).strip()
    meta = json.loads(
        subprocess.check_output(
            [
                "cargo",
                "metadata",
                "--locked",
                "--format-version",
                "1",
                "--filter-platform",
                host,
            ],
            cwd=ROOT,
        )
    )
    parser = next(p for p in meta["packages"] if p["name"] == "ruff_python_parser")
    ruff = Path(parser["manifest_path"]).parents[2]
    paths = subprocess.check_output(
        ["git", "ls-files", "*.rs"], cwd=ruff, text=True
    ).splitlines()
    if smoke:
        paths = paths[:32]
    manifest.write_text("\n".join(paths) + "\n")
    digest = sha256(manifest.read_bytes())
    hits = []
    for path in paths:
        data = (ruff / path).read_bytes()
        digest.update(sha256(data).digest())
        for n, line in enumerate(data.splitlines(), 1):
            if b"TODO" in line:
                hits.append(f"{path}:{n}\n")
    if not hits:
        raise ValueError("source corpus contains no matches")
    return ruff, len(paths), digest.hexdigest(), "".join(hits)


def applications(args, measure, shared):
    subprocess.run(
        [
            "cargo",
            "build",
            "--release",
            "--locked",
            "--manifest-path",
            APPS / "Cargo.toml",
            "--target-dir",
            TARGET,
            "--bin",
            "road-routing",
            "--bin",
            "source-search",
        ],
        check=True,
    )
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)

        def build(name, py, *sources):
            native = work / name
            rust = TARGET / "release" / name
            subprocess.run(
                [
                    args.compiler,
                    "build",
                    py,
                    "--module-root",
                    py.parent,
                    "--reachable-only",
                    "--no-cache",
                    "--opt-level",
                    "3",
                    "--clang",
                    args.clang,
                    "--runtime",
                    args.runtime,
                    "-o",
                    native,
                ],
                check=True,
            )
            commands = {
                "cpython": [sys.executable, "-EsB", py],
                "imre": [native],
                "rust": [rust],
            }
            files = (
                Path(__file__),
                APPS / "Cargo.lock",
                APPS / "Cargo.toml",
                py,
                *sources,
            )
            provenance = {
                "sources": {str(p.relative_to(ROOT)): shared.sha256(p) for p in files},
                "binaries": {
                    "imre": shared.sha256(native),
                    "rust": shared.sha256(rust),
                },
            }
            return commands, provenance

        commands, meta = build(
            "road-routing",
            EXAMPLES / "road_routing.py",
            EXAMPLES / "route_planner.py",
            APPS / "roads.rs",
        )
        graph = work / "graph"
        width = 8 if args.smoke else 260
        nodes, arcs = grid(graph, width)
        meta["input_sha256"] = shared.sha256(graph)
        queries = [f"1,{nodes}", f"{width},{nodes - width + 1}"]
        # Verified by independent reverse Dijkstra searches using heapq.
        distances = "3073\n3974\n" if args.smoke else "120876\n122473\n"
        for name, pairs, expected in (
            ("roads_load", [], f"{nodes} {arcs}\n"),
            ("roads", queries, distances),
        ):
            yield (
                measure(
                    commands,
                    (name, nodes, len(pairs)),
                    args.samples,
                    expected=expected,
                    argv=[graph, *pairs],
                )
                | meta
            )

        commands, meta = build("source-search", APPS / "search.py", APPS / "search.rs")
        manifest = work / "manifest"
        ruff, count, digest, expected = ruff_sources(manifest, args.smoke)
        meta["input_sha256"] = digest
        with chdir(ruff):
            row = measure(
                commands,
                ("source_search", count, 1),
                args.samples,
                expected=expected,
                argv=[manifest],
            )
        yield row | meta
