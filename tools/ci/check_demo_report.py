"""Assert that the examples/demo JSON report has the expected MC/DC numbers.

The demo is deliberately incomplete: 2 of 8 conditions are covered. A run
that measured nothing must not look like a success.
"""

import json
import sys

report = json.load(open(sys.argv[1], encoding="utf-8"))
totals = report["totals"]
expected = {"conditions": 8, "conditions_covered": 2, "decisions": 2}
wrong = {k: totals[k] for k, v in expected.items() if totals[k] != v}
if wrong or report["passed"]:
    print(f"unexpected demo report: {totals} passed={report['passed']}")
    for d in report["diagnostics"]:
        print(f"  [{d['level']}] {d['code']}: {d['message']}")
    sys.exit(1)
print(f"demo report OK: {totals['conditions_covered']}/{totals['conditions']} conditions")
