"""C/C++ syntax highlighting for the HTML report.

Uses Pygments when it is installed (pip install condor-mcdc pulls it in);
otherwise a small built-in tokenizer (comments, strings, numbers,
preprocessor, keywords, types, function calls), so reports never depend on it.
"""

from __future__ import annotations

import re
from functools import lru_cache

from . import sources

KEYWORDS = set("""
alignas alignof asm break case catch class co_await co_return co_yield concept const
consteval constexpr constinit const_cast continue decltype default delete do dynamic_cast
else enum explicit export extern for friend goto if inline mutable namespace new noexcept
operator private protected public register reinterpret_cast requires return sizeof static
static_assert static_cast struct switch template this thread_local throw try typedef typeid
typename union using virtual volatile while final override and or not xor
""".split())
TYPES = set("""
auto bool char char8_t char16_t char32_t double float int long short signed unsigned void
wchar_t size_t ssize_t ptrdiff_t int8_t int16_t int32_t int64_t uint8_t uint16_t uint32_t
uint64_t intptr_t uintptr_t std string vector array map set optional
""".split())
LITERALS = {"true", "false", "nullptr", "NULL"}

TOKEN = re.compile(r"""
    (?P<comment>//.*)
  | (?P<block>/\*)
  | (?P<string>[uUL]?8?R?"(?:\\.|[^"\\])*"?)
  | (?P<char>'(?:\\.|[^'\\])*'?)
  | (?P<number>\b(?:0[xX][0-9a-fA-F']+|0[bB][01']+|\d[\d']*\.?\d*(?:[eE][+-]?\d+)?)[uUlLfF]*\b)
  | (?P<ident>[A-Za-z_]\w*)
""", re.VERBOSE)


def tokenize(lines: list[str]) -> list[list[tuple[int, int, str]]]:
    """(start, end, class) char spans per line. Classes: c (comment), s
    (string), n (number), p (preprocessor), k (keyword), t (type), l (literal),
    f (function call)."""
    out, in_block = [], False
    for text in lines:
        spans, pos = [], 0
        if in_block:
            end = text.find("*/")
            if end < 0:
                out.append([(0, len(text), "c")] if text else [])
                continue
            spans.append((0, end + 2, "c"))
            pos, in_block = end + 2, False
        if pos == 0 and text.lstrip().startswith("#"):
            cut = text.find("//")
            end = cut if cut >= 0 else len(text)
            spans.append((0, end, "p"))
            pos = end
        while pos < len(text):
            m = TOKEN.search(text, pos)
            if not m:
                break
            kind, start, end = m.lastgroup, m.start(), m.end()
            if kind == "block":
                close = text.find("*/", end)
                if close < 0:
                    spans.append((start, len(text), "c"))
                    in_block = True
                    break
                end = close + 2
                kind = "comment"
            cls = {"comment": "c", "string": "s", "char": "s", "number": "n"}.get(kind)
            if kind == "ident":
                word = m.group()
                if word in KEYWORDS:
                    cls = "k"
                elif word in TYPES:
                    cls = "t"
                elif word in LITERALS:
                    cls = "l"
                elif text[end:].lstrip().startswith("("):
                    cls = "f"
            if cls:
                spans.append((start, end, cls))
            pos = end
        out.append(spans)
    return out


def _pygments_tokens(lines: list[str]):
    """Same output as tokenize(), using Pygments; None if it isn't installed."""
    try:
        from pygments.lexers import CppLexer
        from pygments.token import Comment, Keyword, Name, Number, String
    except ImportError:
        return None
    order = [(Comment.Preproc, "p"), (Comment.PreprocFile, "p"), (Comment, "c"),
             (String, "s"), (Number, "n"), (Keyword.Type, "t"), (Keyword.Constant, "l"),
             (Keyword, "k"), (Name.Builtin, "l"), (Name.Function, "f")]
    out, line, col = [[] for _ in lines], 0, 0
    tokens = list(CppLexer(stripnl=False, ensurenl=False).get_tokens("\n".join(lines)))
    for k, (ttype, value) in enumerate(tokens):
        cls = next((c for t, c in order if ttype in t), None)
        if cls is None and ttype in Name:
            rest = "".join(v for _, v in tokens[k + 1:k + 4]).lstrip()
            cls = "f" if rest.startswith("(") else None
        for i, part in enumerate(value.split("\n")):
            if i:
                line, col = line + 1, 0
            if cls and part and line < len(out):
                out[line].append((col, col + len(part), cls))
            col += len(part)
    return out


@lru_cache(maxsize=None)
def file_tokens(path: str) -> tuple:
    n = sources.line_count(path)
    lines = [sources.get_line(path, ln) for ln in range(1, n + 1)]
    spans = _pygments_tokens(lines)
    return tuple(map(tuple, spans if spans is not None else tokenize(lines)))


def line_tokens(path: str, line: int) -> tuple:
    tokens = file_tokens(path)
    return tokens[line - 1] if 0 < line <= len(tokens) else ()
