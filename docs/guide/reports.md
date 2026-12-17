# Reports

## Terminal

--8<-- "snippets/terminal/reports-terminal.html"

- **Legend**: the line under the source lists the conditions, colored green when covered, red when missing, and dimmed when infeasible.
- **`#k` rows**: inputs that were tested, with the tests that ran them. With Catch2 or GoogleTest (Clang), each test is shown as `<case> (<file>:<line>)`. See [the overheat example](../getting-started/why-mcdc.md#step-3-fix-the-code).
- **`+ Cx` rows**: tests to add, labeled with the condition each one covers. With color, the target cell is bold red. `pairs with #1` / `pairs with + C2`
  names the other half of the pair. When one suggested test covers several conditions, it's labeled `+ C2, C3` and its pairs are listed as `C2 ↔ #1, C3 ↔ #2`.
- **Values**: `T` is shown in cyan, `F` in magenta, and `-` (not evaluated) dimmed.
- **Without color** (`--no-color`, `NO_COLOR`, or output that isn't a terminal), a caret line under the source marks each condition: `^` for covered, `x` for missing.
- Diagnostics appear in a banner at the top as `[error] CODE: message`, followed by a `hint:`.
- By default, only `partial` and `not_reached` decisions are listed. Use `--all` to list every decision.
- With GCC or Clang 18–21, there are no `#k` rows and the hints are less specific. The footer says `tested inputs unknown (GCC)` or `tested inputs not recorded by this compiler (needs Clang >= 22)`. See [Platforms](platforms.md).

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

![HTML index](../assets/html-index-light.png){ .condor-shot .condor-light }
![HTML index](../assets/html-index-dark.png){ .condor-shot .condor-dark }

### File pages

The full source, with decisions highlighted and conditions underlined in their status color. Each decision has a card, collapsed by default; click a card to open it. The **Expand all / Collapse all** button above the source opens or closes every card. It needs JavaScript and is hidden without it. A card contains these sections:

![HTML file page](../assets/html-file-light.png){ .condor-shot .condor-light }
![HTML file page](../assets/html-file-dark.png){ .condor-shot .condor-dark }

With Catch2 or GoogleTest (Clang), test case names are underlined with dots. Hover over one, or focus it with the keyboard, to open a popup:

- The header shows `file:start–end · N lines`.
- The popup shows the test case's first two lines (its name), then each line that calls the function containing the decision.
  Those lines are highlighted, with their line numbers and one line of context. Skipped lines are shown as `⋮`.
- If the test only calls the function indirectly, for example through a helper, the popup shows the first 14 lines instead.
  Condor finds the function name in the source, so this is best effort.
- The popup closes 100 ms after the pointer leaves, so you can move into it.

![Test case popup](../assets/test-case-popup-light.png){ .condor-shot .condor-light }
![Test case popup](../assets/test-case-popup-dark.png){ .condor-shot .condor-dark }

Click **⤢** to expand the popup to 90% of the window. It shows the whole test file with the test case tinted and the calling lines
highlighted, scrolled to the call. **✕** or ++escape++ closes it. Without JavaScript, the expanded window shows only the test case.

![Expanded test case](../assets/test-case-expanded-light.png){ .condor-shot .condor-light }
![Expanded test case](../assets/test-case-expanded-dark.png){ .condor-shot .condor-dark }

Source code, popups and the expanded window use C/C++ syntax highlighting. Condor uses [Pygments](https://pygments.org) when it's
installed, and a built-in highlighter otherwise.

If you host reports next to your docs or a CI dashboard, add a back link:

```sh
condor report --format html --html-back-url https://ci.example.com/job/42 --html-back-label "CI job"
```

You can [open a live example report](../demo/report/files/src_overheat.cpp.html) from the overheat example.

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
| `compiler` | `{id, version, path, compile_flags, link_flags}` | Instrumentation flags condor added |
| `source_dir` | string | |
| `threshold` | number | Required percentage |
| `passed` | bool | Whether the threshold is met and there are no errors |
| `totals` | object | `decisions`, `decisions_covered`, `conditions`, `conditions_covered`, `conditions_infeasible`, `suppressed`, `percent` |
| `diagnostics` | array | `{level: error\|warning\|info, code, message, hint?, target?}`. See [Diagnostics](../reference/diagnostics.md) |
| `test_cases` | object | Keyed by test id (`"<test> › <case>"`) → `{test, case, file, line}`. `file` is relative to `source_dir`. Present only when test cases were run separately (Clang + Catch2/GoogleTest) |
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
| `tested_vectors[]` | `{values: {C1: true, C2: null, ...}, result, tests[]}`. `null` means the condition wasn't evaluated. `tests` holds test ids |
| `vectors_known` | `false` with GCC (no vectors available) |
| `reached_by[]` | Tests that executed this decision (test ids, see `test_cases`) |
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
