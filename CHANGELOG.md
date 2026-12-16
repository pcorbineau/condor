# Changelog

All notable changes to condor are listed here. Versions follow [Semantic Versioning](https://semver.org/).

## Unreleased

### Added

- The JSON report records the instrumentation flags in `compiler.compile_flags` and `compiler.link_flags`.
- CI covers Clang 18–22 and GCC 14–15 on Linux.

## 0.3.0

### Added

- Files of instrumented targets that no test uses are reported as untested ([#7](https://github.com/pcorbineau/condor/pull/7)).
- Decisions in included but uncalled inline functions are reported as not reached (Clang) ([#7](https://github.com/pcorbineau/condor/pull/7)).
- GCC keeps uncalled inline and static functions so their decisions are reported, and parses the `and`, `or` and `not` operators ([#7](https://github.com/pcorbineau/condor/pull/7)).
- Template functions that no test instantiates are reported ([#8](https://github.com/pcorbineau/condor/pull/8)).
- `condor-ignore-nextline` and `condor-ignore-begin` / `condor-ignore-end` suppressions ([#8](https://github.com/pcorbineau/condor/pull/8)).

### Changed

- Diagnostics list items one per line and highlight code, in the terminal and in the HTML report. Hints stay plain text ([#8](https://github.com/pcorbineau/condor/pull/8)).
- Release notes include the version's changelog section.

**Full changes**: [v0.2.0...v0.3.0](https://github.com/pcorbineau/condor/compare/v0.2.0...v0.3.0)

## 0.2.0

### Added

- `DECISIONS all` measures single-condition decisions such as `if (x)` ([#5](https://github.com/pcorbineau/condor/pull/5)).

### Changed

- Single-condition decisions are measured by default (`DECISIONS all`) ([#6](https://github.com/pcorbineau/condor/pull/6)).

**Full changes**: [v0.1.0...v0.2.0](https://github.com/pcorbineau/condor/compare/v0.1.0...v0.2.0)

## 0.1.0

First release.

### Added

- MC/DC coverage for C/C++ with CMake (`condor_instrument`), including header-only libraries.
- Clang (LLVM 18-21) MC/DC exports.
- Terminal report, with missing tests as table rows.
- HTML report with a decision graph view, light/dark/auto themes and an optional back link (`--html-back-url`, `--html-back-label`).
- Clear failure when no MC/DC data is found (`NO_MCDC_DATA`).
- Untested files reported at 0%, and header-code edge cases covered ([#1](https://github.com/pcorbineau/condor/pull/1)).
- Tested inputs traced to their Catch2 or GoogleTest test case, with popups showing the test case and the whole test file; C/C++ syntax highlighting and collapsible decisions in the HTML report ([#2](https://github.com/pcorbineau/condor/pull/2), [#4](https://github.com/pcorbineau/condor/pull/4)).
- Use from CMake with `FetchContent`; `v*` tags publish a minimal tarball ([#3](https://github.com/pcorbineau/condor/pull/3), [#4](https://github.com/pcorbineau/condor/pull/4)).
- Versioned documentation at https://pcorbineau.github.io/condor/ ([#4](https://github.com/pcorbineau/condor/pull/4)).

**Full changes**: [v0.1.0](https://github.com/pcorbineau/condor/commits/v0.1.0)
