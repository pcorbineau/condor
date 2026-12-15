"""Edge cases, end to end: each project in tests/edge is configured with every
available compiler and the JSON report is checked."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

EDGE = Path(__file__).resolve().parent / "edge"
COMPILERS = ["clang++", "g++"]


def run_project(name, compiler, source=None, defines=()):
    """Configure, build and run condor-check; return the JSON report or None
    when the compiler is missing or has no MC/DC support."""
    if not shutil.which("cmake") or not shutil.which(compiler):
        return None
    tmp = tempfile.mkdtemp()
    build = Path(tmp) / "build"
    gen = ["-G", "Ninja"] if shutil.which("ninja") else []
    c = subprocess.run(["cmake", "-S", str(source or EDGE / name), "-B", str(build), *gen,
                        f"-DCMAKE_CXX_COMPILER={compiler}", "-DCONDOR_ENABLE=ON", *defines],
                       capture_output=True, text=True)
    if c.returncode != 0:
        shutil.rmtree(tmp, ignore_errors=True)
        return None
    subprocess.run(["cmake", "--build", str(build), "--target", "condor-check"],
                   capture_output=True, text=True, env=dict(os.environ, NO_COLOR="1"))
    path = build / "condor" / "report" / "condor-report.json"
    report = json.loads(path.read_text()) if path.is_file() else None
    shutil.rmtree(tmp, ignore_errors=True)
    return report


def files(report):
    return {f["path"]: f["totals"] for f in report["files"]}


class EdgeCases(unittest.TestCase):
    def each_compiler(self, name, defines=()):
        ran = False
        for compiler in COMPILERS:
            report = run_project(name, compiler, defines=defines)
            if report is None:
                continue
            ran = True
            with self.subTest(compiler=compiler):
                yield report
        if not ran:
            self.skipTest("no MC/DC-capable compiler")

    def test_untested_files_show_zero(self):
        """A static library with one tested function: files no test links
        must still be listed, at 0%."""
        for report in self.each_compiler("untested-files"):
            got = files(report)
            self.assertEqual(set(got), {"src/used.cpp", "src/unused1.cpp", "src/unused2.cpp"})
            for path in ("src/unused1.cpp", "src/unused2.cpp"):
                self.assertEqual(got[path]["conditions_covered"], 0)
                self.assertEqual(got[path]["percent"], 0.0)
            # Two decisions on one line must stay separate (GCC reports per line).
            self.assertEqual(got["src/unused2.cpp"]["decisions"], 2)
            self.assertEqual(report["totals"]["conditions"], 9)
            self.assertFalse(report["passed"])

    def test_unused_headers_are_reported(self):
        """Headers of a header-only target that no test runs are listed as
        untested and fail the check; declarations-only headers are not."""
        for report in self.each_compiler("unused-header"):
            got = {f["path"]: f for f in report["files"]}
            untested = {p for p, f in got.items() if f.get("untested")}
            expected = {"include/hdr/unused.hpp"}
            self.assertEqual(untested, expected)
            self.assertNotIn("include/hdr/types.hpp", got)
            self.assertEqual(report["totals"]["files_untested"], len(expected))
            self.assertIn("CONDOR_UNTESTED_FILE", {d["code"] for d in report["diagnostics"]})
            self.assertFalse(report["passed"])
            # Included but never called: reported at 0% (Clang: decisions found
            # in the source; GCC: -fkeep-inline-functions).
            t = got["include/hdr/included_not_called.hpp"]["totals"]
            self.assertEqual((t["decisions"], t["conditions"], t["percent"]), (2, 3, 0.0))
            if report["backend"] == "clang":
                texts = {d["text"]: d["status"] for d in got["include/hdr/included_not_called.hpp"]["decisions"]}
                self.assertEqual(texts, {"v >= lo and v <= hi": "not_reached", "x < 0": "not_reached"})

    def test_header_code_is_tracked(self):
        """Templates, constexpr (runtime calls), inline functions, class
        methods, lambdas and macros defined in headers are measured."""
        for report in self.each_compiler("headers"):
            decisions = {d["text"] for f in report["files"] for d in f["decisions"]}
            for text in ("v >= lo && v <= hi",                   # template, 2 instantiations
                         "a && b",                               # constexpr at runtime
                         "a || b",                               # inline
                         "open || (armed && badge)",             # class method
                         "a > 0 && b > 0"):                      # lambda
                self.assertTrue(any(text in d for d in decisions), f"missing {text!r} in {decisions}")
            # A template that is never instantiated generates no code: its
            # decisions come from the source, not reached.
            [never] = [d for f in report["files"] for d in f["decisions"] if d["text"] == "a > 0 || b > 0"]
            self.assertEqual(never["status"], "not_reached")
            self.assertEqual(report["totals"]["templates_uninstantiated"], 1)
            # Test code is not reported, even though it is instrumented.
            self.assertNotIn("tests/test_mix.cpp", files(report))


    def test_uninstantiated_templates(self):
        """Template functions no test instantiates are listed and their
        decisions reported as not reached, with both template finders."""
        common = {"never_used", "twice", "Box::bad"}
        for mode in ("clang_ast", "source"):
            for report in self.each_compiler("templates", [f"-DTPL_TEMPLATES={mode}"]):
                [f] = report["files"]
                names = {t["name"] for t in f["uninstantiated_templates"]}
                if mode == "clang_ast":     # exact: exact names, generic lambdas
                    expected = common | {"Box::out_of_line", "Box::same", "lambda"}
                else:
                    expected = common | {"out_of_line", "same"}
                self.assertEqual(names, expected)
                self.assertEqual(report["totals"]["templates_uninstantiated"], len(expected))
                self.assertIn("CONDOR_UNINSTANTIATED_TEMPLATE", {d["code"] for d in report["diagnostics"]})
                status = {d["text"]: d["status"] for d in f["decisions"]}
                self.assertEqual(status["a > 0 || b > 0"], "not_reached")
                self.assertEqual(status["v == 0 || v == 1"], "not_reached")
                # condor-ignore-nextline and condor-ignore-begin/end
                for text in ("a && b", "a || !b", "!a && b"):
                    self.assertNotIn(text, status)
                self.assertEqual(report["totals"]["suppressed"], 3)
                self.assertFalse(report["passed"])
        for report in self.each_compiler("templates", ["-DTPL_TEMPLATES=off"]):
            self.assertEqual(report["totals"]["templates_uninstantiated"], 0)

    def test_catch2_cases_are_named(self):
        """Catch2 executables run case by case (Clang): every tested input
        names its test case, with file and line. Needs Catch2 (FetchContent)."""
        example = EDGE.parents[1] / "examples" / "catch2-overheat"
        report = run_project("catch2", "clang++", example)
        if report is None:
            self.skipTest("clang++ with MC/DC or Catch2 not available")
        cases = report["test_cases"]
        self.assertEqual({c["case"]: c["line"] for c in cases.values()},
                         {"alarm when the motor is very hot": 7, "no alarm when the motor is cool": 12})
        self.assertTrue(all(c["file"] == "tests/test_overheat.cpp" for c in cases.values()))
        reached = report["files"][0]["decisions"][0]["reached_by"]
        self.assertEqual(sorted(reached), sorted(cases))

    def test_plain_executable_unchanged(self):
        """Without a test framework, results are per executable, as before."""
        for report in self.each_compiler("untested-files"):
            self.assertEqual(report["test_cases"], {})
            reached = {t for f in report["files"] for d in f["decisions"] for t in d["reached_by"]}
            # GCC has no per-test attribution at all.
            self.assertEqual(reached, {"test_big"} if report["backend"] == "clang" else set())

    def test_single_conditions(self):
        """DECISIONS all (default): 1-condition decisions are measured, so the never-false
        `n % 5 == 0` is a gap even though the && decision is fully covered."""
        for report in self.each_compiler("single-conditions"):
            self.assertEqual(report["totals"]["decisions"], 3)
            self.assertEqual(report["totals"]["conditions"], 4)
            self.assertEqual(report["totals"]["conditions_covered"], 3)
            self.assertFalse(report["passed"])
            [gap] = report["files"][0]["decisions"]
            self.assertEqual((gap["line"], gap["text"]), (10, "n % 5 == 0"))
            self.assertEqual(gap["status"], "partial")
            if report["backend"] == "clang":
                self.assertEqual(gap["gaps"][0]["need"], {"C1": False})

    def test_single_conditions_multi(self):
        """DECISIONS multi: only the && decision is reported."""
        for report in self.each_compiler("single-conditions", ["-DCONDOR_DECISIONS=multi"]):
            self.assertEqual(report["totals"]["conditions"], 2)
            self.assertTrue(report["passed"])


if __name__ == "__main__":
    unittest.main()
