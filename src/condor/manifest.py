"""Manifest written by cmake/Condor.cmake."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .diagnostics import CondorError, EXIT_USAGE


@dataclass
class TestEntry:
    name: str
    target: str
    binary: str
    profile_dir: str
    framework: str = "none"      # catch2 | gtest | none
    working_dir: str = ""
    args: list = field(default_factory=list)


@dataclass
class Manifest:
    path: Path
    source_dir: Path
    binary_dir: Path
    condor_dir: Path
    ctest: str
    config: str
    backend: str
    compiler: dict
    supported: bool
    reason: str
    hint: str
    tools: dict
    threshold: float
    # "multi": decisions with 2+ conditions; "all": single conditions too.
    decisions: str
    # Template function finder: source | clang_ast | off.
    templates: str
    exclude: list
    reports: list
    instrumented: list
    objects: list
    tests: list = field(default_factory=list)
    # Absolute files/directories whose decisions are reported (empty: all).
    scopes: list = field(default_factory=list)
    # Absolute C/C++ files owned by instrumented targets: target sources and
    # headers under their include directories. Reported even if no test uses them.
    tracked: list = field(default_factory=list)


def find_manifest(start: Path) -> Path | None:
    for cand in (start / "condor" / "manifest.json", start / "manifest.json"):
        if cand.is_file():
            return cand
    hits = sorted((start / "condor").glob("*/manifest.json")) if (start / "condor").is_dir() else []
    return hits[0] if hits else None


def load_manifest(path: str | Path | None) -> Manifest:
    if path is None:
        p = find_manifest(Path.cwd())
        if p is None:
            raise CondorError(
                "No condor manifest found. Run from the build directory or pass --manifest.",
                EXIT_USAGE,
                hint="Configure with -DCONDOR_ENABLE=ON and call condor_setup() in CMakeLists.txt.")
    else:
        p = Path(path)
    if not p.is_file():
        raise CondorError(f"Manifest not found: {p}", EXIT_USAGE,
                          hint="Re-run CMake configure; the manifest is generated at generate time.")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise CondorError(f"Invalid manifest {p}: {e}", EXIT_USAGE)

    sup = data.get("support", {})
    return Manifest(
        path=p,
        source_dir=Path(data["source_dir"]),
        binary_dir=Path(data["binary_dir"]),
        condor_dir=Path(data["condor_dir"]),
        ctest=data.get("ctest") or "ctest",
        config=data.get("config", ""),
        backend=data.get("backend", ""),
        compiler=data.get("compiler", {}),
        supported=bool(sup.get("supported", False)),
        reason=sup.get("reason", ""),
        hint=sup.get("hint", ""),
        tools=data.get("tools", {}),
        threshold=float(data.get("threshold", 100)),
        decisions=data.get("decisions", "multi"),
        templates=data.get("templates", "source"),
        exclude=list(data.get("exclude", [])),
        reports=list(data.get("reports", ["terminal"])),
        instrumented=list(data.get("instrumented", [])),
        objects=[o for o in data.get("objects", []) if o],
        tests=[TestEntry(**t) for t in data.get("tests", [])],
        scopes=_scopes(data.get("scopes", [])),
        tracked=_tracked(data.get("scopes", []), Path(data["source_dir"]), Path(data["binary_dir"])),
    )


def _scopes(entries) -> list:
    out = []
    for e in entries:
        base = Path(e.get("source_dir") or ".")
        for p in [*e.get("sources", []), *e.get("interface_sources", []), *e.get("include_dirs", [])]:
            p = p.strip()
            if p and "$<" not in p:
                out.append(str(base / p))   # absolute p wins in the join
    return out


CODE_EXTS = {".c", ".cc", ".cpp", ".cxx", ".c++", ".h", ".hh", ".hpp", ".hxx", ".h++",
             ".inl", ".ipp", ".tpp", ".txx"}


def _tracked(entries, source_dir: Path, binary_dir: Path) -> list:
    from . import sources
    out = {}

    def add(p: Path):
        if p.suffix.lower() not in CODE_EXTS or not p.is_file():
            return
        if sources.relative_to(str(p), source_dir) is None:
            return
        if sources.relative_to(str(p), binary_dir) is not None:
            return
        out.setdefault(sources.normalize(p), str(p))

    for e in entries:
        base = Path(e.get("source_dir") or ".")
        for p in [*e.get("sources", []), *e.get("interface_sources", [])]:
            p = p.strip()
            if p and "$<" not in p:
                add(base / p)
        for d in e.get("include_dirs", []):
            d = d.strip()
            if not d or "$<" in d:
                continue
            d = base / d
            # Only the project's own include directories, never the build tree
            # or the whole project (that would pull in tests and tools).
            if (not d.is_dir() or sources.relative_to(str(d), source_dir) in (None, ".")
                    or sources.relative_to(str(d), binary_dir) is not None):
                continue
            for p in sorted(d.rglob("*")):
                add(p)
    return sorted(out.values())
