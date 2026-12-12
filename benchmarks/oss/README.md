# Upstream Python programs

Milestone 8 tests Imre on unchanged tools from open-source projects. The
[workload catalog](workloads.toml) and [compilation survey](survey.toml) pin
each script by Git commit and SHA-256. Selection favored useful, standalone
programs with standard library imports. The counts measure progress on this
collection and say little about Python projects in general.

## Run on Linux

```sh
cargo build --workspace --release --locked
python3.14 benchmarks/oss/run.py --output benchmarks/local/oss.json
python3.14 benchmarks/oss/run.py --offline --survey-only --output benchmarks/local/checks.json
python3.14 benchmarks/oss/run.py --workload sra-tools --output benchmarks/local/sra.json
```

Use a new output path each time. The first full run needs curl and GitHub access
(about 115 MiB). The runner caches and verifies the downloads, including both
GPU source archives, in `benchmarks/local/oss`. Use `--cache DIR` to share
the files between revisions. A changed checksum stops the run, even offline.
Review sources and build rules before updating any pin or expected result.
Only the workload catalog is executed. Each script runs in a temporary
directory and receives a minimal environment. This is **not a sandbox**.

[CI](../../.github/workflows/ci.yml) publishes a job summary and the
`upstream-python` artifact. Incorrect outputs, compiler crashes,
unlocated rejections and failed builds of supported programs fail the job.
Timing is advisory. To reproduce an individual result, use the recorded
revision and toolchain, and check the input pins and CPU.

## Programs we run

| Program | Input and expected output |
|---|---|
| llama.cpp OpenCL embedding | 297 kernels in CMake order, including Adreno. Compare each generated header with an independent C++ raw string encoding. OpenCL is optional. |
| HarfBuzz shader embedding | 16 inputs in Meson order. Compare the headers and copies with those committed upstream. |
| BEDTools genome coverage test | The upstream generator writes a million SAM records to a file. |
| ESPnet transcript cleanup | Prepare a proxy for TED-LIUM from 2,542 public TED transcripts. Split suffixes and sentence boundaries into 265,628 lines without timing metadata. |
| vg FASTQ generation | Extract the 20,000 sequence lines from vg's simulated FASTQ fixture and format them with names and quality scores. |
| systemd ACPI registry update | Process the two vendor CSV files from the systemd tree. |
| NCBI SRA Tools quality counter | Read 10,126 alignments from vg's SAM fixture. Repeat the body 32 times with a single header for a second measurement. |
| Binaryen name stripper | Process the 18,543-line WebAssembly text fixture for the MVP instruction optimizer, including its CHECK comments. |
| LLVM symbol exporter | Format the 79 symbols in `lto.exports` for Linux, macOS and Windows. Run one process per format and verify all three files. |
| CMake Qt Help generator | Rewrite `CMake.qhp` in place. The input is a proxy for the generated Qt Help project, with 893 keyword entries from CMake's command and variable manuals. Restore it before each run and verify the complete rewritten file. |

Both CPython and Imre must exit successfully with empty stderr and reproduce
every expected digest, including stdout, even in warmup. The non-GPU digests
come from CPython 3.14.5. Data preparation and hashing are outside the timer.
No Python files are rewritten. The compiler checks the entire script and
produces a standalone native executable at O3.

## Reading the timings

Each job uses one warmup per implementation and six measured pairs on a
pinned CPU. The order alternates. Wall time includes process startup, file
I/O and shutdown. The GPU jobs launch a **fresh process for each header**
in sequence. A parallel or incremental build can save much less elapsed time.
The LLVM job exercises all three formats in sequence. A typical LLVM build
uses only its target platform's format. The table covers these steps alone.
It does not measure a full project build.

Speedup divides CPython's median by Imre's. Payback estimates how many
identical jobs save enough time to cover one uncached compilation. A dash
means the median showed no saving. Each SRA input is considered separately
using the same binary. Compare both sizes before attributing a startup win
to faster processing. The JSON includes raw times, output hashes, toolchain
and harness hashes, and both diagnostic results per survey entry.

## Compilation survey

Thirty scripts from 23 projects failed both ordinary and
`--reachable-only` checks on [Milestone 7](https://github.com/astral-experiments/imre/commit/1e014278fe56bce90f466d64e71263f2ef18d895).
The survey retains the original group and source pin of every script.
CI shows the **current** first diagnostic and location or a pass in each
mode. The survey itself only checks compilation. To promote an entry,
set its `workload` name in `survey.toml` and add the corresponding job
in `workloads.toml` with reviewed inputs and output checks. The runner
reuses the original source pin for the timed job.

Probes on disposable copies during Milestone 8 identified these
opportunities. Counts refer to the original survey groups.

- **Text files (6).** Binaryen, LLVM and CMake now run unchanged with
  native `readlines()` and `writelines()` support. The LLDB generator
  had additional blockers.
- **Type inference (5).** Annotating one empty dictionary cleared the
  GraphAligner GFA converter. The analogous ODGI edit revealed another error.
- **Legacy imports (4).** Removing an unused `__future__.print_function`
  import cleared two Kaldi scripts.
- **String formatting (3).** Replacing numbered fields with an f-string
  cleared systemd's gperf generator. Wireshark needed further changes.

These probes tested compiler acceptance only. Implementing a first blocker
may reveal another one. Prefer a located rejection whenever Imre lacks a
correct native implementation.
