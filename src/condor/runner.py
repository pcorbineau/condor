"""Running the test suite with fresh coverage data."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys

from . import cases, diagnostics as dg
from .backends import gcc


def clean(m):
    for sub in ("profiles", "profdata"):
        shutil.rmtree(m.condor_dir / sub, ignore_errors=True)
    if m.backend == "gcc":
        gcc.clean(m)


def _ctest_regex(names) -> str:
    return "^(" + "|".join(re.sub(r"([][^$.*+?(){}|\\])", r"\\\1", n) for n in names) + ")$"


def run_tests(m, diags, verbose: bool = False) -> int:
    clean(m)
    if not m.tests:
        diags.warning(dg.NO_DATA, "No tests registered with condor_add_test().")
        return 0

    # Catch2/GoogleTest cases run one by one when they can be listed (Clang);
    # every other test runs through ctest as a whole executable.
    by_case = [t for t in m.tests if m.backend == "clang" and t.framework in ("catch2", "gtest")]
    found = cases.discover(by_case, diags)
    whole = [t.name for t in m.tests if t.name not in found]

    rc = 0
    if whole:
        cmd = [m.ctest, "--test-dir", str(m.binary_dir), "-R", _ctest_regex(whole),
               "--output-on-failure"]
        if m.config:
            cmd += ["-C", m.config]
        print(f"[condor] running tests: {' '.join(cmd)}", file=sys.stderr)
        try:
            p = subprocess.run(cmd, capture_output=not verbose, text=True,
                               encoding="utf-8", errors="replace")
        except OSError as e:
            diags.error(dg.TESTS_FAILED, f"Could not run ctest: {e}")
            return 1
        rc = p.returncode
        if rc != 0:
            if not verbose and p.stdout:
                sys.stderr.write(p.stdout)
            diags.error(dg.TESTS_FAILED, "Some tests failed; coverage was still computed from what ran.",
                        hint="Fix failing tests first: MC/DC only counts if the tests pass.")
    if found:
        count = sum(len(v) for v in found.values())
        print(f"[condor] running {count} test case(s) one by one", file=sys.stderr)
        cases.run(m, [t for t in by_case if t.name in found], found, diags, verbose)
    else:
        cases.index_path(m).unlink(missing_ok=True)
    return rc
