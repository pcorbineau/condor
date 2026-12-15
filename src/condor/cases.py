"""Run Catch2 / GoogleTest executables one test case at a time.

Each case gets its own coverage profile directory, so every tested input can
be traced to the test case (name, file, line) that produced it. The list of
cases is saved to <condor_dir>/cases.json for later --no-run reports.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from pathlib import Path

from . import diagnostics as dg

SEPARATOR = " › "


@dataclass
class Case:
    test: str           # ctest test name
    name: str           # test case name
    file: str
    line: int
    profile_dir: str

    @property
    def id(self) -> str:
        return f"{self.test}{SEPARATOR}{self.name}"


def index_path(m) -> Path:
    return m.condor_dir / "cases.json"


def load(m) -> dict:
    """{case id: Case} from the last run."""
    p = index_path(m)
    if not p.is_file():
        return {}
    return {c["test"] + SEPARATOR + c["name"]: Case(**c)
            for c in json.loads(p.read_text(encoding="utf-8"))}


def _run(cmd, cwd, env=None):
    return subprocess.run(cmd, cwd=cwd or None, env=env, capture_output=True,
                          text=True, encoding="utf-8", errors="replace")


def _list_catch2(t) -> list[tuple[str, str, int]]:
    p = _run([t.binary, *t.args, "--list-tests", "--reporter", "xml"], t.working_dir)
    root = ET.fromstring(p.stdout[p.stdout.find("<"):])
    out = []
    for tc in root.iter("TestCase"):
        src = tc.find("SourceInfo")
        out.append((tc.findtext("Name", ""),
                    src.findtext("File", "") if src is not None else "",
                    int(src.findtext("Line", "0")) if src is not None else 0))
    return out


def _list_gtest(t) -> list[tuple[str, str, int]]:
    with tempfile.TemporaryDirectory() as tmp:
        out_file = Path(tmp) / "list.json"
        _run([t.binary, *t.args, "--gtest_list_tests", f"--gtest_output=json:{out_file}"],
             t.working_dir)
        data = json.loads(out_file.read_text(encoding="utf-8"))
    return [(f"{suite['name']}.{case['name']}", case.get("file", ""), int(case.get("line", 0)))
            for suite in data.get("testsuites", []) for case in suite.get("testsuite", [])]


def _catch2_spec(name: str) -> str:
    # Catch2 test specs give a meaning to these characters; escape them.
    return re.sub(r'([\\,\[\]"*~])', r"\\\1", name)


def _case_command(t, name: str) -> list[str]:
    if t.framework == "catch2":
        return [t.binary, *t.args, _catch2_spec(name)]
    return [t.binary, *t.args, f"--gtest_filter={name}"]


def discover(tests, diags) -> dict:
    """{test name: [(case, file, line), ...]} for tests whose cases could be
    listed. Others are left out and run as whole executables, as before."""
    found = {}
    for t in tests:
        try:
            listed = _list_catch2(t) if t.framework == "catch2" else _list_gtest(t)
        except (OSError, ET.ParseError, json.JSONDecodeError, ValueError, KeyError):
            listed = []
        if listed:
            found[t.name] = listed
        else:
            diags.info(dg.NO_TEST_CASES,
                       f"Could not list the {t.framework} test cases of '{t.name}'; "
                       "it is reported as a whole executable.",
                       hint="Results are still correct; only per-test-case details are missing.",
                       target=t.name)
    return found


def run(m, tests, found, diags, verbose: bool = False) -> dict:
    """Run every discovered case; return {case id: Case}."""
    cases, failed = [], []
    for t in tests:
        for k, (name, file, line) in enumerate(found.get(t.name, [])):
            pdir = Path(t.profile_dir) / "cases" / str(k)
            pdir.mkdir(parents=True, exist_ok=True)
            env = dict(os.environ, LLVM_PROFILE_FILE=str(pdir / "%p-%m.profraw"))
            p = _run(_case_command(t, name), t.working_dir, env)
            if verbose or p.returncode != 0:
                print(p.stdout, end="")
            if p.returncode != 0:
                failed.append(f"{t.name}{SEPARATOR}{name}")
            cases.append(Case(t.name, name, file, line, str(pdir)))
    if failed:
        diags.error(dg.TESTS_FAILED, "Failing test cases: " + ", ".join(failed),
                    hint="Fix failing tests first: MC/DC only counts if the tests pass.")
    index_path(m).parent.mkdir(parents=True, exist_ok=True)
    index_path(m).write_text(json.dumps([asdict(c) for c in cases], indent=1), encoding="utf-8")
    return {c.id: c for c in cases}
