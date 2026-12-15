"""Rebuild a decision's boolean structure from its source text.

Condition spans (from the coverage backend) become atoms; the remaining text
must consist only of &&, ||, !, and/or/not and parentheses. Anything else
(ternaries, casts, macros...) makes the parse fail and the analysis falls
back to hints without expected outcomes.
"""

from __future__ import annotations

import itertools
import re
from typing import Optional

_OP_RE = re.compile(r"\s*(&&|\|\||!|\(|\)|\band\b|\bor\b|\bnot\b)")


class ParseError(Exception):
    pass


def tokenize(text: str, spans: list[tuple[int, int]]):
    """spans: (start, end) char offsets of each condition inside text."""
    order = sorted(range(len(spans)), key=lambda i: spans[i][0])
    tokens = []
    pos = 0
    for i in order:
        s, e = spans[i]
        if s < pos:
            raise ParseError("overlapping conditions")
        tokens += _ops(text[pos:s])
        tokens.append(("atom", i))
        pos = e
    tokens += _ops(text[pos:])
    return tokens


def _ops(chunk: str):
    out = []
    pos = 0
    while pos < len(chunk):
        if chunk[pos:].strip() == "":
            break
        m = _OP_RE.match(chunk, pos)
        if not m:
            raise ParseError(f"unexpected text {chunk[pos:].strip()!r}")
        tok = m.group(1)
        tok = {"and": "&&", "or": "||", "not": "!"}.get(tok, tok)
        out.append(("op", tok))
        pos = m.end()
    return out


class Expr:
    def __init__(self, tokens, n):
        self.tokens = tokens
        self.i = 0
        self.n = n
        self.tree = self._or()
        if self.i != len(tokens):
            raise ParseError("trailing tokens")
        seen = sorted(self._atoms(self.tree))
        if seen != list(range(n)):
            raise ParseError("conditions do not match expression atoms")

    def _peek(self):
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def _eat(self, tok):
        if self._peek() == ("op", tok):
            self.i += 1
            return True
        return False

    def _or(self):
        node = self._and()
        while self._eat("||"):
            node = ("or", node, self._and())
        return node

    def _and(self):
        node = self._unary()
        while self._eat("&&"):
            node = ("and", node, self._unary())
        return node

    def _unary(self):
        if self._eat("!"):
            return ("not", self._unary())
        if self._eat("("):
            node = self._or()
            if not self._eat(")"):
                raise ParseError("missing )")
            return node
        t = self._peek()
        if t and t[0] == "atom":
            self.i += 1
            return ("atom", t[1])
        raise ParseError(f"unexpected token {t}")

    def _atoms(self, node):
        if node[0] == "atom":
            yield node[1]
        else:
            for child in node[1:]:
                yield from self._atoms(child)

    def evaluate(self, values) -> tuple[bool, tuple]:
        """Short-circuit evaluation. Returns (result, vector) where the vector
        holds None for conditions that were not evaluated."""
        evaluated: list[Optional[bool]] = [None] * self.n

        def ev(node):
            kind = node[0]
            if kind == "atom":
                evaluated[node[1]] = values[node[1]]
                return values[node[1]]
            if kind == "not":
                return not ev(node[1])
            left = ev(node[1])
            if kind == "and":
                return ev(node[2]) if left else False
            return True if left else ev(node[2])

        r = ev(self.tree)
        return r, tuple(evaluated)

    def feasible_vectors(self, limit: int = 14) -> dict:
        """All reachable short-circuit vectors -> result."""
        if self.n > limit:
            return {}
        out = {}
        for values in itertools.product((False, True), repeat=self.n):
            r, vec = self.evaluate(values)
            out[vec] = r
        return out


def parse(text: str, spans: list[tuple[int, int]]) -> Expr:
    return Expr(tokenize(text, spans), len(spans))


def graph(e: Expr) -> tuple[object, dict]:
    """Binary decision diagram of the short-circuit evaluation.

    Returns (entry, {condition: (true_successor, false_successor)}), where a
    successor is a condition index or the outcome True/False.
    """
    edges = {}

    def build(node, on_true, on_false):
        kind = node[0]
        if kind == "atom":
            edges[node[1]] = (on_true, on_false)
            return node[1]
        if kind == "not":
            return build(node[1], on_false, on_true)
        right = build(node[2], on_true, on_false)
        if kind == "and":
            return build(node[1], right, on_false)
        return build(node[1], on_true, right)

    return build(e.tree, True, False), edges


def outcome(expr: Expr, vec) -> Optional[bool]:
    """Outcome for a (possibly partial) vector; None if undetermined."""
    vals = [bool(v) if v is not None else False for v in vec]
    r, ev = expr.evaluate(vals)
    for a, b in zip(ev, vec):
        if a is not None and b is None:
            return None
    return r
