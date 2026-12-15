"""Human-readable terminal report."""

from __future__ import annotations

import os
import sys

from .. import sources
from . import executed_index, missing_rows, outcome_str, test_ref, val


def _enable_windows_ansi() -> bool:
    if os.name != "nt":
        return True
    try:
        import ctypes
        k = ctypes.windll.kernel32
        h = k.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if not k.GetConsoleMode(h, ctypes.byref(mode)):
            return False
        return bool(k.SetConsoleMode(h, mode.value | 0x0004))
    except Exception:
        return False


def use_color(stream, force: bool | None) -> bool:
    if force is not None:
        return force
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("CLICOLOR_FORCE") or os.environ.get("FORCE_COLOR"):
        return True
    return hasattr(stream, "isatty") and stream.isatty() and _enable_windows_ansi()


def _unicode_ok(stream) -> bool:
    enc = (getattr(stream, "encoding", None) or "").lower()
    return "utf" in enc


class _Style:
    def __init__(self, on):
        self.on = on

    def __call__(self, code, s):
        return f"\x1b[{code}m{s}\x1b[0m" if self.on else s

    def red(self, s): return self("31", s)
    def green(self, s): return self("32", s)
    def yellow(self, s): return self("33", s)
    def dim(self, s): return self("2", s)
    def bold(self, s): return self("1", s)
    def cyan(self, s): return self("36", s)
    def magenta(self, s): return self("35", s)


def _byte_to_char(line: str, col: int) -> int:
    b = line.encode("utf-8")
    return len(b[:max(col - 1, 0)].decode("utf-8", errors="ignore"))


def _source_lines(r, st):
    d = r.decision
    out = []
    marks = {}
    for c in d.conditions:
        if c.line:
            marks.setdefault(c.line, []).append(c)
    for ln in range(d.line, min(d.end_line, d.line + 5) + 1):
        text = sources.get_line(d.abs_path, ln).expandtabs(1)
        if not text and not os.path.exists(d.abs_path):
            out.append(st.dim("      (source not available)"))
            break
        conds = sorted(marks.get(ln, []), key=lambda c: c.col)
        if st.on and conds:
            pieces, pos = [], 0
            for c in conds:
                s = _byte_to_char(text, c.col)
                e = s + len(c.text) if c.text != c.id else s + 1
                if s < pos:
                    continue
                color = st.dim if c.index in r.infeasible else (st.green if r.covered[c.index] else st.red)
                pieces.append(text[pos:s])
                pieces.append(st.bold(color(text[s:e])))
                pos = e
            pieces.append(text[pos:])
            text = "".join(pieces)
        out.append(f"  {st.dim(f'{ln:>5} |')} {text}")
        if conds and not st.on:
            caret = [" "] * (len(text) + 1)
            for c in conds:
                s = _byte_to_char(text, c.col)
                if s < len(caret):
                    caret[s] = "x" if not r.covered[c.index] and c.index not in r.infeasible else "^"
            out.append(f"  {'':>5} | " + "".join(caret).rstrip())
    return out


def _value(st, x, target=False):
    text = val(x)
    if x is None:
        out = st.dim(text)
    else:
        out = st.cyan(text) if x else st.magenta(text)
    return st.bold(st.red(text)) if target else out


def _cond_color(st, r, i):
    if i in r.infeasible:
        return st.dim
    return st.green if r.covered[i] else st.red


def _tests_text(report, tests) -> str:
    out = []
    for tid in sorted(tests):
        name, where, _ = test_ref(report, tid)
        out.append(f"{name} ({where.rsplit('/', 1)[-1]})" if where else name)
    return ", ".join(out)


def render_decision(r, st, arrow, report=None) -> list[str]:
    d = r.decision
    status = r.status
    tag = {"covered": st.green("covered"), "not_reached": st.red("not reached"),
           "suppressed": st.dim(f"suppressed: {d.suppressed or 'no reason given'}")
           }.get(status, st.yellow("partial"))
    lines = [f"{st.bold(f'{d.file}:{d.line}:{d.col}')}  {tag}  "
             f"{r.covered_count}/{r.measurable} conditions"]
    lines += _source_lines(r, st)
    legend = "   ".join(_cond_color(st, r, c.index)(f"{c.id} {c.text}") for c in d.conditions)
    lines.append(f"  {'':>5}   {legend}")

    executed = executed_index(d)
    rows = missing_rows(r, executed)
    if not executed and not rows:
        return lines

    label_w = max([3] + [len("+ " + ", ".join(c.id for c in row["covers"])) for row in rows])
    widths = [max(len(c.id), 1) for c in d.conditions]

    def cells(vec, target=None):
        return "  ".join(_value(st, x, i == target) + " " * (w - 1)
                         for i, (x, w) in enumerate(zip(vec, widths)))

    lines.append("")
    head = "  ".join(c.id.ljust(w) for c, w in zip(d.conditions, widths))
    lines.append(st.dim(f"    {'':<{label_w}}  {head}  outcome"))
    for vec, (k, res, tests) in executed.items():
        lines.append(f"    {st.dim(f'#{k}'.ljust(label_w))}  {cells(vec)}  {outcome_str(res):<7}  "
                     f"{st.dim(_tests_text(report, tests))}")
    for row in rows:
        label = st.red(("+ " + ", ".join(c.id for c in row["covers"])).ljust(label_w))
        if row["need"] is None:
            lines.append(f"    {label}  {st.dim(row['note'])}")
            continue
        target = row["covers"][0].index if len(row["covers"]) == 1 else None
        if len(row["pairs"]) == 1:
            pairs = f"pairs with {row['pairs'][0][1]}"
        else:
            pairs = ", ".join(f"{c} {arrow} {ref}" for c, ref in row["pairs"])
        lines.append(f"    {label}  {cells(row['need'], target)}  {outcome_str(row['expect']):<7}  "
                     f"{st.dim(pairs)}".rstrip())
    tested = (f"{len(executed)} tested" if d.has_vectors
              else "tested inputs not recorded by this compiler (needs Clang >= 22)")
    lines.append(st.dim(f"    {tested}, MC/DC needs at least {r.min_tests}"))
    for i, why in sorted(r.infeasible.items()):
        lines.append(st.dim(f"    {d.conditions[i].id} infeasible: {why}"))
    return lines


def _inline_code(text, colorf, st):
    """text in colorf, with `code spans` highlighted (backticks kept without color)."""
    parts = text.split("`")
    if len(parts) % 2 == 0 or not st.on:
        return colorf(text)
    return "".join(st.cyan(p) if i % 2 else colorf(p) for i, p in enumerate(parts) if p)


def render(report, stream=None, color: bool | None = None, include_all: bool = False) -> str:
    stream = stream or sys.stdout
    st = _Style(use_color(stream, color))
    uni = _unicode_ok(stream)
    arrow = "↔" if uni else "<->"
    out = []

    comp = report.compiler or {}
    out.append(st.bold(f"condor - MC/DC report ({comp.get('id', '?')} {comp.get('version', '')})"))
    errors = [x for x in report.diagnostics if x.level in ("error", "warning")]
    if errors:
        out.append("")
        for x in report.diagnostics:
            colorf = st.red if x.level == "error" else (st.yellow if x.level == "warning" else st.dim)
            out.append(colorf(f"[{x.level}] {x.code}: ") + _inline_code(x.message, colorf, st))
            for code, loc in x.items or []:
                out.append(f"    - {st.cyan(code)}" + (f"  {st.dim(loc)}" if loc else ""))
            if x.hint:
                out.append(st.dim("    hint: ") + _inline_code(x.hint, st.dim, st))

    for f in report.files:
        for r in f.results:
            if include_all or r.status in ("partial", "not_reached"):
                out.append("")
                out += render_decision(r, st, arrow, report)

    out.append("")
    rows = [("File", "Decisions", "Conditions", "MC/DC")]
    for f in report.files:
        t = f.totals
        if f.untested:
            rows.append((f.path, "-", "-", "untested"))
            continue
        rows.append((f.path, f"{t.decisions_covered}/{t.decisions}",
                     f"{t.conditions_covered}/{t.conditions}", f"{t.percent:6.2f}%"))
    t = report.totals
    rows.append(("TOTAL", f"{t.decisions_covered}/{t.decisions}",
                 f"{t.conditions_covered}/{t.conditions}", f"{t.percent:6.2f}%"))
    w = [max(len(r[i]) for r in rows) for i in range(4)]
    for k, row in enumerate(rows):
        line = f"{row[0].ljust(w[0])}  {row[1].rjust(w[1])}  {row[2].rjust(w[2])}  {row[3].rjust(w[3])}"
        if k == 0 or k == len(rows) - 1:
            line = st.bold(line)
        elif row[3] == "untested":
            line = st.red(line)
        out.append(line)
    extra = []
    if t.conditions_infeasible:
        extra.append(f"{t.conditions_infeasible} infeasible condition(s) excluded")
    if t.suppressed:
        extra.append(f"{t.suppressed} suppressed decision(s)")
    if t.files_untested:
        extra.append(f"{t.files_untested} file(s) not used by any test")
    if t.templates_uninstantiated:
        extra.append(f"{t.templates_uninstantiated} template function(s) never instantiated")
    if extra:
        out.append(st.dim("(" + "; ".join(extra) + ")"))
    reasons = []
    if t.files_untested and report.threshold > 0:
        reasons.append(f"{t.files_untested} untested file(s)")
    if t.templates_uninstantiated and report.threshold > 0:
        reasons.append(f"{t.templates_uninstantiated} uninstantiated template(s)")
    if any(x.level == "error" for x in report.diagnostics):
        reasons.append("errors")
    verdict = (st.green(f"PASS: {t.percent:.2f}% >= {report.threshold:g}%") if report.passed
               else st.red(f"FAIL: {t.percent:.2f}% (threshold {report.threshold:g}%)"
                           + (f" with {' and '.join(reasons)}" if reasons else "")))
    out.append(verdict)
    return "\n".join(out) + "\n"
