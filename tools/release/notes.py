"""Release notes with the FetchContent snippet for a version.

    python tools/release/notes.py 0.1.0 <sha256> > notes.md
"""

import sys
from pathlib import Path
from string import Template

HERE = Path(__file__).parent
CHANGELOG = HERE.parent.parent / "CHANGELOG.md"


def changes(version: str) -> str:
    """The CHANGELOG.md section of a version, without its heading."""
    lines, keep = [], False
    for line in CHANGELOG.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            keep = line[3:].strip() == version
            continue
        if keep:
            lines.append(line)
    if not lines:
        sys.exit(f"CHANGELOG.md has no section for {version}")
    return "\n".join(lines).strip()


def main(version: str, sha256: str, dist: str = "dist"):
    tarball = Path(dist) / f"condor-{version}.tar.gz"
    size = f"{tarball.stat().st_size // 1024} KB" if tarball.is_file() else "small"
    notes = Template((HERE / "notes.template.md").read_text(encoding="utf-8"))
    print(notes.substitute(changes=changes(version), version=version, sha256=sha256, size=size))


if __name__ == "__main__":
    main(*sys.argv[1:])
