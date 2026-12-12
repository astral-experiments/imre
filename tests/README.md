# Testing native Imre

Use the pinned Rust toolchain, Clang 18 and CPython 3.14.5. Some fixtures check
the precise wording of errors or behavior that changed in Python 3.14.

```sh
cargo test --workspace --locked
cargo build --workspace --release --locked --features imre-compiler/verify-ir
python3 -m pip install tomli==2.4.0

logs=$(mktemp -d)
IMREFLAGS=--no-cache python3 tests/run_suites.py --log-dir "$logs/native" -- \
    --compiler target/release/imre --runtime target/release/libimre_runtime.a --clang clang-18
```

The default suites run accepted programs at O0 and O3 against CPython and check
rejections separately. Every suite writes its own log. To narrow a run, use
`--suites differential classes` before `--` or `--opt-levels 3` after it.
Give each run a new log directory.

When O0 is selected, `tests/differential.py` also builds with
`--plain-native --opt-level 0` to bypass optional Imre optimizations.
It compares the programs in `tests/programs`, runtime errors and selected
specialization and ownership fixtures. Exit status and stdout must match
CPython. All native variants must also agree on stderr, including any
traceback frames. For rejected programs both build modes must reproduce
the `imre check` diagnostic and leave no executable. To test a new
optimization, add its fixture path to `SPECIALIZATIONS` in that suite.

The [Linux workflow](../.github/workflows/ci.yml) also exercises sockets,
linking, the build cache, extension wheels, and application examples. It shows
how to rebuild the runtime and run the same suites with AddressSanitizer or
ThinLTO.

Add every private runtime declaration in `llvm::write_declarations`, even for
optional optimizations. [The ABI check](runtime_abi.py) compares this inventory
with rustc's LLVM definitions in both directions on x86-64 Linux. It checks
scalar signatures and global storage. CI also checks that both release
archives export these symbols. Pointee layouts, ownership, call sites,
target-specific extension attributes and the separate `Python.h` interface
require independent tests.

For a new operation, add a differential fixture to the relevant suite. If it
has no native implementation, test the refusal and its diagnostic. For
compiler-wide admission and incremental behavior, see the
[native-only integration tests](../crates/imre-compiler/tests/native_only.rs).
