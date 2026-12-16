"""MC/DC analysis: independence pairs, gaps and suggested test vectors.

Independence pairs follow LLVM's definition (unique-cause with
short-circuit, not masking): two executed vectors form a pair for condition i when both
evaluated i with different values, the decision outcomes differ, and every
other condition is either equal or not evaluated in one of them.
"""

from __future__ import annotations

import re
import subprocess
from collections import defaultdict

from . import diagnostics as dg, expr as expr_mod, sources
from .model import (Decision, DecisionResult, FileResult, Gap, PairRef, Report,
                    Suggestion, Totals)


def is_pair(u, v, i) -> bool:
    if u[i] is None or v[i] is None or u[i] == v[i]:
        return False
    for j, (a, b) in enumerate(zip(u, v)):
        if j != i and a is not None and b is not None and a != b:
            return False
    return True


def _pair_ok(u, ru, v, rv, i):
    return ru is not None and rv is not None and ru != rv and is_pair(u, v, i)


FEASIBLE_LIMIT = 14


_TOKEN = re.compile(r"\s*(\w+|<<=|>>=|->|\+\+|--|[-+*/%&|^!=<>]=|&&|\|\||<<|>>|\S)")
_ASSIGN = {"=", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "<<=", ">>=", "++", "--"}


def coupling_key(text: str):
    """Whitespace-insensitive token key, or None if the condition may have side effects."""
    toks = _TOKEN.findall(text)
    for a, b in zip(toks, toks[1:] + [""]):
        if a in _ASSIGN or (b == "(" and (a[0].isalnum() or a[0] == "_")):
            return None
    return " ".join(toks)


def build_expr(d: Decision):
    d.expr_unavailable = None
    spans = getattr(d, "cond_spans", None)
    if not spans:
        return None
    raw = sources.span_text(d.abs_path, d.line, d.col, d.end_line, d.end_col)
    offs = sources.char_spans(d.abs_path, (d.line, d.col), spans)
    if raw is None or offs is None:
        return None
    try:
        return expr_mod.parse(raw, offs)
    except expr_mod.ParseError:
        d.expr_unavailable = "unsupported"
        return None


def analyze(d: Decision) -> DecisionResult:
    n = len(d.conditions)
    ex = build_expr(d)
    groups = defaultdict(list)
    for c in d.conditions:
        if not c.text.startswith("C") or not c.text[1:].isdigit():
            key = coupling_key(c.text)
            if key:
                groups[key].append(c.index)
    groups = [g for g in groups.values() if len(g) > 1]
    feasible = ex.feasible_vectors(FEASIBLE_LIMIT) if ex else {}
    if ex and not feasible:
        d.expr_unavailable = "too_many"
    # Coupled conditions always take the same value; other vectors are unsatisfiable.
    feasible = {v: r for v, r in feasible.items()
                if all(len({v[i] for i in g} - {None}) <= 1 for g in groups)}

    executed = {v: r for v, (r, _t) in d.vectors.items()}
    if d.has_vectors:
        covered = [any(_pair_ok(u, ru, v, rv, i)
                       for u, ru in executed.items() for v, rv in executed.items())
                   for i in range(n)]
    else:
        covered = list(d.backend_covered or [False] * n)

    infeasible = {}
    for idxs in groups:
        for i in idxs[1:]:
            if not covered[i]:
                infeasible[i] = (f"Same expression as {d.conditions[idxs[0]].id}; "
                                 "the two cannot be varied independently (coupled).")
    # Reachable only through coupling: distinct atoms of a &&/||/! formula always have a pair.
    if feasible:
        for i in range(n):
            if covered[i] or i in infeasible:
                continue
            if not any(_pair_ok(u, ru, v, rv, i)
                       for u, ru in feasible.items() for v, rv in feasible.items()):
                infeasible[i] = "No pair of inputs isolates this condition (masked by the decision structure)."

    missing = [i for i in range(n) if not covered[i] and i not in infeasible]
    gaps, suggestions = [], []
    if missing:
        if feasible:
            gaps, suggestions = _suggest_with_expr(d, ex, feasible, executed, missing)
        elif d.has_vectors:
            gaps = _suggest_without_expr(d, executed, missing)
        else:
            gaps = [Gap(d.conditions[i], None, None, None, _gcc_note(d, i)) for i in missing]
        if not d.has_vectors:
            for g in gaps:
                note = _gcc_note(d, g.condition.index)
                if note and note not in g.note:
                    g.note = (g.note + " " + note).strip()

    return DecisionResult(d, covered, infeasible, gaps, suggestions, ex is not None,
                          expr_mod.graph(ex) if ex else None)


def _gcc_note(d, i) -> str:
    miss = getattr(d, "gcc_missing", None)
    if not miss:
        return ""
    sides = [s for s in ("true", "false") if i in miss[s]]
    if not sides:
        return ""
    return f"GCC: independent effect not shown when {d.conditions[i].id} is {' and '.join(sides)}."


def _ref(d, vec, result, executed) -> PairRef:
    tests = sorted(d.vectors.get(vec, (None, set()))[1]) if executed else []
    return PairRef(vec, result, executed, tests)


def _suggest_with_expr(d, ex, feasible, executed, missing):
    pool = dict(executed) if d.has_vectors else {}
    is_exec = set(pool)
    remaining = list(missing)
    gaps, suggestions = {}, []
    order = sorted(feasible.items(), key=lambda kv: sum(x is None for x in kv[0]), reverse=True)

    def cover_with(v, rv):
        found = {}
        for i in remaining:
            for u, ru in pool.items():
                if _pair_ok(u, ru, v, rv, i):
                    found[i] = (u, ru)
                    break
        return found

    while remaining:
        best = None
        for v, rv in order:
            if v in pool:
                continue
            found = cover_with(v, rv)
            if found and (best is None or len(found) > len(best[2])):
                best = (v, rv, found)
        if best is None:
            i = remaining[0]
            pair = next(((u, ru, v, rv) for u, ru in order for v, rv in order
                         if _pair_ok(u, ru, v, rv, i)), None)
            if pair is None:
                break
            u, ru, v, rv = pair
            pool[u] = ru
            suggestions.append(Suggestion(u, ru, []))
            continue
        v, rv, found = best
        pool[v] = rv
        suggestions.append(Suggestion(v, rv, [d.conditions[i].id for i in found]))
        for i, (u, ru) in found.items():
            gaps[i] = Gap(d.conditions[i], v, rv, _ref(d, u, ru, u in is_exec))
            remaining.remove(i)
    suggestions = [s for s in suggestions if s.covers or any(
        g.pair_with and g.pair_with.values == s.values for g in gaps.values())]
    for i in remaining:
        gaps[i] = Gap(d.conditions[i], None, None, None, "No suggestion found.")
    return [gaps[i] for i in sorted(gaps)], suggestions


def _suggest_without_expr(d, executed, missing):
    gaps = []
    for i in missing:
        base = next(((u, r) for u, r in executed.items() if u[i] is not None), None)
        if base is None:
            gaps.append(Gap(d.conditions[i], None, None, None,
                            f"No test evaluates {d.conditions[i].id} yet; add inputs that reach it "
                            "(earlier conditions must not short-circuit)."))
            continue
        u, r = base
        need = tuple((not x) if j == i else x for j, x in enumerate(u))
        gaps.append(Gap(d.conditions[i], need, not r, _ref(d, u, r, True),
                        "Decision structure unknown: later conditions may need adjusting so the outcome flips."))
    return gaps


# --------------------------------------------------------------------------


def apply_suppressions(decisions, diags):
    for d in decisions:
        found, reason = sources.suppression(d.abs_path, d.line, d.end_line)
        if found:
            if not reason:
                diags.warning(dg.SUPPRESSION_NO_REASON,
                              f"{d.id}: condor-ignore without a reason.",
                              hint="Write `// condor-ignore: <why this decision is exempt>`.")
            d.suppressed = reason or ""


def changed_lines(source_dir, ref, diags):
    """{rel_path: set(lines)} changed since `ref` (None for whole file)."""
    try:
        p = subprocess.run(["git", "-C", str(source_dir), "diff", "--relative", "-U0", ref, "--"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        u = subprocess.run(["git", "-C", str(source_dir), "ls-files", "--others", "--exclude-standard"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError as e:
        diags.error(dg.GIT_FAILED, f"git not available: {e}")
        return None
    if p.returncode != 0:
        diags.error(dg.GIT_FAILED, f"git diff {ref} failed: {p.stderr.strip()}")
        return None
    changes: dict = {}
    cur = None
    for line in p.stdout.splitlines():
        if line.startswith("+++ "):
            path = line[4:]
            cur = path[2:] if path.startswith("b/") else None
            if cur:
                changes.setdefault(cur, set())
        elif line.startswith("@@") and cur:
            plus = line.split("+", 1)[1].split(" ", 1)[0]
            start, _, count = plus.partition(",")
            count = int(count) if count else 1
            changes[cur].update(range(int(start), int(start) + max(count, 1)))
    for f in u.stdout.splitlines():
        changes[f] = None
    return changes


def filter_since(decisions, changes):
    out = []
    for d in decisions:
        if d.file not in changes:
            continue
        lines = changes[d.file]
        if lines is None or any(ln in lines for ln in range(d.line, d.end_line + 1)):
            out.append(d)
    return out


def unsuppressed_templates(templates, decisions):
    """Templates not exempted by a condor-ignore comment (see
    sources.suppression) on their declaration; the decisions of exempted ones
    are suppressed."""
    out = []
    for b in templates:
        found, reason = sources.suppression(b.path, b.decl_line or b.line, b.end_line)
        if not found:
            out.append(b)
            continue
        for d in decisions:
            if (d.suppressed is None and b.line <= d.line <= b.end_line
                    and sources.normalize(d.abs_path) == sources.normalize(b.path)):
                d.suppressed = reason or ""
    return out


def filter_templates_since(m, templates, changes):
    out = []
    for b in templates:
        rel = sources.relative_to(b.path, m.source_dir)
        if rel not in changes:
            continue
        lines = changes[rel]
        if lines is None or any(ln in lines for ln in range(b.line, b.end_line + 1)):
            out.append(b)
    return out


def untested_files(m, decisions, used, changes=None):
    """{rel: abs} of tracked files with code that no test ran and no decision
    reported (e.g. a header no test includes)."""
    from .backends import DecisionTable
    table = DecisionTable(m)
    seen = {sources.normalize(d.abs_path) for d in decisions}
    out = {}
    for path in m.tracked:
        n = sources.normalize(path)
        if n in used or n in seen:
            continue
        rel = table.rel(path)
        if rel is None or (changes is not None and rel not in changes):
            continue
        if sources.has_code(path):
            out[rel] = path
    return out


def _expr_diagnostics(m, by_file, diags):
    """Warn about decisions with gaps whose suggestions lack expected outcomes."""
    found = defaultdict(list)
    for results in by_file.values():
        for r in results:
            d = r.decision
            reason = getattr(d, "expr_unavailable", None)
            if reason and r.gaps and d.suppressed is None:
                found[reason].append((d.id, None))
    if found["too_many"]:
        diags.warning(dg.EXPR_TOO_MANY_CONDITIONS,
                      f"{len(found['too_many'])} decision(s) have more than {FEASIBLE_LIMIT} "
                      "conditions; gap suggestions have no expected outcome:",
                      items=found["too_many"],
                      hint="Split the decision into smaller ones (e.g. named bool sub-expressions).")
    if found["unsupported"]:
        diags.warning(dg.EXPR_UNSUPPORTED,
                      f"{len(found['unsupported'])} decision(s) use syntax other than &&, ||, ! "
                      "(ternary, cast, macro...); gap suggestions have no expected outcome:",
                      items=found["unsupported"],
                      hint="Move the extra syntax into a named bool or a condition-level helper.")


def build_report(m, decisions, diags, threshold, test_cases=None, untested=None,
                 templates=None) -> Report:
    by_file = defaultdict(list)
    for d in decisions:
        by_file[(d.file, d.abs_path)].append(analyze(d))
    for rel, abs_path in (untested or {}).items():
        by_file.setdefault((rel, abs_path), [])
    # An untested file is already reported as a whole.
    untested_paths = {sources.normalize(p) for p in (untested or {}).values()}
    templates = [b for b in templates or [] if sources.normalize(b.path) not in untested_paths]
    by_path = defaultdict(list)
    for b in templates:
        by_path[sources.normalize(b.path)].append(b)
    known = {sources.normalize(a) for _r, a in by_file}
    for b in templates:
        if sources.normalize(b.path) not in known:
            known.add(sources.normalize(b.path))
            by_file[(sources.relative_to(b.path, m.source_dir), b.path)] = []
    files = []
    totals = Totals()
    for (rel, abs_path), results in sorted(by_file.items()):
        t = Totals()
        for r in results:
            t.add(r)
            totals.add(r)
        f = FileResult(rel, abs_path, results, t, untested=bool(untested and rel in untested),
                       uninstantiated=by_path.get(sources.normalize(abs_path), []))
        if f.untested:
            t.files_untested = 1
            totals.files_untested += 1
        t.templates_uninstantiated = len(f.uninstantiated)
        totals.templates_uninstantiated += t.templates_uninstantiated
        files.append(f)
    _expr_diagnostics(m, by_file, diags)
    if untested:
        names = sorted(untested)
        diags.warning(dg.UNTESTED_FILE,
                      f"{len(names)} file(s) of instrumented targets are not used by any test:",
                      items=[(n, None) for n in names],
                      hint="Include and call this code from a test, remove it, or list it in "
                           "condor_setup(EXCLUDE ...).")
    if templates:
        diags.warning(dg.UNINSTANTIATED_TEMPLATE,
                      f"{len(templates)} template function(s) are never instantiated by a test:",
                      items=[(b.name, f"{sources.relative_to(b.path, m.source_dir)}:{b.decl_line or b.line}")
                             for b in templates],
                      hint="Instantiate and call them from a test, remove them, or put "
                           "`// condor-ignore-nextline: <why>` above `template <...>`.")
    return Report(files, totals, threshold, list(diags), m.compiler, m.backend,
                  str(m.source_dir), test_cases or {})
