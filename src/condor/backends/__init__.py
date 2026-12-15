"""Coverage backends turn compiler output into Decision objects."""

from __future__ import annotations

import fnmatch
import os
import shutil
from pathlib import Path

from .. import sources
from ..diagnostics import CondorError, EXIT_UNSUPPORTED, TOOL_MISSING
from ..model import Condition, Decision


def require_tool(path: str, name: str) -> str:
    if path and Path(path).is_file():
        return path
    found = shutil.which(path or name)
    if found:
        return found
    raise CondorError(
        f"{name} not found (manifest says {path!r}).", EXIT_UNSUPPORTED, TOOL_MISSING,
        hint="The toolchain changed since configure; re-run CMake or install the tool.")


class DecisionTable:
    """Collects decisions across tests/binaries, merging duplicates
    (template instantiations, multiple test executables)."""

    def __init__(self, manifest):
        self.m = manifest
        self.items: dict = {}
        # Normalized paths of in-scope files with code that ran in some test.
        self.used: set = set()
        # (abs path, rel, body span) of function bodies that never ran and
        # have no branch data.
        self.unreached: list = []
        self.scopes = [sources.normalize(p) for p in getattr(manifest, "scopes", [])]
        # Why files were skipped, reported when no decision is found.
        self.skipped = {"outside source dir": set(), "build dir": set(),
                        "excluded": set(), "not in an instrumented target": set()}

    def rel(self, filename: str) -> str | None:
        rel = sources.relative_to(filename, self.m.source_dir)
        reason = None
        if rel is None:
            reason = "outside source dir"
        elif sources.relative_to(filename, self.m.binary_dir) is not None:
            reason = "build dir"
        elif any(fnmatch.fnmatch(rel, pat) for pat in self.m.exclude):
            reason = "excluded"
        elif self.scopes and not self._in_scope(filename):
            reason = "not in an instrumented target"
        if reason:
            self.skipped[reason].add(filename)
            return None
        return rel

    def skipped_summary(self) -> str:
        parts = []
        for reason, files in self.skipped.items():
            if files:
                sample = sorted(files)[0]
                parts.append(f"{len(files)} {reason} (e.g. {sample})")
        return "; ".join(parts)

    def _in_scope(self, filename: str) -> bool:
        f = sources.normalize(filename)
        return any(f == s or f.startswith(s.rstrip("\\/") + os.sep) for s in self.scopes)

    def get(self, abs_path: str, rel: str, span, cond_spans, n: int) -> Decision:
        key = (rel, *span)
        d = self.items.get(key)
        if d is not None:
            return d
        line, col, end_line, end_col = span
        text = sources.span_text(abs_path, *span) or ""
        conds = []
        if cond_spans and len(cond_spans) == n:
            for i, (l, c, el, ec) in enumerate(cond_spans):
                t = sources.span_text(abs_path, l, c, el, ec) or f"C{i + 1}"
                conds.append(Condition(i, " ".join(t.split()), l, c))
        else:
            conds = [Condition(i, f"C{i + 1}") for i in range(n)]
            cond_spans = None
        d = Decision(rel, abs_path, line, col, end_line, end_col, conds,
                     text=" ".join(text.split()))
        d.cond_spans = cond_spans
        self.items[key] = d
        return d

    def decisions(self) -> list[Decision]:
        return sorted(self.items.values(), key=lambda d: d.key)
