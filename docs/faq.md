# FAQ & troubleshooting

??? question "Does Condor change my normal build?"
    No. Unless you configure with `-DCONDOR_ENABLE=ON`, the Condor functions do nothing (or act like a plain `add_test`).

??? question "Why are decisions with a single condition not listed?"
    For a single condition, MC/DC is the same as branch coverage. By default Condor reports decisions with two or more
    conditions; use `condor_setup(DECISIONS all)` to measure single conditions too.

??? question "`no manifest` / exit code 2"
    Run the CLI from the MC/DC build directory, or pass `--manifest <build>/condor/manifest.json`. With
    Visual Studio or Xcode, the path is `<build>/condor/<Config>/manifest.json`.

??? question "My tests ran but nothing is reported"
    Only targets listed in `condor_instrument` are measured. If your code is in headers of a regular library (templates or inline functions), add `CONSUMERS`. Also check your `EXCLUDE` patterns.

??? question "Stale results after removing tests"
    Run `cmake --build build-mcdc --target condor-clean` (or `condor clean`).

??? question "Can I use GCC?"
    Yes, with GCC ≥ 14. The report shows which conditions are covered, but has no truth tables and no "reached by" information. Use Clang ≥ 22 for exact suggestions.

??? question "It's slow on a big test suite"
    Use `--no-attribution` to skip matching coverage to individual tests, `--no-run` to re-render the existing data, or `--since` to focus on your changes.
