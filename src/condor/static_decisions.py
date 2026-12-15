"""Decisions found in source text, for code the compiler gave no branch data
for (e.g. inline functions that are included but never called: Clang maps
only their body). They are reported as not reached."""

from __future__ import annotations

import re

from . import sources

_BLANK_RE = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])\'', re.S)
_KEYWORD_RE = re.compile(r"\b(if|while|for)\s*(?:constexpr\s*)?\(|\breturn\b|(?<![=!<>+\-*/%&|^])=(?!=)")


def _blank(text: str) -> str:
    return _BLANK_RE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)


def _close(text: str, i: int) -> int | None:
    """Index of the ')' matching the '(' at i."""
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "(":
            depth += 1
        elif text[j] == ")":
            depth -= 1
            if depth == 0:
                return j
    return None


_WORD_OPS = {"and": 3, "or": 2}


def _logical_op(text: str, i: int) -> int:
    """Length of the &&/||/and/or operator at i, or 0."""
    if text[i:i + 2] in ("&&", "||"):
        return 2
    for word, n in _WORD_OPS.items():
        if (text.startswith(word, i) and not (i and (text[i - 1].isalnum() or text[i - 1] == "_"))
                and not (i + n < len(text) and (text[i + n].isalnum() or text[i + n] == "_"))):
            return n
    return 0


def _expr_end(text: str, i: int, stop: int) -> int:
    """End of the expression at i; a top-level '?' ends it (ternary condition)."""
    depth = 0
    for j in range(i, stop):
        ch = text[j]
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            if depth == 0:
                return j
            depth -= 1
        elif ch in ";,?" and depth == 0:
            return j
    return stop


def _atoms(text: str, s: int, e: int):
    """Top-level &&/|| operands of text[s:e] (recursing into parentheses)."""
    while s < e and text[s] in " \t\r\n!":
        s += 1
    if text.startswith("not", s) and s + 3 < e and not (text[s + 3].isalnum() or text[s + 3] == "_"):
        return _atoms(text, s + 3, e)
    while e > s and text[e - 1] in " \t\r\n":
        e -= 1
    if s >= e:
        return []
    parts, depth, last, i = [], 0, s, s
    while i < e:
        ch = text[i]
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif depth == 0 and (n := _logical_op(text, i)):
            parts.append((last, i))
            last = i = i + n
            continue
        i += 1
    parts.append((last, e))
    if len(parts) == 1:
        if text[s] == "(" and _close(text, s) == e - 1:
            inner = _atoms(text, s + 1, e - 1)
            return inner if len(inner) > 1 else [(s, e)]
        return [(s, e)]
    out = []
    for a, b in parts:
        out += _atoms(text, a, b)
    return out


def find(path: str, start: tuple[int, int], end: tuple[int, int], single: bool):
    """[(span, cond_spans)] of the decisions between start and end
    ((line, col), 1-based byte columns). Spans are (line, col, end_line, end_col)."""
    data = sources.read_bytes(path)
    s, e = sources.byte_offset(path, *start), sources.byte_offset(path, *end)
    if data is None or s is None or e is None:
        return []
    # latin-1 keeps one char per byte, so string offsets are byte offsets.
    text = _blank(data.decode("latin-1"))
    offs = sources.line_offsets(path)

    def pos(o):
        lo, hi = 0, len(offs) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if offs[mid] <= o:
                lo = mid
            else:
                hi = mid - 1
        return lo + 1, o - offs[lo] + 1

    def span(a, b):
        return (*pos(a), *pos(b))

    out, taken = [], []
    for m in _KEYWORD_RE.finditer(text, s, e):
        kw = m.group(1)
        if kw:
            close = _close(text, m.end() - 1)
            if close is None or close > e:
                continue
            a, b = m.end(), close
            if kw == "for":
                semis = [j for j in range(a, b) if text[j] == ";"]
                if len(semis) != 2:
                    continue          # range-for: no decision
                a, b = semis[0] + 1, semis[1]
            conds = _atoms(text, a, b)
            if not conds or (len(conds) < 2 and not single):
                continue
        else:
            a = m.end()
            b = _expr_end(text, a, e)
            conds = _atoms(text, a, b)
            ternary = b < e and text[b] == "?"
            if not conds or (len(conds) < 2 and not (single and ternary)):
                continue
        a, b = conds[0][0], conds[-1][1]
        if any(x <= a and b <= y for x, y in taken):
            continue
        taken.append((a, b))
        out.append((span(a, b), [span(x, y) for x, y in conds]))
    return out
