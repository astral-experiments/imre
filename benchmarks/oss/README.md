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
The table covers these steps alone. It does not measure a full project build.

Speedup divides CPython's median by Imre's. Payback estimates how many
identical jobs save enough time to cover one uncached compilation. A dash
means the median showed no saving. Each SRA input is considered separately
using the same binary. Compare both sizes before attributing a startup win
to faster processing. The JSON includes raw times, output hashes, toolchain
and harness hashes, and both diagnostic results per survey entry.

## Programs we check without executing

Thirty additional scripts from 23 projects failed both ordinary and
`--reachable-only` checks on [Milestone 7](https://github.com/astral-experiments/imre/commit/1e014278fe56bce90f466d64e71263f2ef18d895).
The survey groups each script by its first blocker then. CI shows the
**current** first diagnostic and location or a pass in each mode. Passing
a check makes a script a candidate for promotion. Add reviewed inputs,
output checks and timing before counting it as supported.

The most promising next changes follow from probes on disposable copies.
The catalog always uses original sources.

- **Text files (6).** Replacing `readlines()` or `writelines()` cleared
  the checks for Binaryen's name stripper, LLVM's symbol exporter and
  CMake's Qt Help generator. The LLDB generator had additional blockers.
- **Type inference (5).** Annotating one empty dictionary cleared the
  GraphAligner GFA converter. The analogous ODGI edit revealed another error.
- **Legacy imports (4).** Removing an unused `__future__.print_function`
  import cleared two Kaldi scripts.
- **String formatting (3).** Replacing numbered fields with an f-string
  cleared systemd's gperf generator. Wireshark needed further changes.

These probes tested compiler acceptance only. Implementing a first blocker
may reveal another one. Prefer a located rejection whenever Imre lacks a
correct native implementation.
