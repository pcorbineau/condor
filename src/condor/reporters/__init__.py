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
