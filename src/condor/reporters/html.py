"""Static HTML report (no JavaScript, works offline).

Markup lives in assets/templates (*.html, *.svg; string.Template syntax) and
the stylesheet in assets/report.css, which is copied next to index.html.
"""

from __future__ import annotations

import html
import re
from functools import lru_cache
from importlib import resources
from pathlib import Path
from string import Template

from .. import sources, syntax
from . import executed_index, missing_rows, outcome_str, test_ref, val

CSS_NAME = "report.css"
PALETTE_NAME = "palette.css"
THEME_JS = "theme.js"
DETAILS_JS = "details.js"
e = html.escape

# Decision graph geometry (px)
NODE_H, TERM_W, GAP = 44, 64, 32
CHAR_W, LABEL_MAX = 7.4, 22
ARC_BASE, ARC_GROW, MARGIN = 34, 18, 10


def _asset(*parts) -> str:
    return resources.files(__package__).joinpath("assets", *parts).read_text(encoding="utf-8")


@lru_cache(maxsize=None)
def _template(name: str) -> Template:
    if "." not in name:
        name += ".html"
    return Template(_asset("templates", name).rstrip("\n"))


def _t(name: str, **values) -> str:
    return _template(name).substitute(**values)


def _file_page_name(path: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", path) + ".html"


def _bar(pct):
    cls = "high" if pct >= 100 else ("mid" if pct >= 50 else "low")
    return _t("bar", cls=cls, width=f"{pct:.1f}")


def _cond_cls(r, i):
    if i in r.infeasible:
        return "inf"
    return "ok" if r.covered[i] else "miss"


def _short(text, n=14):
    return text if len(text) <= n else text[:n - 1] + "…"


def _stats(totals, threshold, passed):
    missing = totals.conditions - totals.conditions_covered
    return _t("stats", percent=f"{totals.percent:.1f}", threshold=f"{threshold:g}",
              verdict_cls="pass" if passed else "fail", verdict_label="pass" if passed else "fail",
              conditions=f"{totals.conditions_covered} / {totals.conditions}",
              decisions=f"{totals.decisions_covered} / {totals.decisions}", missing=missing)


def _inline_code(text):
    """Escaped text with `code spans` as <code>."""
    parts = text.split("`")
    if len(parts) % 2 == 0:
        return e(text)
    return "".join(_t("diagnostic_code", code=e(p)) if i % 2 else e(p) for i, p in enumerate(parts))


def _diag_items(d):
    if not d.items:
        return ""
    return _t("diagnostic_items", items="".join(
        _t("diagnostic_item", code=e(c), location=_t("diagnostic_location", location=e(loc)) if loc else "")
        for c, loc in d.items))


def _diags(report):
    return "".join(
        _t("diagnostic", level=d.level, code=e(d.code), message=_inline_code(d.message),
           items=_diag_items(d),
           hint=_t("diagnostic_hint", hint=_inline_code(d.hint)) if d.hint else "")
        for d in report.diagnostics)


# ---------------------------------------------------------------- tables


def _outcome(x):
    cls = "u" if x is None else ("t" if x else "f")
    return _t("outcome", cls=cls, label=outcome_str(x))


def _cells(vec, target=None):
    out = []
    for i, x in enumerate(vec):
        vcls = "x" if x is None else ("t" if x else "f")
        out.append(_t("vector_cell", cls="target" if i == target else "", value=val(x), value_cls=vcls))
    return "".join(out)


def _header(r):
    return "".join(_t("vector_header_cell", cls=_cond_cls(r, c.index), id=c.id, label=e(_short(c.text, 18)))
                   for c in r.decision.conditions)


def _case_lines(case, max_lines: int = 400) -> list[tuple[int, str]]:
    """(line number, text) of a test case, up to its matching closing brace."""
    out, depth, opened = [], 0, False
    last = sources.line_count(case.file)
    for ln in range(case.line, min(last, case.line + max_lines - 1) + 1):
        text = sources.get_line(case.file, ln)
        out.append((ln, text))
        depth += text.count("{") - text.count("}")
        opened = opened or "{" in text
        if opened and depth <= 0:
            break
    return out


def _case_code(case, function: str | None) -> tuple[str, str]:
    """(excerpt, full code) of a test case for its popup.

    The excerpt keeps the name (first lines) and the lines calling `function`
    with one line of context; skipped lines become a gap. Without such a call
    it shows the first lines. Calling lines are highlighted in both.
    """
    lines = _case_lines(case)
    call = re.compile(rf"\b{re.escape(function)}\s*\(") if function else None
    hits = [i for i, (_, text) in enumerate(lines) if i > 0 and call and call.search(text)]

    def line(i):
        ln, text = lines[i]
        return _t("test_code_line", cls=" hit" if i in hits else "", ln=ln, code=_code(case.file, ln, text))

    if hits:
        keep = {0, 1, len(lines) - 1}
        for h in hits[:8]:
            keep.update((h - 1, h, h + 1))
    else:
        keep = set(range(min(len(lines), 14)))
    excerpt, prev = [], -1
    for i in sorted(k for k in keep if 0 <= k < len(lines)):
        if i != prev + 1:
            excerpt.append(_t("test_code_gap"))
        excerpt.append(line(i))
        prev = i
    if prev < len(lines) - 1:
        excerpt.append(_t("test_code_gap"))
    full = "".join(line(i) for i in range(len(lines)))
    return "".join(excerpt), full, [lines[i][0] for i in hits], lines[-1][0]


def _file_id(path: str) -> str:
    return "tf-" + re.sub(r"[^A-Za-z0-9_-]", "_", path)


def _test_files(report, files: dict) -> str:
    """Each test file used on a page, once, for the expanded popups (details.js
    copies it into the window; without JavaScript the test case is shown)."""
    out = []
    for path, abs_path in sorted(files.items()):
        lines = "".join(_t("test_code_line", cls="", ln=ln, code=_code(abs_path, ln))
                        for ln in range(1, sources.line_count(abs_path) + 1))
        out.append(_t("test_file_source", id=_file_id(path), lines=lines))
    return "".join(out)


def _test_links(report, tests, function: str | None = None, files: dict | None = None) -> str:
    """Test names; discovered test cases show their code in a hover popup."""
    out = []
    for tid in sorted(tests):
        name, where, case = test_ref(report, tid)
        if not where:
            out.append(e(name))
            continue
        count = len(_case_lines(case))
        end = case.line + count - 1
        span = f"{where}–{end} · {count} lines" if count > 1 else where
        excerpt, full, hits, end = _case_code(case, function)
        path = where.rsplit(":", 1)[0]
        if files is not None:
            files[path] = case.file
        out.append(_t("test_link", label=e(name), where=e(span), code=excerpt, full=full,
                      file_id=_file_id(path), case_range=f"{case.line}-{end}",
                      hits=",".join(map(str, hits))))
    return ", ".join(out)


def _vectors(r, executed, report=None, function=None, files=None):
    d = r.decision
    if not d.has_vectors:
        return ""
    rows = [_t("vector_row", index=f"#{k}", cells=_cells(vec), result=_outcome(res),
               tests=_test_links(report, tests, function, files))
            for vec, (k, res, tests) in executed.items()]
    return _t("vectors", count=len(executed), min_tests=r.min_tests, header=_header(r),
              rows="".join(rows) or _t("vectors_empty"))


def _missing(r, executed):
    rows = []
    for row in missing_rows(r, executed):
        covers = ", ".join(c.id for c in row["covers"])
        if row["need"] is None:
            rows.append(_t("missing_note_row", covers=covers, note=e(row["note"])))
            continue
        target = row["covers"][0].index if len(row["covers"]) == 1 else None
        pairs = "; ".join(f"{c} ↔ {ref}" for c, ref in row["pairs"])
        rows.append(_t("missing_row", covers=covers, cells=_cells(row["need"], target),
                       result=_outcome(row["expect"]), pairs=e(pairs)))
    return _t("missing", header=_header(r), rows="".join(rows)) if rows else ""


# ---------------------------------------------------------------- graph


def _graph(r):
    if not r.graph:
        return ""
    d = r.decision
    entry, edges = r.graph
    n = len(d.conditions)
    longest = max(len(_short(c.text, LABEL_MAX)) for c in d.conditions)
    node_w = max(96, int(longest * CHAR_W) + 24)
    step = node_w + GAP

    def dist(i, target):
        return (n - i) if isinstance(target, bool) else (target - i)

    def arc(k):
        return ARC_BASE + ARC_GROW * (k - 1)

    # Bezier peaks reach ~3/4 of the control height.
    hmax = 0.75 * max(arc(dist(i, t)) for i, ts in edges.items() for t in ts)
    top = MARGIN + hmax + 8
    width = 2 * MARGIN + 24 + n * step + TERM_W
    height = top + NODE_H + hmax + 12 + MARGIN

    def x_of(target):
        if target is True or target is False:
            return MARGIN + 24 + n * step
        return MARGIN + 24 + target * step

    taken = {}
    if d.has_vectors:
        for vec in d.vectors:
            for i, v in enumerate(vec):
                if v is not None:
                    taken[(i, v)] = True

    nodes, arcs = [], []
    for c in d.conditions:
        x = x_of(c.index)
        nodes.append(_t("graph_node.svg", cls=_cond_cls(r, c.index), title=e(f"{c.id}: {c.text}"),
                        x=x, y=top, w=node_w, h=NODE_H, cx=x + node_w / 2, y1=top + 17, y2=top + 34,
                        id=c.id, text=e(_short(c.text, LABEL_MAX))))
    tx = x_of(True)
    for outcome, label in ((True, "true"), (False, "false")):
        y = top - 4 if outcome else top + NODE_H / 2 + 2
        nodes.append(_t("graph_terminal.svg", cls="t" if outcome else "f", x=tx, y=y, w=TERM_W,
                        h=NODE_H / 2 + 2, r=11, cx=tx + TERM_W / 2, cy=y + 16, label=label))

    for i, (on_true, on_false) in sorted(edges.items()):
        for value, target in ((True, on_true), (False, on_false)):
            h = arc(dist(i, target))
            x1 = x_of(i) + node_w * 0.7
            x2 = x_of(target) + (TERM_W * 0.5 if isinstance(target, bool) else node_w * 0.3)
            if value:
                y1 = top
                y2 = top - 4 if target is True else top
                yc = y1 - h
            else:
                y1 = top + NODE_H
                y2 = top + NODE_H + 4 if target is False else top + NODE_H
                yc = y1 + h
            if not d.has_vectors:
                cls = "unknown"
            else:
                cls = "taken" if taken.get((i, value)) else "missed"
            tname = target if not isinstance(target, bool) else ("outcome true" if target else "outcome false")
            if not isinstance(tname, str):
                tname = d.conditions[tname].id
            arcs.append(_t("graph_edge.svg", cls=cls,
                           d=f"M{x1:.0f},{y1:.0f} C{x1:.0f},{yc:.0f} {x2:.0f},{yc:.0f} {x2:.0f},{y2:.0f}",
                           title=e(f"{d.conditions[i].id} = {'T' if value else 'F'} → {tname} ({cls})"),
                           lx=f"{x1 + 4:.0f}", ly=f"{(y1 - 6) if value else (y1 + 14):.0f}",
                           label="T" if value else "F"))
    ex = x_of(entry)
    arcs.append(_t("graph_edge.svg", cls="taken" if d.executed else "missed",
                   d=f"M{MARGIN},{top + NODE_H / 2:.0f} L{ex - 2},{top + NODE_H / 2:.0f}",
                   title="entry", lx=MARGIN, ly=top + NODE_H / 2 - 6, label=""))
    svg = _t("graph.svg", width=width, height=height, edges="\n".join(arcs), nodes="\n".join(nodes))
    return _t("graph_section", svg=svg)


# ---------------------------------------------------------------- pages


def _decision_block(r, report=None, files=None):
    d = r.decision
    executed = executed_index(d)
    function = sources.enclosing_function(d.abs_path, d.line, d.col)
    return _t(
        "decision",
        status=r.status,
        status_label=r.status.replace("_", " "),
        text=e(d.text),
        covered=r.covered_count,
        measurable=r.measurable,
        suppressed=(_t("suppressed", reason=e(d.suppressed or "no reason given"))
                    if d.suppressed is not None else ""),
        vectors=_graph(r) + _vectors(r, executed, report, function, files),
        gaps=_missing(r, executed),
        infeasible=(_t("infeasible", items="".join(
            _t("list_item", text=e(f"{d.conditions[i].id} is infeasible: {w}"))
            for i, w in sorted(r.infeasible.items()))) if r.infeasible else ""),
        reached=(_t("reached", tests=_test_links(report, d.reached_tests, function, files))
                 if d.reached_tests else ""),
    )


def _render(text: str, tokens=(), marks=()) -> str:
    """HTML for one source line: syntax tokens (start, end, class) and
    condition marks (start, end, css class, title), in char offsets."""
    cuts = sorted({0, len(text), *(p for t in tokens for p in t[:2]), *(p for m in marks for p in m[:2])})
    out, open_mark = [], None
    for a, b in zip(cuts, cuts[1:]):
        if a >= b:
            continue
        mark = next((m for m in marks if m[0] <= a and b <= m[1]), None)
        if open_mark is not None and mark is not open_mark:
            out.append("</span>")
            open_mark = None
        if mark is not None and open_mark is None:
            out.append(_t("condition_open", cls=mark[2], id=e(mark[3], quote=True)))
            open_mark = mark
        cls = next((t[2] for t in tokens if t[0] <= a and b <= t[1]), None)
        piece = e(text[a:b])
        out.append(_t("syntax_token", cls=cls, text=piece) if cls else piece)
    if open_mark is not None:
        out.append("</span>")
    return "".join(out)


def _code(path: str, ln: int, text: str | None = None) -> str:
    """A highlighted source line."""
    text = sources.get_line(path, ln) if text is None else text
    return _render(text, syntax.line_tokens(path, ln))


def _highlight(path: str, ln: int, line_text: str, conds, r):
    raw = line_text.encode("utf-8")
    marks = []
    for c in sorted(conds, key=lambda c: c.col):
        s = c.col - 1
        end = s + len(c.text.encode("utf-8"))
        if end > len(raw):
            continue
        a, b = len(raw[:s].decode("utf-8", "replace")), len(raw[:end].decode("utf-8", "replace"))
        if marks and a < marks[-1][1]:
            continue
        marks.append((a, b, _cond_cls(r, c.index), f"{c.id}: {c.text}"))
    return _render(line_text, syntax.line_tokens(path, ln), marks)


def _file_page(report, f, back=None):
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
    test_files = {}
    for ln in range(1, n + 1):
        text = sources.get_line(f.abs_path, ln)
        items = conds_by_line.get(ln, [])
        if items:
            r0 = items[0][1]
            code = _highlight(f.abs_path, ln, text, [c for c, r in items if r is r0], r0)
        else:
            code = _code(f.abs_path, ln, text)
        lines.append(_t("source_line", cls=status_by_line.get(ln, ""), ln=ln, code=code))
        lines += [_decision_block(r, report, test_files) for r in by_end.get(ln, [])]
    stats = _stats(f.totals, report.threshold, f.totals.percent + 1e-9 >= report.threshold)
    if f.untested:
        stats = _t("untested")
    body = _t("file", path=e(f.path), stats=stats,
              lines="\n".join(lines), test_files=_test_files(report, test_files))
    return _page(report, f"condor · {f.path}", body, "../", back)


def _back(back, prefix):
    if not back:
        return ""
    url, label = back
    if not re.match(r"^([a-z][a-z0-9+.-]*:|/|#)", url, re.I):
        url = prefix + url          # relative to the report root
    return _t("back_link", href=e(url, quote=True), label=e(label))


def _page(report, title, body, prefix="", back=None):
    comp = report.compiler or {}
    return _t("page", title=e(title), css_href=prefix + CSS_NAME, palette_href=prefix + PALETTE_NAME, theme_href=prefix + THEME_JS, details_href=prefix + DETAILS_JS,
              toggle=_t("theme_toggle"), home_href=prefix + "index.html",
              back=_back(back, prefix),
              compiler=e(f"{comp.get('id', '')} {comp.get('version', '')}".strip()), body=body)


def write(report, out_dir: Path, back: tuple[str, str] | None = None) -> Path:
    """back: optional (url, label) link shown in the top bar of every page;
    a relative url is resolved from the report root (where index.html is)."""
    out_dir = Path(out_dir)
    (out_dir / "files").mkdir(parents=True, exist_ok=True)
    for name in (PALETTE_NAME, CSS_NAME, THEME_JS, DETAILS_JS):
        (out_dir / name).write_text(_asset(name), encoding="utf-8")
    rows = []
    for f in report.files:
        name = _file_page_name(f.path)
        (out_dir / "files" / name).write_text(_file_page(report, f, back), encoding="utf-8")
        t = f.totals
        if f.untested:
            rows.append(_t("index_row", href=name, path=e(f.path), decisions="-", conditions="-",
                           bar=_bar(0), percent="untested"))
            continue
        rows.append(_t("index_row", href=name, path=e(f.path),
                       decisions=f"{t.decisions_covered} / {t.decisions}",
                       conditions=f"{t.conditions_covered} / {t.conditions}",
                       bar=_bar(t.percent), percent=f"{t.percent:.1f}%"))
    t = report.totals
    body = _t("index", stats=_stats(t, report.threshold, report.passed), diagnostics=_diags(report),
              rows="\n".join(rows), decisions=f"{t.decisions_covered} / {t.decisions}",
              conditions=f"{t.conditions_covered} / {t.conditions}",
              bar=_bar(t.percent), percent=f"{t.percent:.1f}")
    index = out_dir / "index.html"
    index.write_text(_page(report, "condor · MC/DC report", body, back=back), encoding="utf-8")
    return index
