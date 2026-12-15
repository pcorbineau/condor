"""Build the release tarball: only the files needed to use condor.

    python tools/release/make_dist.py 0.1.0 [OUT_DIR]

Writes OUT_DIR/condor-<version>.tar.gz (top folder condor-<version>/) and a
.sha256 file next to it, and checks that <version> matches the code.
"""

import hashlib
import re
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INCLUDE = ["CMakeLists.txt", "cmake", "src/condor", "pyproject.toml", "LICENSE", "README.md", "CHANGELOG.md"]
SKIP = re.compile(r"(__pycache__|\.pyc$)")


def code_version() -> str:
    init = (ROOT / "src" / "condor" / "__init__.py").read_text(encoding="utf-8")
    return re.search(r'__version__ = "([^"]+)"', init).group(1)


def files():
    for entry in INCLUDE:
        path = ROOT / entry
        found = [path] if path.is_file() else sorted(p for p in path.rglob("*") if p.is_file())
        yield from (p for p in found if not SKIP.search(str(p)))


def main(version: str, out_dir: str = "dist") -> Path:
    version = version.lstrip("v")
    if version != code_version():
        sys.exit(f"tag {version} does not match src/condor/__init__.py ({code_version()})")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    tarball = out / f"condor-{version}.tar.gz"
    prefix = f"condor-{version}"
    with tarfile.open(tarball, "w:gz") as tar:
        for path in files():
            info = tar.gettarinfo(str(path), f"{prefix}/{path.relative_to(ROOT).as_posix()}")
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            info.mtime = 0                      # reproducible archive
            with open(path, "rb") as fh:
                tar.addfile(info, fh)
    digest = hashlib.sha256(tarball.read_bytes()).hexdigest()
    (out / f"{tarball.name}.sha256").write_text(f"{digest}  {tarball.name}\n", encoding="utf-8")
    print(f"{tarball} sha256={digest}")
    return tarball


if __name__ == "__main__":
    main(*sys.argv[1:])
