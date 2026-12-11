# Native kernels

These probes track the cost of common operations in Imre. CPython runs the
same [Python source](workload.py) that Imre compiles. The [Rust program](workload.rs)
uses the standard library. There are no Python package dependencies.

From the repository root on Linux, build the compiler and runtime and run the
suite with the reference CPython interpreter.

```sh
cargo build --workspace --release --locked
python3.14 benchmarks/kernels/run.py --smoke --output benchmarks/local/smoke.json
python3.14 benchmarks/kernels/run.py --output benchmarks/local/kernels.json
```

Use a new output path per run. Override `--compiler`, `--runtime` or `--clang`
to select another build. Defaults are `target/release/imre`,
`target/release/libimre_runtime.a` and `clang-18`. The runner builds once with
Imre O3 and `rustc -O` from the active toolchain.

## Baseline

[Linux CI](../../.github/workflows/ci.yml) runs the full suite on each PR and
push to main. Download the `native-kernels` artifact from the run to inspect
`kernels.json`. Compare each kernel and input size against a main run on the
same CPU model. Check tool versions, workload hashes, sample spread and the
startup control before attributing a difference to a code change.

## Reading the results

Each sample measures a **fresh process**, including startup, input construction,
the loop, printing the checksum and shutdown. Compilation is excluded.
Compare with `startup` to see when startup and host noise dominate. Smoke
inputs only check correctness. No timings are pass/fail thresholds.

The runner pins itself and its children to the first permitted CPU, or one
chosen with `--cpu`. For each case it warms up all three programs once, then
measures all six execution orders. Each program runs twice in each position.
Use `--samples 12` for two cycles. Checksums must match CPython on every run
and agree across equivalent spellings of each Unicode scan.
JSON includes raw wall times in nanoseconds, medians, order, tool versions,
CPU, revision, dirty status, and source and build hashes. Check the sample
spread before interpreting small differences.

| Kernel | Full workload and comparison |
| --- | --- |
| `startup` | Parse arguments and print zero. |
| `long_keys` | Update eight distinct strings with a common prefix. Width doubles from 512 to 2,048 bytes as passes double from 65,536 to 262,144. Each pass updates every key. |
| `frequency` | Count 4,096 short strings over 512 passes. Equal words appear in separate allocations. |
| `churn` | Populate 4 or 32,768 integer keys, delete down to four, then replace the oldest survivor with a fresh key 65,536 times. Both cases include setup and produce the same checksum. |
| `indexed`, `indexed_len`, `iterated` | Sum code points over 64 scans of 65,536 characters spanning one to four UTF-8 bytes. Python uses `range(size)`, `range(len(text))` or direct iteration. Rust builds a `Vec<char>` once for both indexed cases and uses `.chars()` for iteration. |
| `count_indexed`, `count_iterated` | Count `"x"` in a repeating `"xé漢🙂"` pattern with the same scan size. Python compares `text[i]` or the current character. Both use the same Rust reference, which filters `.chars()`. |
| `masked` | Advance a 32-bit linear congruential generator 4,194,304 times. The Python mask corresponds to Rust wrapping arithmetic. |

In `long_keys`, Python reuses the exact string objects stored in the dictionary.
This rewards cached hashes and identity checks. Rust borrows the original
strings as `&str` and updates each count with one `HashMap::get_mut`. Its standard
hasher reads the key bytes on each probe, so doubling both dimensions
quadruples the bytes it hashes. `frequency` uses Rust's entry API and exercises
equality between different objects. These comparisons depend on the key
representation and hash strategy. Use the [application suite](../applications/README.md)
to assess performance across larger programs.
