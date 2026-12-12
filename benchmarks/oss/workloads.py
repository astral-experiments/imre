"""Stage real inputs and declare the complete outputs of each timed job."""

import csv
import re
import shutil
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

import gpu


@dataclass
class Job:
    name: str
    calls: list[list[str]]
    outputs: dict[str, str]
    stdin: Path | None = None
    in_place: tuple[Path, bytes] | None = None


def cmake_keywords(work):
    # The generated CMake.qhp is not checked in. Recreate the keyword
    # section from the command and variable manuals used to build it.
    lines = ['<QtHelpProject version="1.0">', "<filterSection>", "<keywords>"]
    for manual in ("cmake-commands.7.rst", "cmake-variables.7.rst"):
        text = (work / manual).read_text(encoding="utf-8")
        for kind, name in re.findall(r"^   /(command|variable)/([\w-]+)$", text, re.M):
            ref = f"{kind}/{name}.html#{kind}:{name}"
            lines.append(f'    <keyword name="{kind}" ref="{ref}"/>')
    lines.extend(["</keywords>", "</filterSection>", "</QtHelpProject>"])
    return ("\n".join(lines) + "\n").encode()


def transcripts(source, dest):
    # The public TED corpus uses Mac Roman. Approximate TED-LIUM's separated
    # suffixes without modifying the script or claiming to reproduce its STM.
    csv.field_size_limit(2**23)
    with (
        source.open(encoding="mac_roman", newline="") as inp,
        dest.open("w", encoding="utf-8") as out,
    ):
        for talk in csv.DictReader(inp):
            for text in re.split(r"(?<=[.!?])\s+|[\r\n]+", talk["transcript"]):
                text = " ".join(text.replace("’", "'").split())
                if text:
                    text = re.sub(
                        r"(?<=[a-z])('(?:s|t|d|ll|re|ve|m)\b)", r" \1", text, flags=re.I
                    )
                    print(text, file=out)


def prepare(spec, work, cache):
    owner, project, rev, _ = spec["source"].split("/", 3)
    repo = f"{owner}/{project}"
    name = spec["name"]
    if repo in gpu.ARCHIVES:
        calls, outputs = gpu.prepare(repo, rev, work, cache.fetch)
        outputs["stdout"] = sha256(b"").hexdigest()
        yield Job(name, calls, outputs)
        return

    for item in spec.get("input", []):
        path = cache.raw(item["source"], item["sha256"])
        shutil.copyfile(path, work / Path(item["source"]).name)
    outputs = {"stdout": spec.get("stdout", sha256(b"").hexdigest())}
    outputs.update(spec.get("files", {}))
    job = Job(name, [[]], outputs)
    if name == "binaryen":
        job.calls = [["optimize-instructions-mvp.wast"]]
    elif name == "llvm":
        job.calls = [
            [f"--format={fmt}", "lto.exports", fmt] for fmt in ("linux", "mac", "win")
        ]
    elif name == "cmake":
        job.calls = [["."]]
        job.in_place = work / "CMake.qhp", cmake_keywords(work)
    elif name == "espnet":
        job.stdin = work / "transcripts.txt"
        transcripts(work / "transcripts.csv", job.stdin)
    elif name == "vg":
        reads = (work / "sim.fq").read_bytes().splitlines(keepends=True)[1::4]
        (work / "reads.txt").write_bytes(b"".join(reads))
        job.calls = [["-i", "reads.txt", "-q", "I", "-n", "vg"]]
    elif name == "sra-tools":
        job.stdin = work / "sample1.fa.fastq.sam"
        yield job
        # Keep the SAM header once. The larger job exposes per-record costs.
        data = job.stdin.read_bytes()
        records = b"".join(
            line for line in data.splitlines(keepends=True) if not line.startswith(b"@")
        )
        large = work / "repeat.sam"
        with large.open("wb") as stream:
            stream.write(data)
            for _ in range(31):
                stream.write(records)
        job = Job(name + "-32x", [[]], {"stdout": spec["scaled_stdout"]}, large)
    yield job
