# <img src="docs/assets/imre-mark.svg" width="24" height="24" alt=""> Imre

Imre is an experimental ahead-of-time compiler for Python. It turns a
`.py` file into a native executable that runs without Python or Imre installed.

Imre supports a small subset of Python and its standard library. If you use
an unsupported feature, the compiler points you to the line that needs to
change. It never falls back to an interpreter.

> [!WARNING]
> GPT-6 Astra wrote the original code, pull request summaries, and documentation
> in [Codex](https://openai.com/codex/). This README includes human edits.
> Future development and maintenance aren't guaranteed. Use at your own risk.

## Installation

```sh
curl --proto '=https' --tlsv1.2 -LsSf https://labs.astral.sh/imre/install.sh | sh
```

- **Linux** (x86-64 or ARM64) requires glibc 2.39 or newer. Imre bundles
  Clang 18 and LLD 18 in `imre-toolchain/`.
- **macOS** (Apple Silicon) requires the Xcode Command Line Tools
  (`xcode-select --install`).

Upgrading from 0.1.x? See the [migration guide](docs/native-only.md).

## Try it

Here's a small tool that prints the five most common lines in its input.
Save it as `top5.py`.

```python
import sys
from collections import Counter

counts = Counter(line.strip() for line in sys.stdin)
for line, count in counts.most_common(5):
    print(count, line)
```

`imre run` compiles and runs it in one step.

```console
$ printf 'Ada\nGrace\nAda\n' | imre run top5.py --quiet
2 Ada
1 Grace
```

Use `imre build` to keep the executable. Try it in a Git checkout to see
which authors made the most commits.

```sh
imre build top5.py
git log --format=%aN | ./top5
```

## Will it compile my code?

Run `imre check main.py` to find out. It checks your script and its imports
without building an executable. Add `--watch` to recheck as you edit.

`top5.py` works without type annotations. Since `line.strip()` returns a
string, Imre can infer that `counts` maps strings to integers. If you
provide annotations, Imre enforces them.

The input can change on every run, but the operations have to be known
ahead of time. That's why Imre can compile `top5.py` and rejects `exec(input())`.

Of [100 open-source scripts we tested](benchmarks/oss/README.md#independent-compilation-sample),
Imre 0.2.0 compiled 25 without changes, including
[Bazel's lockfile merger](https://github.com/bazelbuild/bazel/blob/241f456ccc8c3114e1459b4e915d8a2573e27221/scripts/merge_dist_lockfile.py).
All 25 produced the expected output.

Support varies by function, even within a module. See the
[Python subset](docs/subset.md) and [standard library tests](benchmarks/stdlib/README.md).

## How fast is it?

The goal is Rust-like speed for ordinary Python. Here's how two unchanged
Python scripts fared against equivalent Rust programs.

| Task | CPython 3.14.5 | Imre | Rust |
| --- | ---: | ---: | ---: |
| Merge 151,740 pairs of tables | 280 ms | 88 ms | 53 ms |
| Compare 198,744 pairs of substrings | 365 ms | 49 ms | 12 ms |

Times are medians of six runs on one AMD EPYC core, including startup and I/O.
Compiling the table merger took an extra 225 ms. On that input, CPython was
faster for a single run. By the second run, Imre had made up the difference.

[Benchmark details](benchmarks/oss/README.md#unannotated-constructors) ·
[All benchmarks](benchmarks/README.md)

## Building from source

Install the [pinned Rust toolchain](rust-toolchain.toml) and Clang, then
build the compiler and runtime together from the repository root.

```sh
cargo build --workspace --release --locked
export PATH="$PWD/target/release:$PATH"
imre --version
```

<details>
<summary>Changing the compiler defaults</summary>

Set these variables at build time in the environment or Cargo's `[env]` section.

- `IMRE_DEFAULT_NATIVE_OPT_LEVEL` sets the default optimization level
  (`0`, `1`, `2`, or `3`). The default is `3`, including in isolated mode (`-I`).
- On Linux, `IMRE_DEFAULT_TOOL_PATH` sets the search path for Clang and its
  linker when you run Imre without a `PATH`. Use a colon-separated list of
  absolute directories. The default is `/bin:/usr/bin`. An explicit `PATH`
  takes precedence. This setting only affects compiler subprocesses.

</details>

Run `cargo test --workspace --locked` for the Rust tests.

[Test guide](tests/README.md) · [Compiler design](docs/design.md) ·
[Native extensions](docs/extensions.md)

## License

You can use Imre under either the [Apache 2.0](LICENSE-APACHE) or
[MIT](LICENSE-MIT) license.

Code adapted from CPython retains the
[Python Software Foundation License](crates/imre-runtime/native/PSF-LICENSE).
Vendored example code retains its original license. The Base45 codec uses
[BSD-2-Clause](examples/base45_codec/upstream/LICENSE), and the Luhn checksum
library uses its [upstream license](examples/luhn_checksum/upstream/LICENSE).

Unless you explicitly state otherwise, any contribution intentionally submitted for inclusion in Imre
by you, as defined in the Apache-2.0 license, shall be dually licensed as above, without any
additional terms or conditions.
