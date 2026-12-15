"""Running the test suite with fresh coverage data."""

from __future__ import annotations

import shutil
import subprocess
import sys

from . import diagnostics as dg
from .backends import gcc


def clean(m):
    for sub in ("profiles", "profdata"):
        shutil.rmtree(m.condor_dir / sub, ignore_errors=True)
    if m.backend == "gcc":
        gcc.clean(m)


def run_tests(m, diags, verbose: bool = False) -> int:
    clean(m)
    cmd = [m.ctest, "--test-dir", str(m.binary_dir), "-L", "condor", "--output-on-failure"]
    if m.config:
        cmd += ["-C", m.config]
    print(f"[condor] running tests: {' '.join(cmd)}", file=sys.stderr)
    try:
        p = subprocess.run(cmd, capture_output=not verbose, text=True,
                           encoding="utf-8", errors="replace")
    except OSError as e:
        diags.error(dg.TESTS_FAILED, f"Could not run ctest: {e}")
        return 1
    if p.returncode != 0:
        if not verbose and p.stdout:
            sys.stderr.write(p.stdout)
        diags.error(dg.TESTS_FAILED, "Some tests failed; coverage was still computed from what ran.",
                    hint="Fix failing tests first: MC/DC only counts if the tests pass.")
    if not m.tests:
        diags.warning(dg.NO_DATA, "No tests registered with condor_add_test().")
    return p.returncode
