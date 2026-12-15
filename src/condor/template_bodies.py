"""Bodies of template functions (function templates, members of class
templates, generic lambdas). The compiler emits no code, hence no coverage
data, for a template nobody instantiates; these bodies let condor report it.

Two finders:
- source (default): a scan of the tracked files (fast, heuristic).
- clang_ast: `clang -ast-dump=json` on every translation unit of
  compile_commands.json (exact, slow: about a second per translation unit).
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path

from . import diagnostics as dg, sources
from .static_decisions import _blank, _close

MODES = ("source", "clang_ast", "off")


@dataclass(frozen=True)
class Body:
    path: str            # absolute
    name: str
    line: int            # '{' (1-based byte columns)
    col: int
    end_line: int        # '}'
    end_col: int
    decl_line: int = 0   # first line of the declaration ("template <...>")


def find(m, table, diags) -> list[Body]:
    """Template bodies in files reported by `table` (a DecisionTable)."""
    mode = getattr(m, "templates", "source")
    if mode == "off":
        return []
    if mode == "clang_ast":
        found = _from_ast(m, diags)
        if found is not None:
            return [b for b in found if table.rel(b.path) is not None]
    return [b for path in m.tracked if table.rel(path) is not None for b in _from_source(path)]


# --------------------------------------------------------------------------
# Clang AST
# --------------------------------------------------------------------------

# Instrumentation and GCC-only flags, removed before parsing with Clang.
_DROP = re.compile(r"^(--coverage|-fprofile-.*|-fcoverage-.*|-fcondition-coverage|-fkeep-.*|"
                   r"/clang:-fcoverage-.*|-W.*|-f(no-)?diagnostics-.*|-M[DMP]?|-MM?D)$")
_DROP_WITH_ARG = {"-o", "-MF", "-MT", "-MQ", "/Fo"}


def _from_ast(m, diags):
    def give_up(msg, hint):
        diags.warning(dg.TEMPLATES_FALLBACK, f"TEMPLATES clang_ast: {msg}; using the source scan.",
                      hint=hint)
        return None

    clang = m.tools.get("clang", "")
    if not clang or not Path(clang).is_file():
        return give_up("clang not found", "Install clang, or set TEMPLATES source in condor_setup().")
    db = Path(m.binary_dir) / "compile_commands.json"
    if not db.is_file():
        return give_up(f"{db} not found",
                       "Use a Ninja or Makefile generator (they write compile_commands.json).")
    try:
        entries = json.loads(db.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        return give_up(f"cannot read {db}: {e}", None)

    tracked = {sources.normalize(p) for p in m.tracked}
    commands = []
    for e in entries:
        f = os.path.join(e.get("directory", ""), e.get("file", ""))
        # Dependencies (e.g. FetchContent) live in the build tree.
        if sources.relative_to(f, m.source_dir) is None or sources.relative_to(f, m.binary_dir) is not None:
            continue
        args = e.get("arguments") or shlex.split(e.get("command", ""), posix=os.name != "nt")
        commands.append((_ast_command(clang, args), e.get("directory") or str(m.binary_dir)))
    if not commands:
        return give_up("no translation unit in compile_commands.json", None)

    diags.warning(dg.TEMPLATES_SLOW,
                  f"TEMPLATES clang_ast is slow: parsing {len(commands)} translation unit(s) with clang.",
                  hint="Use TEMPLATES source (default) in condor_setup() for fast runs.")
    bodies: dict = {}
    failed = []
    with ThreadPoolExecutor(max_workers=min(len(commands), os.cpu_count() or 2, 8)) as pool:
        for cmd, out in zip(commands, pool.map(lambda c: _dump(*c), commands)):
            if out is None:
                failed.append(cmd[-1])
                continue
            for b in out:
                if sources.normalize(b.path) in tracked:
                    bodies.setdefault((sources.normalize(b.path), b.line, b.col), b)
    if failed:
        diags.warning(dg.TEMPLATES_FALLBACK,
                      f"clang could not parse {len(failed)} translation unit(s) (e.g. {failed[0]}); "
                      "templates only seen there are not checked.",
                      hint="Check that clang accepts the project's compile flags.")
    return list(bodies.values())


def _ast_command(clang, args):
    out, skip = [clang], False
    for a in args[1:]:
        if skip:
            skip = False
        elif a in _DROP_WITH_ARG:
            skip = True
        elif a not in ("-c",) and not _DROP.match(a) and not a.startswith("/Fo"):
            out.append(a)
    src = out.pop()          # the source file is last in CMake commands
    return [*out, "-fsyntax-only", "-w", "-Xclang", "-ast-dump=json", src]


def _dump(cmd, cwd):
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True)
    except OSError:
        return None
    if not p.stdout.strip():
        return None
    try:
        found = _walk_ast(json.loads(p.stdout))
    except json.JSONDecodeError:
        return None
    return [b if os.path.isabs(b.path) else replace(b, path=os.path.normpath(os.path.join(cwd, b.path)))
            for b in found]


_FUNCS = {"FunctionDecl", "CXXMethodDecl", "CXXConstructorDecl", "CXXDestructorDecl",
          "CXXConversionDecl"}
# Contexts whose function definitions are templated patterns.
_TEMPLATED = {"FunctionTemplateDecl", "ClassTemplateDecl", "ClassTemplatePartialSpecializationDecl"}


def _walk_ast(root) -> list[Body]:
    """Template function bodies. The JSON dump omits a location's file and line
    when unchanged since the previous location, so every location is read in
    dump order, including those of nodes that are not interesting."""
    state = {"file": None, "line": None}
    patterns = {}           # id -> name of templated records, for out-of-line members
    out = []

    def loc(l):
        if not l:
            return None
        if "spellingLoc" in l:
            loc(l["spellingLoc"])
            return loc(l["expansionLoc"])
        if "file" in l:
            state["file"] = l["file"]
        if "line" in l:
            state["line"] = l["line"]
        return state["file"], state["line"], l.get("col", 0)

    # templated: True in a template pattern, False outside, None in an
    # instantiation (never a pattern, whatever it contains).
    # body_of: (name, declaration line) when n is the body of a template function.
    stack = [(root, False, "", None, None)]
    while stack:
        n, templated, scope, body_of, decl_line = stack.pop()
        kind = n.get("kind", "")
        loc(n.get("loc"))
        r = n.get("range") or {}
        begin, end = loc(r.get("begin")), loc(r.get("end"))
        if body_of and begin and end and begin[0]:
            out.append(Body(begin[0], body_of[0], *begin[1:], *end[1:], decl_line=body_of[1]))
        name = n.get("name") or ""
        if not name.startswith("operator"):
            name = name.split("<")[0]
        if templated is not None:
            if kind == "ClassTemplateSpecializationDecl" or (kind in _FUNCS and n.get("isImplicit")):
                templated = None
            elif kind in _TEMPLATED or (kind in _FUNCS and n.get("parentDeclContextId") in patterns):
                templated = True
        if kind == "CXXRecordDecl" and templated:
            patterns[n.get("id")] = name
        if kind in _FUNCS and n.get("parentDeclContextId") in patterns:
            scope = patterns[n["parentDeclContextId"]]
        if kind in ("ClassTemplateDecl", "ClassTemplatePartialSpecializationDecl") or (
                kind == "CXXRecordDecl" and name):
            scope = name
        inner = n.get("inner") or []
        body = inner[-1] if kind in _FUNCS and inner and inner[-1].get("kind") == "CompoundStmt" else None
        fname = None
        if body is not None and templated:
            fname = ("lambda" if name == "operator()" and not scope else (
                f"{scope}::{name}" if scope and kind != "FunctionDecl" else name),
                decl_line or (begin[1] if begin else 0))
        first_func = True
        children = []
        for c in inner:
            t = templated
            if kind == "FunctionTemplateDecl" and c.get("kind") in _FUNCS:
                # The first function is the pattern, the others instantiations.
                t = templated if first_func else None
                first_func = False
            children.append((c, t, scope, fname if c is body else None,
                             begin[1] if kind == "FunctionTemplateDecl" and begin else None))
        stack.extend(reversed(children))
    return out


# --------------------------------------------------------------------------
# Source scan
# --------------------------------------------------------------------------

_TEMPLATE_RE = re.compile(r"\btemplate\s*<")
_RECORD_RE = re.compile(r"^\s*(?:\[\[[^\]]*\]\]\s*)*(class|struct|union)\b\s*([A-Za-z_]\w*)?")
_NAME_RE = re.compile(r"(operator\s*(?:\(\)|[^\s(]+)|~?[A-Za-z_]\w*(?:\s*::\s*~?[A-Za-z_]\w*)*)"
                      r"\s*(?:<[^()]*>)?\s*$")
_ACCESS_RE = re.compile(r"\b(public|private|protected)\s*$")


def _angle_end(text, i):
    """Index after the '>' closing the '<' at i."""
    depth = 0
    for j in range(i, len(text)):
        ch = text[j]
        if ch in "<([":
            depth += 1
        elif ch in ">)]":
            depth -= 1
            if depth == 0:
                return j + 1
        elif ch in ";{":
            return None
    return None


def _body_brace(text, k, e):
    """Index of the '{' opening the body declared from k, or None at ';'.
    Braces of a constructor's member initializer list are skipped."""
    depth, saw_params, init_list = 0, False, False
    j = k
    while j < e:
        ch = text[j]
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
            saw_params = saw_params or depth == 0
        elif depth == 0:
            if ch == ";":
                return None
            if ch == ":" and saw_params and text[j + 1:j + 2] != ":" and text[j - 1] != ":":
                init_list = True
            elif ch == "{":
                prev = text[k:j].rstrip()[-1:]
                if init_list and prev not in (")", "}"):
                    j = _close_brace(text, j)
                    if j is None:
                        return None
                else:
                    return j
        j += 1
    return None


def _close_brace(text, i):
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return j
    return None


def _function_name(header):
    paren = None
    depth = 0
    for j, ch in enumerate(header):
        if ch == "<":
            depth += 1
        elif ch == ">":
            depth = max(depth - 1, 0)
        elif ch == "(" and depth == 0:
            paren = j
            break
    if paren is None:
        return None
    mt = _NAME_RE.search(header[:paren])
    return re.sub(r"\s+", "", mt.group(1)) if mt else None


def _from_source(path) -> list[Body]:
    data = sources.read_bytes(path)
    if data is None:
        return []
    # latin-1 keeps one char per byte, so string offsets are byte offsets.
    text = _blank(data.decode("latin-1"))
    text = re.sub(r"(?m)^\s*#.*$", lambda mt: " " * len(mt.group(0)), text)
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

    found = {}

    def add(name, a, b, decl):
        if a not in found:
            found[a] = Body(path, name, *pos(a), *pos(b), decl_line=pos(decl)[0])

    def members(cls, a, b):
        """Function definitions directly inside the class body text[a:b]."""
        seg = a
        j = a
        while j < b:
            ch = text[j]
            if ch == ";":
                seg = j + 1
            elif ch == ":" and _ACCESS_RE.search(text[seg:j]):
                seg = j + 1
            elif ch in "([":
                j = _close(text, j) if ch == "(" else j
                if j is None:
                    return
            elif ch == "{":
                brace = _body_brace(text, seg, b)
                if brace is None:
                    return
                close = _close_brace(text, brace)
                if close is None:
                    return
                header = text[seg:brace]
                rec = _RECORD_RE.match(header)
                if rec:
                    members(cls, brace + 1, close)
                elif "(" in header and not re.search(r"\benum\b|=\s*\[", header):
                    name = _function_name(header)
                    if name:
                        decl = seg + len(header) - len(header.lstrip())
                        add(f"{cls}::{name}" if "::" not in name else name, brace, close, decl)
                j = seg = close + 1
                continue
            j += 1

    chain = None                      # start of "template <...> template <...>"
    for mt in _TEMPLATE_RE.finditer(text):
        g = _angle_end(text, mt.end() - 1)
        if g is None or not text[mt.end():g - 1].strip():
            continue                  # template<>: an explicit specialization is not a template
        start = chain if chain is not None else mt.start()
        if re.match(r"\s*template\b", text[g:]):
            chain = start             # outer list of a member template: the inner one handles it
            continue
        chain = None
        brace = _body_brace(text, g, len(text))
        if brace is None:
            continue
        close = _close_brace(text, brace)
        if close is None:
            continue
        header = text[g:brace]
        rec = _RECORD_RE.match(header)
        if rec:
            members(rec.group(2) or "", brace + 1, close)
        elif "(" in header and not re.search(r"=\s*\[", header):
            name = _function_name(header)
            if name:
                add(name, brace, close, start)
    return sorted(found.values(), key=lambda b: (b.line, b.col))
