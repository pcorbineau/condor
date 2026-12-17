import json
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from condor import analysis
from condor.diagnostics import Diagnostics
from condor.model import Condition, Decision
from condor.reporters import html as html_rep, json_report, terminal

FIXTURE = Path(__file__).parent / "fixtures" / "decisions.c"
SCHEMA = Path(__file__).parents[1] / "src" / "condor" / "schema" / "condor-report.schema.json"


def three_decision():
    # `a && (b || c)` on line 4, columns are 1-based byte columns.
    line = 4
    text = FIXTURE.read_text().splitlines()[line - 1]
    col = text.index("a &&") + 1
    conds = [Condition(0, "a", line, col), Condition(1, "b", line, col + 6),
             Condition(2, "c", line, col + 11)]
    d = Decision("decisions.c", str(FIXTURE), line, col, line, col + 13, conds, text="a && (b || c)")
    d.cond_spans = [(line, c.col, line, c.col + 1) for c in conds]
    return d


def coupled_decision():
    line = 9
    text = FIXTURE.read_text().splitlines()[line - 1]
    s1 = text.index("x > 0") + 1
    s2 = text.index("x > 0", s1) + 1
    conds = [Condition(0, "x > 0", line, s1), Condition(1, "x > 0", line, s2)]
    d = Decision("decisions.c", str(FIXTURE), line, s1 - 1, line, s2 + 6, conds)
    d.cond_spans = [(line, s1, line, s1 + 5), (line, s2, line, s2 + 5)]
    return d


def cast_decision():
    # `(int)a && b`: the cast is not part of the boolean model.
    line = 14
    text = FIXTURE.read_text().splitlines()[line - 1]
    col = text.index("(int)a") + 1
    a, b = col + 5, text.index("b;") + 1
    conds = [Condition(0, "a", line, a), Condition(1, "b", line, b)]
    d = Decision("decisions.c", str(FIXTURE), line, col, line, b + 1, conds)
    d.cond_spans = [(line, a, line, a + 1), (line, b, line, b + 1)]
    return d


class FakeManifest:
    compiler = {"id": "Clang", "version": "test"}
    backend = "clang"
    source_dir = FIXTURE.parent


class AnalysisTest(unittest.TestCase):
    def test_pairs(self):
        self.assertTrue(analysis.is_pair((True, False, None), (False, None, None), 0))
        self.assertFalse(analysis.is_pair((True, False, True), (True, True, False), 1))

    def test_full_coverage(self):
        d = three_decision()
        for vec, res in [((True, True, None), True), ((False, None, None), False),
                         ((True, False, False), False), ((True, False, True), True)]:
            d.add_vector(vec, res, "t")
        r = analysis.analyze(d)
        self.assertEqual(r.covered, [True, True, True])
        self.assertEqual(r.status, "covered")
        self.assertEqual(r.gaps, [])

    def test_gap_suggestions_pair_with_executed(self):
        d = three_decision()
        d.add_vector((True, False, False), False, "t1")
        d.add_vector((True, False, True), True, "t2")
        r = analysis.analyze(d)
        self.assertEqual(r.covered, [False, False, True])
        by_cond = {g.condition.id: g for g in r.gaps}
        self.assertEqual(set(by_cond), {"C1", "C2"})
        g = by_cond["C1"]
        self.assertEqual(g.need, (False, None, None))
        self.assertFalse(g.expect)
        self.assertTrue(g.pair_with.executed)
        self.assertEqual(g.pair_with.tests, ["t2"])
        # Applying every suggestion must reach full coverage.
        for s in r.suggestions:
            d.add_vector(s.values, s.expect, "new")
        self.assertEqual(analysis.analyze(d).status, "covered")

    def test_not_reached_gets_full_suggestion_set(self):
        d = three_decision()
        r = analysis.analyze(d)
        self.assertEqual(r.status, "not_reached")
        for s in r.suggestions:
            d.add_vector(s.values, s.expect, "new")
        self.assertEqual(analysis.analyze(d).status, "covered")
        self.assertLessEqual(len(r.suggestions), 4)

    def test_coupled_condition_is_infeasible(self):
        d = coupled_decision()
        d.add_vector((True, True), True, "t")
        d.add_vector((False, None), False, "t")
        r = analysis.analyze(d)
        self.assertIn(1, r.infeasible)
        self.assertEqual(r.status, "covered")

    def test_coupling_key(self):
        self.assertEqual(analysis.coupling_key("x>0"), analysis.coupling_key("x  > 0"))
        self.assertNotEqual(analysis.coupling_key("x >= 0"), analysis.coupling_key("x > 0"))
        for t in ("f(x) > 0", "x++ > 0", "--x", "(x = y)", "x += 1"):
            self.assertIsNone(analysis.coupling_key(t), t)
        self.assertIsNotNone(analysis.coupling_key("(x == y) && !z"))

    def test_coupled_whitespace_and_suggestions(self):
        d = coupled_decision()
        d.conditions[1].text = "x>0"
        d.add_vector((False, None), False, "t")
        r = analysis.analyze(d)
        self.assertIn(1, r.infeasible)
        self.assertTrue(r.suggestions)
        for s in r.suggestions:
            self.assertNotIn(s.values, [(True, False), (False, True)])

    def test_side_effect_not_coupled(self):
        d = coupled_decision()
        for c in d.conditions:
            c.text = "f(x)"
        d.add_vector((True, True), True, "t")
        d.add_vector((False, None), False, "t")
        self.assertNotIn(1, analysis.analyze(d).infeasible)

    def test_every_atom_has_a_pair(self):
        # Without coupling, the "masked by structure" check never fires.
        import itertools
        from condor import expr as expr_mod

        def shapes(n):
            if n == 1:
                yield "x"
                yield "!x"
                return
            for k in range(1, n):
                for l, r in itertools.product(list(shapes(k)), list(shapes(n - k))):
                    for op in ("&&", "||"):
                        yield f"({l} {op} {r})"
                        yield f"!({l} {op} {r})"

        for n in range(1, 5):
            for shape in shapes(n):
                text, spans = "", []
                for ch in shape:
                    if ch == "x":
                        spans.append((len(text), len(text) + 1))
                    text += ch
                feasible = expr_mod.parse(text, spans).feasible_vectors()
                for i in range(n):
                    self.assertTrue(any(analysis._pair_ok(u, ru, v, rv, i)
                                        for u, ru in feasible.items() for v, rv in feasible.items()),
                                    (shape, i))

    def test_coupling_masks_condition(self):
        # `a || (b && a)`: with both `a` equal, `b` never flips the outcome.
        from condor import expr as expr_mod
        ex = expr_mod.parse("a || (b && a)", [(0, 1), (6, 7), (11, 12)])
        d = Decision("x.c", "x.c", 1, 1, 1, 13,
                     [Condition(0, "a", 1, 1), Condition(1, "b", 1, 7), Condition(2, "a", 1, 12)])
        d.add_vector((True, None, None), True, "t")
        with mock.patch.object(analysis, "build_expr", return_value=ex):
            r = analysis.analyze(d)
        self.assertIn("masked", r.infeasible[1])

    def _expr_codes(self, d):
        d.add_vector((False, None) + (None,) * (len(d.conditions) - 2), False, "t")
        report = analysis.build_report(FakeManifest, [d], Diagnostics(), 100)
        return {x.code: x for x in report.diagnostics}

    def test_unsupported_syntax_diagnostic(self):
        d = cast_decision()
        self.assertIsNone(analysis.build_expr(d))
        diag = self._expr_codes(d)["CONDOR_EXPR_UNSUPPORTED"]
        self.assertEqual(diag.items, [(d.id, None)])
        self.assertTrue(diag.hint)

    def test_too_many_conditions_diagnostic(self):
        old = analysis.FEASIBLE_LIMIT
        analysis.FEASIBLE_LIMIT = 2
        try:
            codes = self._expr_codes(three_decision())
        finally:
            analysis.FEASIBLE_LIMIT = old
        self.assertIn("CONDOR_EXPR_TOO_MANY_CONDITIONS", codes)
        self.assertNotIn("CONDOR_EXPR_UNSUPPORTED", codes)

    def test_no_expr_diagnostic_when_modelled(self):
        codes = self._expr_codes(three_decision())
        self.assertFalse({"CONDOR_EXPR_TOO_MANY_CONDITIONS", "CONDOR_EXPR_UNSUPPORTED"} & set(codes))

    def test_reports_render(self):
        d = three_decision()
        d.add_vector((True, False, False), False, "t1")
        diags = Diagnostics()
        diags.warning("CONDOR_TEST_NO_PROFILE", "demo", hint="h")
        report = analysis.build_report(FakeManifest, [d], diags, 100)
        self.assertFalse(report.passed)
        out = terminal.render(report, color=False)
        self.assertIn("+ C", out)
        self.assertIn("FAIL", out)
        data = json.loads(json_report.render(report))
        self.assertEqual(data["schema_version"], 1)
        self.assertEqual(data["files"][0]["decisions"][0]["status"], "partial")
        self._validate(data)
        with tempfile.TemporaryDirectory() as tmp:
            index = html_rep.write(report, Path(tmp))
            self.assertTrue((Path(tmp) / "report.css").is_file())
            page = (Path(tmp) / "files" / "decisions.c.html").read_text()
            self.assertIn('class="cond miss"', page)
            self.assertIn('<svg class="bdd"', page)
            self.assertIn('class="edge missed"', page)
            self.assertIn("report.css", index.read_text())
            self.assertNotIn('class="back"', page)
            html_rep.write(report, Path(tmp), ("docs/index.html", "Docs"))
            page = (Path(tmp) / "files" / "decisions.c.html").read_text()
            self.assertIn('href="../docs/index.html"', page)
            self.assertIn('href="docs/index.html"', index.read_text())

    def _validate(self, data):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("jsonschema not installed")
        jsonschema.validate(data, json.loads(SCHEMA.read_text()))


if __name__ == "__main__":
    unittest.main()


class SuppressionTest(unittest.TestCase):
    def test_markers(self):
        """condor-ignore (same line only), -nextline and -begin/-end, like clang-tidy's NOLINT."""
        from condor import sources
        src = "\n".join([
            "if (a && b) {}  // condor-ignore: same line",          # 1
            "// condor-ignore-nextline: next line",                 # 2
            "if (a && b) {}",                                       # 3
            "if (a && b) {}",                                       # 4
            "// condor-ignore-begin: block",                        # 5
            "if (a && b) {}",                                       # 6
            "if (a && b) {}",                                       # 7
            "// condor-ignore-end",                                 # 8
            "if (a && b) {}",                                       # 9
            "// condor-ignore-nextline",                            # 10
            "if (a && b) {}",                                       # 11
            "// condor-ignore: own line only",                      # 12
            "if (a && b) {}",                                       # 13
        ]) + "\n"
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "s.cpp")
            Path(path).write_text(src)
            got = {ln: sources.suppression(path, ln, ln) for ln in (1, 3, 4, 6, 7, 9, 11)}
            self.assertEqual(got[1], (True, "same line"))
            self.assertEqual(got[3], (True, "next line"))
            self.assertEqual(got[4], (False, None))
            self.assertEqual(got[6], (True, "block"))
            self.assertEqual(got[7], (True, "block"))
            self.assertEqual(got[9], (False, None))
            self.assertEqual(got[11], (True, None))
            self.assertEqual(sources.suppression(path, 13, 13), (False, None))
            self.assertEqual(sources.suppression(path, 7, 9), (False, None))
