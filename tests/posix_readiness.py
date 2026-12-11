"""Check native POSIX fd readiness."""
import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import select
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent / "fixtures/readiness"


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=kw.pop("timeout", 60), **kw)


def require(cmd, **kw):
    result = run(cmd, **kw)
    if result.returncode:
        raise AssertionError(f"{cmd}: {result.returncode}\n{result.stdout}\n{result.stderr}")
    return result.stdout


@contextmanager
def pipe():
    r, w = os.pipe()
    try:
        yield r, w
    finally:
        os.close(r)
        os.close(w)


def probe(cmd, expected_state=None):
    state = require([*cmd, "state"])
    assert state.endswith("state passed\n"), state
    if expected_state is not None:
        assert state == expected_state, (cmd, state, expected_state)
    assert require([*cmd, "bounds"]) == "bounds passed\n"

    def events(fds):
        words = list(map(int, require([*cmd, "poll", "0",
                         *(str(n) for pair in fds.items() for n in pair)],
                         pass_fds=tuple(fds)).splitlines()))
        return dict(zip(words[::2], words[1::2], strict=True))

    with pipe() as (r, w), pipe() as (idle_r, _):
        interests = {idle_r: select.POLLIN, r: select.POLLIN, w: select.POLLOUT}
        assert events(interests) == {w: select.POLLOUT}
        os.set_blocking(w, False)
        while True:
            try:
                os.write(w, bytes(65536))
            except BlockingIOError:
                break
        assert events(interests) == {r: select.POLLIN}
        os.read(r, 65536)
        masks = events(interests)
        assert masks.get(w, 0) & select.POLLOUT and idle_r not in masks, masks
    with pipe() as (r, w):
        for mode in ("fractional", "select"):
            started = time.monotonic()
            assert require([*cmd, "wait", mode, str(r)], pass_fds=(r,), timeout=5) == "timeout\n"
            assert time.monotonic() - started >= 0.035
        for mode in ("none", "omitted", "negative"):
            with subprocess.Popen([*cmd, "wait", mode, str(r)], pass_fds=(r,),
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as child:
                try:
                    try:
                        child.wait(timeout=0.06)
                    except subprocess.TimeoutExpired:
                        pass
                    else:
                        raise AssertionError(f"{mode} returned while pipe was idle")
                    os.write(w, b"x")
                    out, err = child.communicate(timeout=5)
                    assert (child.returncode, out, err) == (0, "awake\n", "")
                    assert os.read(r, 1) == b"x"
                finally:
                    if child.poll() is None:
                        child.kill()
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", required=True, type=Path)
    parser.add_argument("--runtime", required=True, type=Path)
    parser.add_argument("--clang", default="clang")
    parser.add_argument("--opt-levels", type=int, nargs="+", default=[0, 3])
    args = parser.parse_args()
    expected_state = probe([sys.executable, HERE / "operations.py"])

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)

        def build(source, level):
            exe = work / "native"
            require([args.compiler, "build", source, "--no-cache", "--runtime", args.runtime,
                     "--opt-level", str(level), "--clang", args.clang, "-o", exe], timeout=180)
            return exe

        for level in args.opt_levels:
            exe = build(HERE / "operations.py", level)
            probe([exe], expected_state)
            source = HERE / "selector_operations.py"
            assert require([build(source, level)]) == require([sys.executable, source]) == "selector passed\n"
            sockets = HERE / "selector_sockets.py"
            assert require([build(sockets, level)]) == require([sys.executable, sockets]) == "independent socket readiness passed\n"


if __name__ == "__main__":
    main()
