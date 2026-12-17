"""End-to-end: configure examples/demo with each available compiler and
run condor through CMake. Skipped when a compiler is missing."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples" / "demo"


def _configure(build, compiler, source=DEMO, lang="C"):
    gen = ["-G", "Ninja"] if shutil.which("ninja") else []
    return subprocess.run(["cmake", "-S", str(source), "-B", str(build), *gen,
                           f"-DCMAKE_{lang}_COMPILER={compiler}", "-DCONDOR_ENABLE=ON"],
                          capture_output=True, text=True)


@unittest.skipUnless(shutil.which("cmake"), "cmake not installed")
class DemoTest(unittest.TestCase):
    def _run_demo(self, compiler):
        if not shutil.which(compiler):
            self.skipTest(f"{compiler} not installed")
        with tempfile.TemporaryDirectory() as tmp:
            build = Path(tmp) / "build"
            c = _configure(build, compiler)
            if c.returncode != 0:
                self.skipTest(f"{compiler} has no MC/DC support here:\n{c.stderr}")
            env = dict(os.environ, NO_COLOR="1")
            p = subprocess.run(["cmake", "--build", str(build), "--target", "condor-check"],
                               capture_output=True, text=True, env=env)
            self.assertNotEqual(p.returncode, 0, "demo is deliberately incomplete")
            self.assertIn("+ C", p.stdout)
            report = json.loads((build / "condor" / "report" / "condor-report.json").read_text())
            self.assertFalse(report["passed"])
            self.assertEqual(report["totals"]["conditions"], 8)
            comp = report["compiler"]
            self.assertTrue(comp["version"])
            self.assertTrue(comp["compile_flags"])
            self.assertIsInstance(comp["link_flags"], list)
            return report

    def test_clang(self):
        report = self._run_demo("clang")
        dec = report["files"][0]["decisions"][0]
        self.assertTrue(dec["vectors_known"])
        self.assertEqual(dec["reached_by"], ["test_access"])

    def test_header_only(self):
        if not shutil.which("clang++"):
            self.skipTest("clang++ not installed")
        with tempfile.TemporaryDirectory() as tmp:
            build = Path(tmp) / "build"
            c = _configure(build, "clang++", ROOT / "examples" / "header-only", "CXX")
            if c.returncode != 0:
                self.skipTest(c.stderr)
            subprocess.run(["cmake", "--build", str(build), "--target", "condor-check"],
                           capture_output=True, text=True)
            report = json.loads((build / "condor" / "report" / "condor-report.json").read_text())
            # Only the library header is reported, not the test's own decision.
            self.assertEqual([f["path"] for f in report["files"]], ["include/ringbuf.hpp"])

    def test_gcc(self):
        report = self._run_demo("gcc")
        self.assertFalse(report["files"][0]["decisions"][0]["vectors_known"])


if __name__ == "__main__":
    unittest.main()
