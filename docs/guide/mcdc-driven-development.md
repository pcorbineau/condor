# MC/DC-driven development

The loop is the same as in TDD. The difference is that **coverage gaps** tell you which test to write next.

1. **Write or change code.**
2. **Run Condor**: `cmake --build build-mcdc --target condor`.
3. **Read a gap**: the condition, the input vector to use, and the expected result.
4. **Write that test.** If the expected result surprises you, you've probably found a bug, or a condition that can't affect the outcome.
5. **Repeat** until the report shows `PASS`.

!!! tip "Tight loop with `watch`"
    ```sh
    cd build-mcdc
    condor watch
    ```
    `watch` checks your sources for changes, rebuilds with `cmake --build`, reruns the tests, and
    prints `N gap(s) closed, M new` after each run. To change how often it checks, use `--interval SEC` (default 1).

## Focus on what you changed

```sh
condor run --since origin/main
```

This lists only the decisions on lines that changed since `origin/main`, plus untracked files.

## When a gap can't be closed

- If the condition can never affect the outcome, the decision is probably redundant. Simplify it.
- If a condition is **infeasible**, for example the same expression appears twice, Condor finds it
  automatically and leaves it out of the percentage. See [Concepts](../concepts/mcdc.md#infeasible-conditions).
- If you deliberately accept a gap, [suppress it with a reason](suppressions.md).

## Using Condor with an AI agent

With Clang and Catch2 or GoogleTest, every tested input names the exact test case that produced it, with its `file:line`
(`test_cases` in the JSON). An agent can open that test case and extend it next to similar tests.

The JSON report is a stable machine interface (`schema_version: 1`). Every gap has
a structured `need` vector, an `expect` outcome, and a human-readable `description`. For each decision,
`suggested_tests` gives a small set of new tests that together close all of its gaps.

```sh
condor check --format json --format terminal
# -> build-mcdc/condor/report/condor-report.json, exit code 1 while below threshold
```

Example prompt:

```text
Run `cmake --build build-mcdc --target condor-report` then read
build-mcdc/condor/report/condor-report.json. For every decision in `files[].decisions[]`,
implement each entry of `suggested_tests` as a new test case in the test file that
already reaches it (`reached_by`): call the code so that each condition gets the value
in `values` (null = don't care) and assert the result equals `expect`. If a suggested
outcome contradicts the specification, stop and report it as a possible bug instead.
Repeat until `passed` is true. Never add `condor-ignore` comments without asking.
```

The agent's loop is: run `condor check --format json` → exit code `1` → read the gaps → write tests → run again,
until the exit code is `0`. Exit codes `2` and `3` are setup problems that more tests won't fix.
See [Diagnostics](../reference/diagnostics.md).
