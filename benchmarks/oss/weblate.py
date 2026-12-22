"""Build siphashc and extract messages from the two pinned gettext catalogs."""

import ast
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path

STUB = Path(__file__).with_name("siphashc") / "siphashc.pyi"


def build_siphashc(compiler, pin, work, cache):
    candidates = (
        sysconfig.get_path("include"),
        sysconfig.get_path("platinclude"),
        Path(sysconfig.get_config_h_filename()).parent,
        *sysconfig.get_config_vars("INCLUDEPY", "CONFINCLUDEPY"),
    )
    includes = dict.fromkeys(Path(p) for p in candidates if p)
    for header in ("Python.h", "pyconfig.h"):
        if not any((p / header).is_file() for p in includes):
            raise SystemExit(
                f"Missing {header}. Install development headers for {sys.executable}"
            )

    src = work / "extension"
    for name, digest in pin["files"].items():
        path = src / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(cache.raw(pin["source"] + "/" + name, digest), path)

    def run(*command):
        return subprocess.check_output(command, cwd=src, timeout=60)

    cc = ("cc", "-O3", "-fPIC")
    kernel = src / "siphash.o"
    run(*cc, "-c", "siphash/siphash.c", "-o", kernel)

    # Keep the kernel object identical. Only the wrapper sees a different header.
    limited = "-DPy_LIMITED_API=0x030A0000"  # upstream setup.py
    abi = limited
    if sysconfig.get_config_var("Py_GIL_DISABLED"):
        abi = "-DPy_GIL_DISABLED=1"
    headers = [f"-I{p}" for p in includes if p.is_dir()]
    shared = work / ("siphashc" + sysconfig.get_config_var("EXT_SUFFIX"))
    run(*cc, abi, *headers, "-shared", "siphashc.c", kernel, "-o", shared)

    sdk = src / "imre"
    sdk.mkdir()
    (sdk / "Python.h").write_bytes(run(compiler, "extension-header"))
    run(*cc, limited, "-I", sdk, "-c", "siphashc.c", "-o", "wrapper.o")
    run("ar", "rcs", work / "siphashc.imre.a", "wrapper.o", kernel)
    shutil.copyfile(STUB, work / STUB.name)
    return kernel, run("cc", "--version").decode().splitlines()[0]


def messages(catalog):
    """Read active entries in the order they appear, excluding the header."""
    for entry in catalog.strip().split("\n\n"):
        fields = {}
        # Adjacent quoted literals concatenate as they do in gettext.
        for line in entry.replace('\n"', ' "').split("\n"):
            if not line or line.startswith("#"):
                continue
            name, value = line.split(" ", 1)
            fields[name] = ast.literal_eval(value)
        if fields and fields["msgid"]:
            yield fields


# Weblate joins plural forms with two record separators (trans/util.py).
PLURAL_SEPARATOR = "\x1e\x1e"


def hash_inputs(messages, mode):
    for msg in messages:
        source = msg["msgid"]
        if mode == "content":
            if "msgid_plural" in msg:
                source += PLURAL_SEPARATOR + msg["msgid_plural"]
            yield source
            yield msg.get("msgctxt", "")
        elif mode == "target":
            if "msgstr" in msg:
                yield msg["msgstr"]
            else:
                forms = [msg["msgstr[0]"], msg["msgstr[1]"]]
                yield PLURAL_SEPARATOR.join(forms) if any(forms) else ""
        elif mode in ("raw", "msgid"):
            yield source
        else:
            raise ValueError(mode)
