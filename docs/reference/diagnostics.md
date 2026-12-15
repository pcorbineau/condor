# Diagnostics & exit codes

Diagnostics appear in the terminal banner as `[level] CODE: message` followed by `hint:`. In JSON they're listed under
`diagnostics[]`.

| Code | Meaning | Fix |
|---|---|---|
| `CONDOR_UNSUPPORTED_COMPILER` | The compiler can't produce MC/DC data (MSVC, Clang < 18, GCC < 14, Apple Clang without `-fcoverage-mcdc`) | Use Clang/clang-cl ≥ 18 or GCC ≥ 14. See [Platforms](../guide/platforms.md) |
| `CONDOR_TOOL_MISSING` | `llvm-cov`, `llvm-profdata` or `gcov` wasn't found | Install the tools that match your compiler version (for example, `llvm-18`), or add them to `PATH` |
| `CONDOR_TOOL_FAILED` | A coverage tool returned an error | Check that the tool version matches the compiler. Run with `-v` to see the tool's output |
| `CONDOR_NO_DATA` | No coverage data was produced | Make sure tests are registered with `condor_add_test` and actually run. Run `condor-clean` and try again |
| `CONDOR_NO_MCDC_DATA` | Error (fails `condor-check`): no MC/DC decision was found. The message lists what `llvm-cov` exported and which files were skipped, e.g. `skipped: 3 not in an instrumented target (e.g. /path/x.cpp)` | Check that `condor_instrument` lists the targets that contain your code and that the code has decisions with 2+ conditions, and that `DECISIONS multi` is not hiding single-condition decisions |
| `CONDOR_TEST_NO_PROFILE` | A test produced no profile | The test may have crashed or exited without flushing (for example, with `_exit`). Check how the test exits |
| `CONDOR_TESTS_FAILED` | One or more tests failed | Fix the tests. Run with `-v` to see their output |
| `CONDOR_SOURCE_MISSING` | A source file listed in the coverage data can't be read | Run Condor on the machine and checkout where you built the code |
| `CONDOR_EXPR_UNPARSED` | Condor couldn't extract the text of a condition | This only affects how the report looks. Coverage is still correct |
| `CONDOR_SUPPRESSION_NO_REASON` | `condor-ignore` was used without a reason | Write `// condor-ignore: <reason>` |
| `CONDOR_NO_TEST_CASES` | Info: the Catch2/GoogleTest test cases of a test couldn't be listed, so it's reported as a whole executable | Results are still correct; only per-test-case details are missing. Check that the test runs, or set `FRAMEWORK none` |
| `CONDOR_NO_TEST_ATTRIBUTION` | Info: the GCC backend can't match coverage to individual tests, so the report has no "reached by" information | Use Clang if you need it. Otherwise you can ignore this diagnostic |
| `CONDOR_GIT_FAILED` | `--since` couldn't run git or resolve the ref | Fetch the ref (`git fetch origin main`; in CI, use `fetch-depth: 0`) |

## Exit codes

| Code | Meaning |
|---|---|
| `0` | Success |
| `1` | Coverage below the threshold, or tests failed |
| `2` | Usage or configuration error (for example, no manifest: run from the build dir or pass `--manifest`) |
| `3` | The toolchain doesn't support MC/DC, or a tool is missing |
