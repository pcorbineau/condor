"""LLVM backend: llvm-profdata + llvm-cov export (Clang >= 18)."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from . import DecisionTable, add_uninstantiated, require_tool
from .. import cases as cases_mod, diagnostics as dg, sources, static_decisions
from ..diagnostics import CondorError, EXIT_UNSUPPORTED

BRANCH_KIND = 4
MCDC_BRANCH_KIND = 6


def _run(cmd, what):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError as e:
        raise CondorError(f"{what} failed to start: {e}", EXIT_UNSUPPORTED, dg.TOOL_FAILED)
    return p


def _safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]", "_", name)


def collect(m, diags, attribution: bool = True, used: set | None = None,
            uninstantiated: list | None = None):
    profdata_tool = require_tool(m.tools.get("llvm_profdata", ""), "llvm-profdata")
    cov_tool = require_tool(m.tools.get("llvm_cov", ""), "llvm-cov")

    objects = [o for o in m.objects if Path(o).is_file()]
    for o in m.objects:
        if not Path(o).is_file():
            diags.warning(dg.NO_DATA, f"Binary {o} does not exist (not built?).",
                          hint="Build the project before running condor.", target=o)
    if not objects:
        raise CondorError("No instrumented binaries found.", 2, dg.NO_DATA,
                          hint="Register tests with condor_add_test() and build them.")

    out_dir = m.condor_dir / "profdata"
    out_dir.mkdir(parents=True, exist_ok=True)

    groups: list[tuple[str | None, list[Path]]] = []
    all_raw: list[Path] = []
    by_test = {}
    for c in cases_mod.load(m).values():
        by_test.setdefault(c.test, []).append(c)
    for t in m.tests:
        # Discovered test cases: one group each, named "<test> › <case>".
        units = [(c.id, sorted(Path(c.profile_dir).glob("*.profraw"))) for c in by_test.get(t.name, [])]
        units = [(name, raws) for name, raws in units if raws]
        if units:
            for name, raws in units:
                all_raw += raws
                groups.append((name, raws))
            continue
        raws = sorted(Path(t.profile_dir).glob("*.profraw"))
        if not raws:
            diags.warning(dg.TEST_NO_PROFILE,
                          f"Test '{t.name}' produced no coverage profile.",
                          hint="It may have crashed, not been run, or not be linked with instrumented code.",
                          target=t.name)
            continue
        all_raw += raws
        groups.append((t.name, raws))

    if not all_raw:
        diags.error(dg.NO_DATA, "No coverage profiles found; every decision is reported as not reached.",
                    hint="Run the tests through condor (cmake --build . --target condor).")
    # The merged export gives coverage (pairs may span tests); per-test exports
    # only attribute decisions to tests.
    groups = [(None, all_raw)] + (groups if attribution else [])

    table = DecisionTable(m)
    stats = {"files": 0, "files_with_mcdc": 0, "records": 0}
    for k, (test, raws) in enumerate(groups):
        prof = out_dir / f"{k:04d}-{_safe(test or 'all')[:60]}.profdata"
        if raws:
            p = _run([profdata_tool, "merge", "-sparse", "-o", str(prof), *map(str, raws)], "llvm-profdata")
            if p.returncode != 0:
                diags.error(dg.TOOL_FAILED, f"llvm-profdata merge failed for {test or 'all'}: {p.stderr.strip()}",
                            hint="Make sure llvm-profdata matches the compiler version.")
                continue
        else:
            p = _run([profdata_tool, "merge", "-o", str(prof)], "llvm-profdata")
            if p.returncode != 0 or not prof.is_file():
                # Can't produce empty profile: nothing more to do.
                continue
        cmd = [cov_tool, "export", objects[0], *sum((["-object", o] for o in objects[1:]), []),
               f"-instr-profile={prof}"]
        p = _run(cmd, "llvm-cov")
        if p.returncode != 0:
            diags.error(dg.TOOL_FAILED, f"llvm-cov export failed: {p.stderr.strip()}",
                        hint="Make sure llvm-cov matches the compiler version.")
            continue
        _parse_export(json.loads(p.stdout), table, test, stats if test is None else None,
                      single=m.decisions == "all")

    _add_unreached(table, m.decisions == "all")
    templates = add_uninstantiated(m, table, diags, m.decisions == "all")
    decisions = table.decisions()
    if used is not None:
        used |= table.used
    if uninstantiated is not None:
        uninstantiated += templates
    if objects and not decisions and not diags.has_errors:
        seen = (f"llvm-cov exported {stats['files']} file(s), {stats['files_with_mcdc']} with "
                f"MC/DC records ({stats['records']} record(s))")
        skipped = table.skipped_summary()
        diags.error(dg.NO_MCDC_DATA,
                    f"No MC/DC decision found: {seen}"
                    + (f"; skipped: {skipped}." if skipped else "."),
                    hint="Check that condor_instrument() is applied to the library under test "
                         "and that it has decisions with 2+ conditions (or use DECISIONS all).")
    return decisions


def _parse_export(data, table: DecisionTable, test, stats, single=False):
    """stats is given for the merged export only (test is None)."""
    for unit in data.get("data", []):
        if stats is not None:
            _collect_unreached(unit, table)
        for f in unit.get("files", []):
            records = f.get("mcdc_records")
            if stats is not None:
                stats["files"] += 1
                stats["files_with_mcdc"] += bool(records)
                stats["records"] += len(records or [])
            filename = f.get("filename", "")
            rel = table.rel(filename)
            if rel is None:
                continue
            if stats is not None and any(len(sg) > 3 and sg[3] and sg[2] for sg in f.get("segments", [])):
                table.used.add(sources.normalize(filename))
            records = records or []
            branches = [b for b in f.get("branches", []) if len(b) >= 9]
            for rec in records:
                _add_record(table, filename, rel, rec, branches, test)
            if single:
                _add_single_conditions(table, filename, rel, records, branches, test)


def _collect_unreached(unit, table):
    """Bodies of functions that never ran and that Clang mapped without
    branch regions (uncalled inline functions). Also records every emitted
    function."""
    for fn in unit.get("functions", []):
        names = fn.get("filenames", [])
        for r in fn.get("regions", []):
            if len(r) >= 8 and r[7] == 0 and r[5] < len(names):
                table.add_function(names[r[5]], r[0], r[2])
        if fn.get("count") or fn.get("branches") or fn.get("mcdc_records"):
            continue
        names = fn.get("filenames", [])
        for r in fn.get("regions", []):
            # [line, col, end_line, end_col, count, file_id, expanded_file_id, kind]
            if len(r) < 8 or r[7] != 0 or r[5] >= len(names):
                continue
            filename = names[r[5]]
            rel = table.rel(filename)
            if rel is not None:
                table.unreached.append((filename, rel, tuple(r[0:4])))


def _add_unreached(table, single):
    """Decisions found in the source of unreached bodies, unless the compiler
    reported decisions there (e.g. another instantiation ran)."""
    known = {}
    for d in table.items.values():
        known.setdefault(d.file, []).append((d.line, d.col))
    for filename, rel, (l0, c0, l1, c1) in table.unreached:
        if any((l0, c0) <= p <= (l1, c1) for p in known.get(rel, [])):
            continue
        for span, conds in static_decisions.find(filename, (l0, c0), (l1, c1), single):
            table.get(filename, rel, span, conds, len(conds))


def _add_single_conditions(table, filename, rel, records, branches, test):
    """Plain branches outside every MC/DC record are 1-condition decisions:
    MC/DC then only needs both outcomes, which the branch counts give."""
    spans = [tuple(r[0:4]) for r in records]

    def in_record(b):
        return any((b[0], b[1]) >= (l0, c0) and (b[2], b[3]) <= (l1, c1)
                   for l0, c0, l1, c1 in spans)

    for b in branches:
        # Branches expanded from macros point into the macro, not the source.
        if b[8] != BRANCH_KIND or b[6] != b[7] or in_record(b):
            continue
        span = tuple(b[0:4])
        d = table.get(filename, rel, span, [span], 1)
        if b[4]:
            d.add_vector((True,), True, test)
        if b[5]:
            d.add_vector((False,), False, test)


def _add_record(table, filename, rel, rec, branches, test):
    span = tuple(rec[0:4])
    # LLVM >= 22: [..., covered flags, test vectors]; LLVM 18-21: [..., covered flags].
    if isinstance(rec[-1], list) and rec[-1] and isinstance(rec[-1][0], dict) or (
            isinstance(rec[-1], list) and not rec[-1] and isinstance(rec[-2], list)):
        covered, vectors = rec[-2], rec[-1]
    else:
        covered, vectors = rec[-1], None
    if not isinstance(covered, list):
        return
    n = len(covered)
    (l0, c0, l1, c1) = span

    def inside(b):
        return (b[0], b[1]) >= (l0, c0) and (b[2], b[3]) <= (l1, c1)

    cands = [b for b in branches if inside(b) and b[8] == MCDC_BRANCH_KIND]
    if len(cands) != n:
        cands = [b for b in branches if inside(b)]
    spans = sorted({tuple(b[0:4]) for b in cands})
    d = table.get(filename, rel, span, spans if len(spans) == n else None, n)

    if vectors is None:
        d.has_vectors = False
        if test is None:
            d.backend_covered = [bool(x) for x in covered]
        if any(b[4] or b[5] for b in cands):
            d.executed = True
            if test:
                d.reached_tests.add(test)
        return
    for tv in vectors:
        if not tv.get("executed", True):
            continue
        conds = tv.get("conditions", [])
        vec = tuple(None if c is None else bool(c) for c in conds)
        if len(vec) != n:
            continue
        d.add_vector(vec, bool(tv.get("result")), test)
