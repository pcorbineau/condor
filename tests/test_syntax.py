import unittest
from unittest import mock

from condor import syntax
from condor.reporters import html as html_rep


def spans(lines, tokens):
    return [[(line[a:b], c) for a, b, c in toks] for line, toks in zip(lines, tokens)]


class BuiltinHighlighter(unittest.TestCase):
    """The fallback used when Pygments is not installed."""

    def test_tokens(self):
        lines = ['#include "x.h"', 'bool f(int a) { return a > 0 && ok(a); } // done',
                 '/* multi', 'line */ int n = 0x1F;', 'auto s = "a\\"b";']
        got = spans(lines, syntax.tokenize(lines))
        self.assertEqual(got[0], [('#include "x.h"', "p")])
        self.assertIn(("return", "k"), got[1])
        self.assertIn(("bool", "t"), got[1])
        self.assertIn(("ok", "f"), got[1])
        self.assertIn(("0", "n"), got[1])
        self.assertIn(("// done", "c"), got[1])
        self.assertEqual(got[2], [("/* multi", "c")])
        self.assertEqual(got[3][0], ("line */", "c"))
        self.assertIn(("0x1F", "n"), got[3])
        self.assertIn(('"a\\"b"', "s"), got[4])

    def test_fallback_without_pygments(self):
        with mock.patch.object(syntax, "_pygments_tokens", return_value=None):
            syntax.file_tokens.cache_clear()
            try:
                tokens = syntax.file_tokens(__file__)
            finally:
                syntax.file_tokens.cache_clear()
        self.assertTrue(any(tokens))


class Renderer(unittest.TestCase):
    def test_marks_nest_with_tokens(self):
        text = "return a && ok(b);"
        tokens = syntax.tokenize([text])[0]
        out = html_rep._render(text, tokens, [(7, 8, "ok", "C1: a"), (12, 17, "miss", "C2: ok(b)")])
        self.assertIn('<span class="s-k">return</span>', out)
        self.assertIn('<span class="cond miss" title="C2: ok(b)"><span class="s-f">ok</span>(b)</span>', out)
        self.assertIn("&amp;&amp;", out)


if __name__ == "__main__":
    unittest.main()
