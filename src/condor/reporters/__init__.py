"""Shared helpers for reporters."""

from __future__ import annotations


def cond_label(c, max_len: int = 24) -> str:
    t = c.text
    if t == c.id or len(t) > max_len:
        return c.id
    return t


def val(x) -> str:
    return "-" if x is None else ("T" if x else "F")


def vec_str(d, vec) -> str:
    return ", ".join(f"{cond_label(c)}={val(v)}" for c, v in zip(d.conditions, vec))


def outcome_str(x) -> str:
    return "?" if x is None else ("true" if x else "false")


def gap_sentence(r, g) -> str:
    d = r.decision
    c = g.condition
    if g.need is None:
        return f"{c.id} `{c.text}`: {g.note or 'not independently shown'}"
    s = f"{c.id} `{c.text}`: add test with {vec_str(d, g.need)} -> {outcome_str(g.expect)}"
    if g.pair_with is not None:
        p = g.pair_with
        who = (f"existing {', '.join(p.tests)}" if p.tests else "existing test") if p.executed else "suggested test"
        s += f"  (pairs with {who}: {vec_str(d, p.values)} -> {outcome_str(p.result)})"
    if g.note:
        s += f"  [{g.note}]"
    return s


def executed_index(d) -> dict:
    """Executed vector -> (number, result, tests), numbered like the reports."""
    return {vec: (k, res, tests) for k, (vec, (res, tests)) in enumerate(
        sorted(d.vectors.items(), key=lambda kv: str(kv[0])), 1)}


def missing_rows(r, executed) -> list[dict]:
    """Gaps grouped by the test to add (one new test may cover several conditions)."""
    groups = {}
    for g in r.gaps:
        groups.setdefault(g.need, []).append(g)
    rows = []
    for need, gaps in groups.items():
        if need is None:
            rows += [{"covers": [g.condition], "need": None, "expect": None, "pairs": [],
                      "note": g.note or "No suggestion."} for g in gaps]
            continue
        pairs = []
        for g in gaps:
            p = g.pair_with
            if p is None:
                continue
            if p.executed and p.values in executed:
                ref = f"#{executed[p.values][0]}"
            elif p.values in groups:
                ref = "+ " + ", ".join(x.condition.id for x in groups[p.values])
            else:
                ref = " ".join(val(x) for x in p.values)
            pairs.append((g.condition.id, ref))
        rows.append({"covers": [g.condition for g in gaps], "need": need,
                     "expect": gaps[0].expect, "pairs": pairs, "note": ""})
    return rows


def test_ref(report, test_id: str):
    """(display name, "file:line" or None, case or None) for a test id."""
    case = getattr(report, "test_cases", {}).get(test_id)
    if case is None:
        return test_id, None, None
    from .. import sources
    rel = sources.relative_to(case.file, report.source_dir) if case.file else None
    where = f"{rel or case.file}:{case.line}" if case.file else None
    return case.name, where, case
