"""GCC backend: gcov --conditions --json-format (GCC >= 14).

GCC only reports, per condition, whether its independent effect was shown
for the true and the false outcome. It does not record test vectors or
condition columns, so hints are coarser than with LLVM.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

from . import DecisionTable, add_uninstantiated, require_tool
from .. import diagnostics as dg, sources
from ..static_decisions import _logical_op

_KEYWORD_RE = re.compile(r"\b(if|while|for|return|switch)\b|[=?]")


def clean(m):
    for p in Path(m.binary_dir).rglob("*.gcda"):
        try:
            p.unlink()
        except OSError:
            pass


def collect(m, diags, attribution: bool = True, used: set | None = None,
            uninstantiated: list | None = None):
    gcov = require_tool(m.tools.get("gcov", ""), "gcov")
    gcdas = sorted(str(p) for p in Path(m.binary_dir).rglob("*.gcda"))
    # .gcno files of code that never ran have no .gcda; gcov then reports it
    # as not executed, so untested sources show 0% instead of disappearing.
    notes = sorted(str(p) for p in Path(m.binary_dir).rglob("*.gcno"))
    if not gcdas:
        diags.error(dg.NO_DATA, "No .gcda files found; every decision is unknown.",
                    hint="Run the tests through condor (cmake --build . --target condor).")
        return []
    if attribution and m.tests:
        diags.info(dg.NO_ATTRIBUTION,
                   "GCC backend does not attribute decisions to individual tests.",
                   hint="Use Clang for per-test attribution and exact missing test vectors.")
    table = DecisionTable(m)
    for i in range(0, len(notes), 50):
        batch = notes[i:i + 50]
        p = subprocess.run([gcov, "--conditions", "--json-format", "--stdout", *batch],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           cwd=str(m.binary_dir))
        if p.returncode != 0:
            diags.error(dg.TOOL_FAILED, f"gcov failed: {p.stderr.strip()}")
            continue
        for line in p.stdout.splitlines():
            line = line.strip()
            if line.startswith("{"):
                _parse(json.loads(line), table, single=m.decisions == "all")
    templates = add_uninstantiated(m, table, diags, m.decisions == "all")
    if used is not None:
        used |= table.used
    if uninstantiated is not None:
        uninstantiated += templates
    return table.decisions()


def _parse(doc, table: DecisionTable, single=False):
    cwd = doc.get("current_working_directory", "")
    for f in doc.get("files", []):
        filename = f.get("file", "")
        if not os.path.isabs(filename):
            filename = os.path.join(cwd, filename)
        rel = table.rel(filename)
        if rel is None:
            continue
        for fn in f.get("functions", []):
            table.add_function(filename, int(fn.get("start_line", 0)), int(fn.get("end_line", 0)))
        if any(int(ln.get("count", 0)) > 0 for ln in f.get("lines", [])):
            table.used.add(sources.normalize(filename))
        for ln in f.get("lines", []):
            for k, c in enumerate(ln.get("conditions", []) or []):
                n = int(c.get("count", 0)) // 2
                if n < (1 if single else 2):
                    continue
                _add(table, filename, rel, ln, k, c, n, single)


def _add(table, filename, rel, ln, k, c, n, single=False):
    line = int(ln["line_number"])
    text = sources.get_line(filename, line)
    found = _guess_decision(text, n, k, single)
    if found:
        (start, end), atoms = found
        span = (line, start + 1, line, end + 1)
        cond_spans = [(line, start + 1 + a, line, start + 1 + b) for a, b in atoms]
    else:
        span = (line, 1 + k, line, 1 + k)
        cond_spans = None
    d = table.get(filename, rel, span, cond_spans, n)
    bad_t = set(c.get("not_covered_true", []))
    bad_f = set(c.get("not_covered_false", []))
    cov = [i not in bad_t and i not in bad_f for i in range(n)]
    if d.backend_covered is None:
        d.backend_covered = cov
    else:
        d.backend_covered = [a or b for a, b in zip(d.backend_covered, cov)]
    d.has_vectors = False
    if int(ln.get("count", 0)) > 0:
        d.executed = True
    d.gcc_missing = {"true": sorted(bad_t), "false": sorted(bad_f)}


def _guess_decision(text: str, n: int, k: int = 0, single: bool = False):
    """Find the k-th boolean expression with 2+ atoms on the line (with single,
    also 1-atom if/while conditions); it must have n atoms. Byte columns are
    approximated by char columns (fine for ASCII)."""
    seen = 0
    for m in _KEYWORD_RE.finditer(text):
        start = m.end()
        while start < len(text) and text[start] == " ":
            start += 1
        if m.group(1) in ("if", "while", "switch") and start < len(text) and text[start] == "(":
            end = _match_paren(text, start)
            if end is None:
                continue
            s, e = start + 1, end
        else:
            e = start
            depth = 0
            while e < len(text):
                ch = text[e]
                if ch in "([":
                    depth += 1
                elif ch in ")]":
                    if depth == 0:
                        break
                    depth -= 1
                elif ch in ";,?" and depth == 0:
                    break
                e += 1
            s = start
        expr = text[s:e]
        atoms = _atoms(expr, 0)
        if atoms is None:
            continue
        if len(atoms) < 2 and not (single and m.group(1) in ("if", "while")):
            continue
        if seen < k:
            seen += 1
            continue
        if len(atoms) != n:
            return None
        lead = len(expr) - len(expr.lstrip())
        trail = len(expr.rstrip())
        return (s + lead, s + trail), atoms
    return None


def _match_paren(text, i):
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "(":
            depth += 1
        elif text[j] == ")":
            depth -= 1
            if depth == 0:
                return j
    return None


def _atoms(expr: str, base: int):
    """Split on top-level && / || recursively; return atom char spans."""
    s = 0
    e = len(expr)
    while s < e and expr[s] in " \t!":
        s += 1
    while e > s and expr[e - 1] in " \t":
        e -= 1
    if s >= e:
        return None
    if expr.startswith("not", s) and s + 3 < e and not (expr[s + 3].isalnum() or expr[s + 3] == "_"):
        return _atoms(expr[s + 3:e], base + s + 3)
    parts = []
    depth = 0
    last = s
    i = s
    while i < e:
        ch = expr[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif depth == 0 and (n := _logical_op(expr, i)):
            parts.append((last, i))
            last = i + n
            i += n
            continue
        i += 1
    parts.append((last, e))
    if len(parts) == 1:
        if expr[s] == "(" and _match_paren(expr, s) == e - 1:
            return _atoms(expr[s + 1:e - 1], base + s + 1)
        return [(base + s, base + e)]
    out = []
    for a, b in parts:
        sub = _atoms(expr[a:b], base + a)
        if sub is None:
            return None
        out += sub
    return out
