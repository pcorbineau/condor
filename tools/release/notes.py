"""Release notes with the FetchContent snippet for a version.

    python tools/release/notes.py 0.1.0 <sha256> > notes.md
"""

import sys
from pathlib import Path
from string import Template

HERE = Path(__file__).parent


def main(version: str, sha256: str, dist: str = "dist"):
    tarball = Path(dist) / f"condor-{version}.tar.gz"
    size = f"{tarball.stat().st_size // 1024} KB" if tarball.is_file() else "small"
    notes = Template((HERE / "notes.template.md").read_text(encoding="utf-8"))
    print(notes.substitute(version=version, sha256=sha256, size=size))


if __name__ == "__main__":
    main(*sys.argv[1:])
