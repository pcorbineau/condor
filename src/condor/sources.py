"""Source file access, path normalisation and suppressions."""

from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path, PurePosixPath

SUPPRESS_RE = re.compile(r"condor-ignore(?:\s*:\s*(?P<reason>.*?))?\s*(?:\*/)?\s*$")


def normalize(path: str | Path) -> str:
    """Comparable absolute path (case-insensitive on Windows)."""
    p = os.path.normpath(os.path.abspath(str(path)))
    return os.path.normcase(p)


def relative_to(path: str, root: Path) -> str | None:
    np_, nr = normalize(path), normalize(root)
    if np_ == nr:
        return "."
    if not np_.startswith(nr.rstrip(os.sep) + os.sep):
        return None
    rel = os.path.relpath(os.path.normpath(os.path.abspath(path)), os.path.abspath(str(root)))
    return PurePosixPath(*Path(rel).parts).as_posix()


@lru_cache(maxsize=None)
def read_bytes(path: str) -> bytes | None:
    try:
        return Path(path).read_bytes()
    except OSError:
        return None


@lru_cache(maxsize=None)
def line_offsets(path: str) -> list[int] | None:
    data = read_bytes(path)
    if data is None:
        return None
    offs = [0]
    for i, b in enumerate(data):
        if b == 0x0A:
            offs.append(i + 1)
    return offs


def _decode(b: bytes) -> str:
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("latin-1")


def byte_offset(path: str, line: int, col: int) -> int | None:
    offs = line_offsets(path)
    if offs is None or line < 1 or line > len(offs):
        return None
    return offs[line - 1] + col - 1


def span_text(path: str, line: int, col: int, end_line: int, end_col: int) -> str | None:
    data = read_bytes(path)
    s, e = byte_offset(path, line, col), byte_offset(path, end_line, end_col)
    if data is None or s is None or e is None or e < s:
        return None
    return _decode(data[s:e])


def char_spans(path: str, start: tuple[int, int], spans: list[tuple[int, int, int, int]]):
    """Convert (line, col, end_line, end_col) spans into char offsets relative
    to `start`. Returns None if not possible."""
    data = read_bytes(path)
    base = byte_offset(path, *start)
    if data is None or base is None:
        return None
    out = []
    for (l, c, el, ec) in spans:
        s, e = byte_offset(path, l, c), byte_offset(path, el, ec)
        if s is None or e is None or s < base:
            return None
        out.append((len(_decode(data[base:s])), len(_decode(data[base:e]))))
    return out


def get_line(path: str, line: int) -> str:
    data = read_bytes(path)
    offs = line_offsets(path)
    if data is None or offs is None or line < 1 or line > len(offs):
        return ""
    end = offs[line] if line < len(offs) else len(data)
    return _decode(data[offs[line - 1]:end]).rstrip("\r\n")


def line_count(path: str) -> int:
    offs = line_offsets(path)
    data = read_bytes(path)
    if offs is None:
        return 0
    return len(offs) - (1 if data and data.endswith(b"\n") else 0)


def suppression(path: str, line: int, end_line: int) -> tuple[bool, str | None]:
    """Look for `condor-ignore[: reason]` on the decision lines or the line above."""
    for ln in range(max(1, line - 1), end_line + 1):
        text = get_line(path, ln)
        idx = text.find("condor-ignore")
        if idx >= 0:
            m = SUPPRESS_RE.search(text[idx:])
            reason = (m.group("reason") or "").strip() if m else ""
            return True, reason or None
    return False, None


_COMMENT_RE = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', re.S)
_BODY_RE = re.compile(r"\)\s*(?:const|volatile|noexcept(?:\([^()]*\))?|override|final|mutable|"
                      r"&&?|->\s*[\w:<>,*&\s]+?|\s)*\{")


def has_code(path: str) -> bool:
    """Whether the file defines a function body (declarations, types and
    constants alone produce no coverage data)."""
    data = read_bytes(path)
    if data is None:
        return False
    return _BODY_RE.search(_COMMENT_RE.sub(" ", _decode(data))) is not None


_FUNC_RE = re.compile(r"([A-Za-z_]\w*)\s*\(")
_NOT_FUNCS = {"if", "while", "for", "switch", "return", "sizeof", "catch", "decltype",
              "static_assert", "alignof", "noexcept", "defined"}


def _indent(text: str) -> int:
    return len(text) - len(text.lstrip())


def enclosing_function(path: str, line: int, col: int = 0) -> str | None:
    """Best-effort name of the function containing (line, col).

    Looks at the decision line before the decision, then at the enclosing
    (less indented) lines above, and takes the last call-like identifier that
    is not a keyword, e.g. "make_check" in "std::function<bool()> make_check()".
    """
    first = get_line(path, line)
    limit = _indent(first)
    for ln in range(line, max(0, line - 300), -1):
        text = get_line(path, ln)
        if ln == line:
            text = text[:max(col - 1, 0)] if col else ""
        elif text.strip() in ("", "{", "}") or _indent(text) >= limit:
            continue
        else:
            limit = _indent(text)
        names = [m.group(1) for m in _FUNC_RE.finditer(text) if m.group(1) not in _NOT_FUNCS]
        if names:
            return names[-1]
        if limit == 0:
            break
    return None
