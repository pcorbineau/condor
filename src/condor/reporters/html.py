"""Static HTML report (no JavaScript, works offline).

Markup lives in assets/templates/*.html (string.Template syntax) and the
stylesheet in assets/report.css, which is copied next to index.html.
"""

from __future__ import annotations

import html
import re
from functools import lru_cache
from importlib import resources
from pathlib import Path
from string import Template

from .. import sources
from . import cond_label, gap_sentence, outcome_str, val

CSS_NAME = "report.css"
e = html.escape


def _asset(*parts) -> str:
    return resources.files(__package__).joinpath("assets", *parts).read_text(encoding="utf-8")


@lru_cache(maxsize=None)
def _template(name: str) -> Template:
    return Template(_asset("templates", f"{name}.html").rstrip("\n"))


def _t(name: str, **values) -> str:
    return _template(name).substitute(**values)


def _file_page_name(path: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", path) + ".html"


def _bar(pct):
    return _t("bar", width=f"{pct:.1f}")


def _items(texts):
    return "".join(_t("list_item", text=e(x)) for x in texts)


def _diags(report):
    return "".join(
        _t("diagnostic", level=d.level, code=e(d.code), message=e(d.message),
           hint=_t("diagnostic_hint", hint=e(d.hint)) if d.hint else "")
        for d in report.diagnostics)


def _vectors(r):
    d = r.decision
    if not d.has_vectors:
        return ""
    header = "".join(_t("vector_header_cell", label=e(cond_label(c, 16))) for c in d.conditions)
    rows = []
    for k, (vec, (res, tests)) in enumerate(sorted(d.vectors.items(), key=lambda kv: str(kv[0])), 1):
        cells = "".join(_t("vector_cell", value=val(x)) for x in vec)
        rows.append(_t("vector_row", index=k, cells=cells, result=outcome_str(res),
                       tests=e(", ".join(sorted(tests)))))
    return _t("vectors", count=len(d.vectors), min_tests=r.min_tests, header=header,
              rows="".join(rows) or _t("vectors_empty"))


def _decision_block(r):
    d = r.decision
    return _t(
        "decision",
        open=" open" if r.status in ("partial", "not_reached") else "",
        status=r.status,
        status_label=r.status.replace("_", " "),
        text=e(d.text),
        covered=r.covered_count,
        measurable=r.measurable,
        suppressed=(_t("suppressed", reason=e(d.suppressed or "no reason given"))
                    if d.suppressed is not None else ""),
        vectors=_vectors(r),
        reached=(_t("reached", tests=e(", ".join(sorted(d.reached_tests))))
                 if d.reached_tests else ""),
        gaps=_t("gaps", items=_items(gap_sentence(r, g) for g in r.gaps)) if r.gaps else "",
        infeasible=(_t("infeasible", items=_items(
            f"{d.conditions[i].id} infeasible: {w}" for i, w in sorted(r.infeasible.items())))
            if r.infeasible else ""),
    )


def _highlight(line_text: str, conds, r):
    raw = line_text.encode("utf-8")
    pieces, pos = [], 0
    for c in sorted(conds, key=lambda c: c.col):
        s = c.col - 1
        end = s + len(c.text.encode("utf-8")) if c.text != c.id else s
        if s < pos or end > len(raw):
            continue
        cls = "c-inf" if c.index in r.infeasible else ("c-ok" if r.covered[c.index] else "c-miss")
        pieces.append(e(raw[pos:s].decode("utf-8", "replace")))
        pieces.append(_t("condition_span", cls=cls, id=c.id,
                         text=e(raw[s:end].decode("utf-8", "replace"))))
        pos = end
    pieces.append(e(raw[pos:].decode("utf-8", "replace")))
    return "".join(pieces)


def _file_page(f):
    by_end, conds_by_line, status_by_line = {}, {}, {}
    for r in f.results:
        d = r.decision
        by_end.setdefault(d.end_line, []).append(r)
        for ln in range(d.line, d.end_line + 1):
            if status_by_line.get(ln) in (None, "covered"):
                status_by_line[ln] = r.status
        for c in d.conditions:
            if c.line and c.text != c.id and c.text == sources.span_text(
                    d.abs_path, c.line, c.col, c.line, c.col + len(c.text.encode("utf-8"))):
                conds_by_line.setdefault(c.line, []).append((c, r))
    n = sources.line_count(f.abs_path)
    lines = [] if n else [_t("no_source")]
    for ln in range(1, n + 1):
        text = sources.get_line(f.abs_path, ln)
        items = conds_by_line.get(ln, [])
        if items:
            r0 = items[0][1]
            code = _highlight(text, [c for c, r in items if r is r0], r0)
        else:
            code = e(text)
        lines.append(_t("source_line", cls=status_by_line.get(ln, ""), ln=ln, code=code))
        lines += [_decision_block(r) for r in by_end.get(ln, [])]
    t = f.totals
    body = _t("file", path=e(f.path), conditions=f"{t.conditions_covered}/{t.conditions}",
              percent=f"{t.percent:.2f}", decisions=f"{t.decisions_covered}/{t.decisions}",
              lines="\n".join(lines))
    return _t("page", title=e(f"condor - {f.path}"), css_href=f"../{CSS_NAME}", body=body)


def write(report, out_dir: Path) -> Path:
    out_dir = Path(out_dir)
    (out_dir / "files").mkdir(parents=True, exist_ok=True)
    (out_dir / CSS_NAME).write_text(_asset(CSS_NAME), encoding="utf-8")
    rows = []
    for f in report.files:
        name = _file_page_name(f.path)
        (out_dir / "files" / name).write_text(_file_page(f), encoding="utf-8")
        t = f.totals
        rows.append(_t("index_row", href=name, path=e(f.path),
                       decisions=f"{t.decisions_covered}/{t.decisions}",
                       conditions=f"{t.conditions_covered}/{t.conditions}",
                       bar=_bar(t.percent), percent=f"{t.percent:.2f}"))
    t = report.totals
    verdict = _t("verdict_pass" if report.passed else "verdict_fail",
                 percent=f"{t.percent:.2f}", threshold=f"{report.threshold:g}")
    comp = report.compiler or {}
    body = _t("index", compiler=e(f"{comp.get('id', '')} {comp.get('version', '')}".strip()),
              verdict=verdict, diagnostics=_diags(report), rows="\n".join(rows),
              decisions=f"{t.decisions_covered}/{t.decisions}",
              conditions=f"{t.conditions_covered}/{t.conditions}",
              bar=_bar(t.percent), percent=f"{t.percent:.2f}")
    index = out_dir / "index.html"
    index.write_text(_t("page", title="condor - MC/DC report", css_href=CSS_NAME, body=body),
                     encoding="utf-8")
    return index
