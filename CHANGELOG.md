# Changelog

All notable changes to condor are listed here. Versions follow
[Semantic Versioning](https://semver.org/).

## 0.3.0

### Added

- Files of instrumented targets that no test uses are reported as untested.
- Decisions in included but uncalled inline functions are reported as not
  reached (Clang).
- GCC keeps uncalled inline and static functions so their decisions are
  reported, and parses the `and`, `or` and `not` operators.
- Template functions that no test instantiates are reported.
- `condor-ignore-nextline` and `condor-ignore-begin` / `condor-ignore-end`
  suppressions.

### Changed

- Diagnostics list items one per line and highlight code, in the terminal
  and in the HTML report. Hints stay plain text.

## 0.2.0

### Added

- Single-condition decisions can be measured (`DECISIONS all`).

### Changed

- Single-condition decisions are measured by default (`DECISIONS all`).

## 0.1.0

First release.

- MC/DC coverage for C/C++ with CMake (`condor_instrument`), including
  header-only libraries.
- Clang (LLVM 18-21) MC/DC exports.
- Terminal report, with missing tests as table rows.
- HTML report with a decision graph view, C/C++ syntax highlighting,
  light/dark/auto themes and an optional back link (`--html-back-url`,
  `--html-back-label`).
- Tested inputs traced to their Catch2 or GoogleTest test case, with
  popups showing the test case and the whole test file.
- Untested files reported at 0%.
- Clear failure when no MC/DC data is found (`NO_MCDC_DATA`).
- Use from CMake with `FetchContent`; releases publish a minimal tarball.
- Documentation at https://pcorbineau.github.io/condor/.
