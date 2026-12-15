import unittest

from condor import expr


def spans_of(text, atoms):
    out, pos = [], 0
    for a in atoms:
        s = text.index(a, pos)
        out.append((s, s + len(a)))
        pos = s + len(a)
    return out


class ExprTest(unittest.TestCase):
    def test_short_circuit_vectors(self):
        text = "a && (b || c)"
        e = expr.parse(text, spans_of(text, ["a", "b", "c"]))
        self.assertEqual(e.evaluate([False, True, True]), (False, (False, None, None)))
        self.assertEqual(e.evaluate([True, True, False]), (True, (True, True, None)))
        self.assertEqual(e.evaluate([True, False, True]), (True, (True, False, True)))
        self.assertEqual(len(e.feasible_vectors()), 4)

    def test_not_and_keywords(self):
        text = "!x and (y or not z)"
        e = expr.parse(text, spans_of(text, ["x", "y", "z"]))
        self.assertEqual(e.evaluate([False, False, False])[0], True)
        self.assertEqual(e.evaluate([True, True, True])[0], False)

    def test_condition_with_parens_inside(self):
        text = "(f(1, 2) > 0) || ok"
        e = expr.parse(text, spans_of(text, ["f(1, 2) > 0", "ok"]))
        self.assertEqual(e.evaluate([False, True]), (True, (False, True)))

    def test_graph(self):
        text = "a && (b || c)"
        entry, edges = expr.graph(expr.parse(text, spans_of(text, ["a", "b", "c"])))
        self.assertEqual(entry, 0)
        self.assertEqual(edges, {0: (1, False), 1: (True, 2), 2: (True, False)})

    def test_graph_not(self):
        text = "!a || b"
        _, edges = expr.graph(expr.parse(text, spans_of(text, ["a", "b"])))
        self.assertEqual(edges, {0: (1, True), 1: (True, False)})

    def test_unparseable(self):
        text = "a ? b : c"
        with self.assertRaises(expr.ParseError):
            expr.parse(text, spans_of(text, ["a", "b", "c"]))


if __name__ == "__main__":
    unittest.main()
