"""Ways to bring condor into a project, end to end."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("cmake") and shutil.which("clang"), "cmake or clang missing")
class FetchContentTest(unittest.TestCase):
    def test_fetchcontent(self):
        """FetchContent_MakeAvailable(condor) makes condor_setup() & co. available.
        FETCHCONTENT_SOURCE_DIR_CONDOR points at this checkout (no download)."""
        with tempfile.TemporaryDirectory() as tmp:
            build = Path(tmp) / "build"
            gen = ["-G", "Ninja"] if shutil.which("ninja") else []
            c = subprocess.run(["cmake", "-S", str(ROOT / "tests" / "integration" / "fetchcontent"),
                                "-B", str(build), *gen, "-DCMAKE_C_COMPILER=clang",
                                "-DCONDOR_ENABLE=ON", f"-DFETCHCONTENT_SOURCE_DIR_CONDOR={ROOT}"],
                               capture_output=True, text=True)
            if c.returncode != 0 and "[condor]" in c.stderr:
                self.skipTest("clang can't produce MC/DC here (missing or too old)")
            self.assertEqual(c.returncode, 0, c.stderr)
            subprocess.run(["cmake", "--build", str(build), "--target", "condor-check"],
                           capture_output=True, text=True, env=dict(os.environ, NO_COLOR="1"))
            report = json.loads((build / "condor" / "report" / "condor-report.json").read_text())
            self.assertEqual([f["path"] for f in report["files"]], ["src/gate.c"])
            self.assertEqual(report["totals"]["conditions"], 2)


if __name__ == "__main__":
    unittest.main()
