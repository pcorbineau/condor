# Reports

## Terminal

```text
condor - MC/DC report (Clang 22.1.2)

src/auth.c:42:7  partial  1/3 conditions
     42 |   if (a && (b || c))
  Tested vectors (2, MC/DC needs at least 4):
     #  a  b  c  -> result  tests
     1  T  F  F  -> false   test_login
     2  T  F  T  -> true    test_login
  Reached by: test_login
  Missing:
    • C1 `a`: add test with a=F, b=-, c=- -> false  (pairs with existing test_login: a=T, b=F, c=T -> true)
    • C2 `b`: add test with a=T, b=T, c=- -> true  (pairs with existing test_login: a=T, b=F, c=F -> false)

File        Decisions  Conditions    MC/DC
src/auth.c        0/1         1/3   33.33%
TOTAL             0/1         1/3   33.33%
FAIL: 33.33% (threshold 100%)
```

- Covered conditions are shown in **green**, missing ones in **red**, and infeasible ones dimmed.
- Column headers in the vector table show the condition text when it's 10 characters or shorter. Otherwise they show the id (`C2`, ...).
- Without color (`--no-color`, `NO_COLOR`, or a non-terminal output), a caret line under the source marks each condition: `^` for covered and `x` for missing.
- Diagnostics appear in a banner at the top as `[error] CODE: message`, followed by a `hint:`.
- By default, only `partial` and `not_reached` decisions are listed. Use `--all` to list every decision.
- With GCC, there are no tested vectors or "Reached by" lines, and the hints are less specific. See [Platforms](platforms.md).

## HTML

`--format html` (or `REPORTS html`) writes a static site with no JavaScript that works offline:

```text
<output-dir>/html/
├── index.html
├── report.css
└── files/<file>.html
```

To share it or save it as a CI artifact, copy the whole `html/` folder. `index.html` doesn't work on its own.

### Index page

Summary cards (MC/DC %, conditions, decisions, missing), PASS/FAIL, diagnostics, and a file table with coverage bars.
It follows the system's light or dark theme.

![HTML index](../assets/html-index.png)

### File pages

The full source, with decisions highlighted and conditions underlined in their status color. Each decision opens a card with these sections:

![HTML file page](../assets/html-file.png)

**Decision graph**: a binary decision diagram of the expression. Condor draws it only when it could parse the expression.

- Each node is a condition, colored green when covered, red when missing, and dimmed when infeasible.
- **T** arcs leave from the top of a node and **F** arcs from the bottom. Each arc leads to the next condition that's evaluated, or to the `true`/`false` outcome.
- **Solid green** arcs were taken by at least one test. **Dashed red** arcs were never taken. **Grey** arcs mean unknown, which is always the case with GCC.

A dashed red arc is a branch your tests never take.

**Tested inputs**: one row per input combination that ran (`#1`, `#2`, ...), with T/F/- for each condition, the outcome, and the tests that used it.

**Tests to add**: one row per suggested test. The cell for the condition it covers is highlighted. The row also shows the expected outcome and what the test pairs with:

| Pairs with | Meaning |
|---|---|
| `C1 ↔ #2` | Together with tested input #2, this test shows that C1 matters |
| `C4 ↔ + C3` | Pairs with the test suggested for C3 (add both) |

## JSON

`--format json` writes `condor-report.json`. Its format is versioned by `schema_version` (currently `1`).

### Top level

| Field | Type | Description |
|---|---|---|
| `schema_version` | int | `1` |
| `tool` | `{name, version}` | |
| `generated_at` | string | Timestamp |
| `backend` | `"clang"` \| `"gcc"` | |
| `compiler` | `{id, version, path}` | |
| `source_dir` | string | |
| `threshold` | number | Required percentage |
| `passed` | bool | Whether the threshold is met and there are no errors |
| `totals` | object | `decisions`, `decisions_covered`, `conditions`, `conditions_covered`, `conditions_infeasible`, `suppressed`, `percent` |
| `diagnostics` | array | `{level: error\|warning\|info, code, message, hint?, target?}`. See [Diagnostics](../reference/diagnostics.md) |
| `files` | array | `{path, totals, decisions[]}` |

### Decision

| Field | Description |
|---|---|
| `id` | `"file:line:col"` |
| `file`, `line`, `col`, `end_line`, `end_col` | Location |
| `text` | Source text of the decision |
| `status` | `covered`, `partial`, `not_reached`, `suppressed` |
| `suppressed_reason` | Reason from `condor-ignore`, or null |
| `conditions[]` | `{id: "C1", text, line, col, covered, infeasible}` |
| `min_tests` | Minimum number of tests that MC/DC needs (N+1) |
| `tested_vectors[]` | `{values: {C1: true, C2: null, ...}, result, tests[]}`. `null` means the condition wasn't evaluated |
| `vectors_known` | `false` with GCC (no vectors available) |
| `reached_by[]` | Tests that executed this decision |
| `gaps[]` | See below |
| `suggested_tests[]` | `{values, expect, covers: ["C1", ...]}`: a small set of new tests that closes all gaps |
| `infeasible[]` | `{condition, reason}` |

### Gap

| Field | Description |
|---|---|
| `condition`, `condition_text` | For example, `"C1"` and `"a"` |
| `need` | The input vector to test (`{C1: false, C2: null, ...}`), or `null` if unknown |
| `expect` | The expected decision outcome, or `null` |
| `pair_with` | `{values, result, executed, tests}`: the vector the new test pairs with, or `null` |
| `note` | Extra information, for example when hints are less specific with GCC |
| `description` | A sentence that people can read |

### Example

```json
{
  "schema_version": 1,
  "tool": {"name": "condor", "version": "0.1.0"},
  "backend": "clang",
  "threshold": 100,
  "passed": false,
  "totals": {"decisions": 1, "decisions_covered": 0, "conditions": 3,
             "conditions_covered": 1, "conditions_infeasible": 0,
             "suppressed": 0, "percent": 33.33},
  "diagnostics": [],
  "files": [{
    "path": "src/auth.c",
    "decisions": [{
      "id": "src/auth.c:42:7", "line": 42, "col": 7,
      "text": "a && (b || c)", "status": "partial",
      "conditions": [
        {"id": "C1", "text": "a", "covered": false, "infeasible": false},
        {"id": "C2", "text": "b", "covered": false, "infeasible": false},
        {"id": "C3", "text": "c", "covered": true,  "infeasible": false}
      ],
      "min_tests": 4,
      "vectors_known": true,
      "tested_vectors": [
        {"values": {"C1": true, "C2": false, "C3": false}, "result": false, "tests": ["test_login"]},
        {"values": {"C1": true, "C2": false, "C3": true},  "result": true,  "tests": ["test_login"]}
      ],
      "reached_by": ["test_login"],
      "gaps": [{
        "condition": "C1", "condition_text": "a",
        "need": {"C1": false, "C2": null, "C3": null}, "expect": false,
        "pair_with": {"values": {"C1": true, "C2": false, "C3": true}, "result": true,
                      "executed": true, "tests": ["test_login"]},
        "description": "add test with a=F, b=-, c=- -> false"
      }],
      "suggested_tests": [
        {"values": {"C1": false, "C2": null, "C3": null}, "expect": false, "covers": ["C1"]},
        {"values": {"C1": true, "C2": true, "C3": null}, "expect": true, "covers": ["C2"]}
      ],
      "infeasible": []
    }]
  }]
}
```
(Some fields have been left out of this example to keep it short.)
