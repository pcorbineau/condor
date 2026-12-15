"""Human-readable terminal report."""

from __future__ import annotations

import os
import sys

from .. import sources
from . import cond_label, gap_sentence, outcome_str, val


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


def render_decision(r, st, bullet) -> list[str]:
    d = r.decision
    status = r.status
    if status == "covered":
        tag = st.green("covered")
    elif status == "suppressed":
        tag = st.dim(f"suppressed: {d.suppressed or 'no reason given'}")
    elif status == "not_reached":
        tag = st.red("NOT REACHED")
    else:
        tag = st.yellow("partial")
    head = (f"{st.bold(f'{d.file}:{d.line}:{d.col}')}  {tag}  "
            f"{r.covered_count}/{r.measurable} conditions")
    lines = [head]
    lines += _source_lines(r, st)
    if d.has_vectors and d.vectors:
        labels = [cond_label(c, 10) for c in d.conditions]
        widths = [max(len(lab), 1) for lab in labels]
        lines.append("  " + st.dim(f"Tested vectors ({len(d.vectors)}, MC/DC needs at least {r.min_tests}):"))
        hdr = "     #  " + "  ".join(lab.ljust(w) for lab, w in zip(labels, widths)) + "  -> result  tests"
        lines.append(st.dim(hdr))
        for k, (vec, (res, tests)) in enumerate(sorted(d.vectors.items(), key=lambda kv: str(kv[0])), 1):
            cells = "  ".join(val(x).ljust(w) for x, w in zip(vec, widths))
            lines.append(f"    {k:>2}  {cells}  -> {outcome_str(res):<6}  {st.dim(', '.join(sorted(tests)))}")
    if d.reached_tests and status != "covered":
        lines.append("  " + st.dim("Reached by: " + ", ".join(sorted(d.reached_tests))))
    if r.gaps:
        lines.append("  " + st.red("Missing:"))
        for g in r.gaps:
            lines.append(f"    {bullet} {gap_sentence(r, g)}")
    for i, why in sorted(r.infeasible.items()):
        lines.append(f"    {st.dim(bullet + ' ' + d.conditions[i].id + ' infeasible: ' + why)}")
    return lines


def render(report, stream=None, color: bool | None = None, include_all: bool = False) -> str:
    stream = stream or sys.stdout
    st = _Style(use_color(stream, color))
    uni = _unicode_ok(stream)
    bullet = "•" if uni else "*"
    out = []

    comp = report.compiler or {}
    out.append(st.bold(f"condor - MC/DC report ({comp.get('id', '?')} {comp.get('version', '')})"))
    errors = [x for x in report.diagnostics if x.level in ("error", "warning")]
    if errors:
        out.append("")
        for x in report.diagnostics:
            colorf = st.red if x.level == "error" else (st.yellow if x.level == "warning" else st.dim)
            out.append(colorf(f"[{x.level}] {x.code}: {x.message}"))
            if x.hint:
                out.append(st.dim(f"    hint: {x.hint}"))

    for f in report.files:
        for r in f.results:
            if include_all or r.status in ("partial", "not_reached"):
                out.append("")
                out += render_decision(r, st, bullet)

    out.append("")
    rows = [("File", "Decisions", "Conditions", "MC/DC")]
    for f in report.files:
        t = f.totals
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
        out.append(line)
    extra = []
    if t.conditions_infeasible:
        extra.append(f"{t.conditions_infeasible} infeasible condition(s) excluded")
    if t.suppressed:
        extra.append(f"{t.suppressed} suppressed decision(s)")
    if extra:
        out.append(st.dim("(" + "; ".join(extra) + ")"))
    verdict = (st.green(f"PASS: {t.percent:.2f}% >= {report.threshold:g}%") if report.passed
               else st.red(f"FAIL: {t.percent:.2f}% (threshold {report.threshold:g}%)"
                           + (" with errors" if any(x.level == "error" for x in report.diagnostics) else "")))
    out.append(verdict)
    return "\n".join(out) + "\n"
