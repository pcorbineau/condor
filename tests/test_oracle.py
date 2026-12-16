"""Randomized check of analysis.analyze against a brute-force MC/DC reference."""

import itertools
import random
import unittest
from unittest import mock

from condor import analysis, expr as expr_mod
from condor.model import Condition, Decision


def rand_tree(rng, atoms):
    if len(atoms) == 1:
        node = ("atom", atoms[0])
    else:
        k = rng.randrange(1, len(atoms))
        node = (rng.choice(("and", "or")), rand_tree(rng, atoms[:k]), rand_tree(rng, atoms[k:]))
    return ("not", node) if rng.random() < 0.25 else node


def render(node, out, spans):
    kind = node[0]
    if kind == "atom":
        s = sum(map(len, out))
        out.append(f"c{node[1]}")
        spans[node[1]] = (s, s + len(out[-1]))
    elif kind == "not":
        out.append("!(")
        render(node[1], out, spans)
        out.append(")")
    else:
        out.append("(")
        render(node[1], out, spans)
        out.append(" && " if kind == "and" else " || ")
        render(node[2], out, spans)
        out.append(")")


def ref_eval(node, vals, seen):
    kind = node[0]
    if kind == "atom":
        seen[node[1]] = vals[node[1]]
        return vals[node[1]]
    if kind == "not":
        return not ref_eval(node[1], vals, seen)
    left = ref_eval(node[1], vals, seen)
    if kind == "and":
        return left and ref_eval(node[2], vals, seen)
    return left or ref_eval(node[2], vals, seen)


def ref_vectors(tree, n):
    out = {}
    for vals in itertools.product((False, True), repeat=n):
        seen = [None] * n
        r = ref_eval(tree, vals, seen)
        out[tuple(seen)] = r
    return out


def ref_pair(u, ru, v, rv, i):
    return (u[i] is not None and v[i] is not None and u[i] != v[i] and ru != rv
            and all(j == i or a == b or a is None or b is None
                    for j, (a, b) in enumerate(zip(u, v))))


def ref_covered(vecs, i):
    return any(ref_pair(u, ru, v, rv, i) for u, ru in vecs.items() for v, rv in vecs.items())


class OracleTest(unittest.TestCase):
    def test_random_decisions(self):
        rng = random.Random(1234)
        for _ in range(1000):
            n = rng.randint(1, 7)
            perm = list(range(n))
            rng.shuffle(perm)
            tree = rand_tree(rng, perm)
            parts, spans = [], [None] * n
            render(tree, parts, spans)
            text = "".join(parts)
            feasible = ref_vectors(tree, n)
            executed = {v: r for v, r in feasible.items() if rng.random() < 0.4}
            conds = [Condition(i, f"C{i}", 1, 1) for i in range(n)]
            d = Decision("f.c", "f.c", 1, 1, 1, 1, conds, text=text)
            for v, r in executed.items():
                d.add_vector(v, r, "t")
            ex = expr_mod.parse(text, spans)
            with self.subTest(text=text, executed=executed), \
                    mock.patch.object(analysis, "build_expr", return_value=ex):
                self.check(analysis.analyze(d), n, feasible, executed)

    def check(self, res, n, feasible, executed):
        self.assertEqual(res.covered, [ref_covered(executed, i) for i in range(n)])
        self.assertEqual(set(res.infeasible),
                         {i for i in range(n) if not ref_covered(feasible, i)} - {
                             i for i in range(n) if res.covered[i]})
        pool = dict(executed)
        for s in res.suggestions:
            self.assertEqual(feasible.get(s.values), s.expect)
            pool[s.values] = s.expect
        missing = [i for i in range(n) if not res.covered[i] and i not in res.infeasible]
        self.assertEqual([g.condition.index for g in res.gaps], missing)
        for g in res.gaps:
            i = g.condition.index
            self.assertEqual(feasible.get(g.need), g.expect)
            self.assertIsNotNone(g.pair_with)
            self.assertEqual(pool.get(g.pair_with.values), g.pair_with.result)
            self.assertIn(g.need, pool)
            self.assertTrue(ref_pair(g.need, g.expect, g.pair_with.values, g.pair_with.result, i))
        # Running the suggestions covers every gap.
        self.assertTrue(all(ref_covered(pool, i) for i in missing))


if __name__ == "__main__":
    unittest.main()
