"""Print a Markdown timing summary. Pass main reports newest first."""

import argparse
import json
from pathlib import Path


def comparison_key(record, case):
    # Imre binaries may change. Workload, timing protocol and controls must match.
    hashes = record["sha256"]
    inputs = (
        (case["sources"], case["stdin_sha256"])
        if case["kernel"] == "dependency_planner"
        else (hashes["python_source"], hashes["rust_source"])
    )
    return json.dumps(
        [
            record["cpu"]["model"],
            record["platform"],
            record["smoke"],
            record["sample_orders"],
            hashes["harness"],
            hashes["timer"],
            *(record["tools"][name] for name in ("cpython", "clang", "rustc")),
            case["kernel"],
            case["size"],
            case["rounds"],
            case["checksum"],
            inputs,
        ],
        sort_keys=True,
    )


def baselines(paths):
    matches = {}
    for path in paths:
        try:
            report = json.loads(path.read_bytes())
            revision = report["git"]["revision"]
            for case in report["cases"]:
                ns = case["median_ns"]["imre"]
                if ns > 0:
                    matches.setdefault(
                        comparison_key(report, case), (revision[:12], ns)
                    )
        except (OSError, KeyError, TypeError, ValueError):
            continue  # Absent or older format.
    return matches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("current", type=Path)
    parser.add_argument("main", nargs="*", type=Path)
    args = parser.parse_args()
    current = json.loads(args.current.read_bytes())
    previous = baselines(args.main)

    print("## Native performance\n")
    print(
        f"{current['cpu']['model']} · {len(current['sample_orders'])} fresh processes per row and implementation.\n"
    )
    print(
        "Ratios above 1× favor Imre. Positive changes mean Imre took longer than on main. "
        "A dash means no comparable main run. Timings include process startup. "
        "Differences may reflect host noise. For compute-heavy rows, the goals are "
        "CPython / Imre ≥ 10× and Rust / Imre ≥ 0.5×.\n"
    )
    print(
        "| Workload (size, rounds) | Imre median ms [min, max] | CPython / Imre | Rust / Imre | Imre change vs main | Main commit |"
    )
    print("|---|---:|---:|---:|---:|---|")
    for case in current["cases"]:
        ns = case["median_ns"]
        samples = case["samples_ns"]["imre"]
        ref = previous.get(comparison_key(current, case))
        change = f"{ns['imre'] / ref[1] - 1:+.1%} | `{ref[0]}`" if ref else "— | —"
        print(
            f"| `{case['kernel']}` ({case['size']}, {case['rounds']}) "
            f"| {ns['imre'] / 1e6:.2f} [{min(samples) / 1e6:.2f}, {max(samples) / 1e6:.2f}] "
            f"| {ns['cpython'] / ns['imre']:.2f}× | {ns['rust'] / ns['imre']:.2f}× | {change} |"
        )


if __name__ == "__main__":
    main()
