"""Machine-readable report (schema: condor/schema/condor-report.schema.json)."""

from __future__ import annotations

import datetime as _dt
import json

from .. import __version__
from . import gap_sentence, test_ref

SCHEMA_VERSION = 1


def _values(d, vec):
    if vec is None:
        return None
    return {c.id: v for c, v in zip(d.conditions, vec)}


def _pair(d, p):
    if p is None:
        return None
    return {"values": _values(d, p.values), "result": p.result,
            "executed": p.executed, "tests": p.tests}


def decision_json(r) -> dict:
    d = r.decision
    return {
        "id": d.id,
        "file": d.file,
        "line": d.line,
        "col": d.col,
        "end_line": d.end_line,
        "end_col": d.end_col,
        "text": d.text,
        "status": r.status,
        "suppressed_reason": d.suppressed,
        "conditions": [{"id": c.id, "text": c.text, "line": c.line, "col": c.col,
                        "covered": r.covered[c.index],
                        "infeasible": c.index in r.infeasible} for c in d.conditions],
        "min_tests": r.min_tests,
        "tested_vectors": [{"values": _values(d, v), "result": res, "tests": sorted(t)}
                           for v, (res, t) in sorted(d.vectors.items(), key=lambda kv: str(kv[0]))],
        "vectors_known": d.has_vectors,
        "reached_by": sorted(d.reached_tests),
        "gaps": [{"condition": g.condition.id, "condition_text": g.condition.text,
                  "need": _values(d, g.need), "expect": g.expect,
                  "pair_with": _pair(d, g.pair_with), "note": g.note or None,
                  "description": gap_sentence(r, g)} for g in r.gaps],
        "suggested_tests": [{"values": _values(d, s.values), "expect": s.expect, "covers": s.covers}
                            for s in r.suggestions],
        "infeasible": [{"condition": d.conditions[i].id, "reason": why}
                       for i, why in sorted(r.infeasible.items())],
    }


def to_dict(report, include_all: bool = False) -> dict:
    files = []
    for f in report.files:
        decs = [decision_json(r) for r in f.results
                if include_all or r.status in ("partial", "not_reached")]
        if decs or include_all or f.untested or f.uninstantiated:
            files.append({"path": f.path, "untested": f.untested, "totals": f.totals.to_json(),
                          "uninstantiated_templates": [
                              {"name": b.name, "line": b.line, "end_line": b.end_line}
                              for b in f.uninstantiated],
                          "decisions": decs})
    return {
        "schema_version": SCHEMA_VERSION,
        "tool": {"name": "condor", "version": __version__},
        "generated_at": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "backend": report.backend,
        "compiler": report.compiler,
        "source_dir": report.source_dir,
        "threshold": report.threshold,
        "passed": report.passed,
        "totals": report.totals.to_json(),
        "diagnostics": [x.to_json() for x in report.diagnostics],
        "test_cases": {tid: {"test": c.test, "case": c.name,
                             "file": test_ref(report, tid)[1].rsplit(":", 1)[0] if c.file else None,
                             "line": c.line or None}
                       for tid, c in sorted(getattr(report, "test_cases", {}).items())},
        "files": files,
    }


def render(report, include_all: bool = False) -> str:
    return json.dumps(to_dict(report, include_all), indent=2) + "\n"
