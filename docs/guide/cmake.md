# CMake API

## Loading the module

```cmake
include(FetchContent)
FetchContent_Declare(condor
  GIT_REPOSITORY https://github.com/pcorbineau/condor.git
  GIT_TAG        main          # pin a release tag once available
  GIT_SHALLOW    TRUE)
FetchContent_MakeAvailable(condor)
```

Other options, such as `add_subdirectory`, `find_package(Condor)` and `include(Condor)`, are described in [Installation](../getting-started/installation.md#get-condor).

## `CONDOR_ENABLE`

All Condor features are **off** unless you configure with `-DCONDOR_ENABLE=ON`. When it's off:

- `condor_setup` and `condor_instrument` do nothing.
- `condor_add_test` acts like a plain `add_test`.

## `condor_setup`

```cmake
condor_setup(
  [THRESHOLD 100]                 # % of conditions required by condor-check (default 100)
  [COMPILER auto|clang|gcc]       # default auto
  [EXCLUDE "third_party/*" ...]   # globs on paths relative to the source dir
  [REPORTS terminal json html]    # formats written by condor-report (default terminal)
  [DECISIONS all|multi]           # multi: skip single-condition decisions (default all)
  [TEMPLATES source|clang_ast|off]  # how uninstantiated templates are found (default source)
  [ON_UNSUPPORTED FATAL|WARN])    # default FATAL
```

Call it **after `project()`**. When you configure, Condor runs these checks in order:

1. compiler kind
2. compiler version
3. a compile and link test with the MC/DC flags
4. the coverage tools (`llvm-cov`/`llvm-profdata` or `gcov`)

If a check fails and `ON_UNSUPPORTED` is `FATAL`, CMake stops with an error that explains how to fix it:

--8<-- "snippets/terminal/cmake-unsupported.html"

With `WARN`, CMake prints a warning and registers the tests without instrumentation. The Condor
targets then exit with code `3` and print the reason.

## `condor_instrument`

```cmake
condor_instrument(<target>... [CONSUMERS])
```

The report only includes files that belong to the listed targets: their sources and their interface include
directories. Decisions in test files never appear.

- **INTERFACE (header-only) libraries** are detected automatically. The code in their headers is compiled into the targets
  that use them, such as test executables, so Condor instruments those targets instead.
- **`CONSUMERS`** applies the same treatment to a regular library whose headers define templates or inline functions.

### Header-only libraries

```cmake
add_library(ringbuf INTERFACE)
target_include_directories(ringbuf INTERFACE include)
condor_instrument(ringbuf)

add_executable(test_ringbuf tests/test_ringbuf.cpp)
target_link_libraries(test_ringbuf PRIVATE ringbuf)
condor_add_test(test_ringbuf)
```

--8<-- "snippets/terminal/header-only.html"

The full example is in `examples/header-only`.

### Single-condition decisions

By default a single condition such as `if (n % 5 == 0)` is measured too: it needs a test where it is
true and one where it is false. This catches code that never runs, like the last `return` here, even
when every `&&` and `||` decision is covered.

To measure only decisions with two or more conditions, use `DECISIONS multi`:

```cmake
condor_setup(THRESHOLD 100 DECISIONS multi)
```

--8<-- "snippets/terminal/single-conditions.html"

Branches expanded from macros are skipped. The full example is in `examples/single-conditions`.

### Template functions

The compiler emits no code, and so no coverage data, for a template function that no test instantiates.
Condor finds the template functions of the instrumented targets (function templates, members of class
templates, generic lambdas) and reports those with no emitted code:

- the warning `CONDOR_UNINSTANTIATED_TEMPLATE` lists them, and `condor-check` fails;
- their decisions are reported as not reached;
- the JSON report lists them per file in `uninstantiated_templates`.

`TEMPLATES` selects how template functions are found:

| Value | Finder |
|---|---|
| `source` (default) | A fast scan of the source files. Heuristic: misses generic lambdas and code hidden by macros |
| `clang_ast` | Clang parses every translation unit of `compile_commands.json` (`-ast-dump=json`). Exact, also with GCC builds, but **slow** (about a second per translation unit, on every run): CMake and every run print a warning. Needs a Ninja or Makefile generator |
| `off` | Templates are not checked |

To accept an unused template on purpose, see [Suppressions](suppressions.md).

## `condor_add_test`

```cmake
condor_add_test(test_target [NAME name] [ARGS ...] [WORKING_DIRECTORY dir]
                [FRAMEWORK catch2|gtest|none])
```

Use this instead of `add_test`. It registers a ctest test with the label `condor`. The test's
coverage profile is recorded separately, so the report can show which test reached each decision.

**Test cases (Clang):** Catch2 and GoogleTest are detected from the target's link libraries: anything containing `Catch2`,
or `GTest::gtest`, `gtest_main`, `gmock`, and similar. Condor lists the test cases and runs each one on its own
with its own coverage profile. Reports then name tests `<ctest test> › <case>` and show each case's `file:line`.
This costs one process per test case. Use `FRAMEWORK` to override detection, or `FRAMEWORK none` to run the executable as a whole.

With GCC, with plain executables, or if listing the test cases fails, the whole executable counts as one test
(see `CONDOR_NO_TEST_CASES`).

## Targets

| Target | What it does |
|---|---|
| `condor` | Builds the tests, runs them, and prints the terminal report |
| `condor-report` | Writes every format in `REPORTS` to `<build>/condor/report/` |
| `condor-check` | CI gate: prints the terminal report (and JSON if `json` is in `REPORTS`). Fails if coverage is below `THRESHOLD`, if tests fail, or on errors |
| `condor-clean` | Deletes the collected coverage data |

These targets build the test executables and instrumented targets automatically.

## Build directory layout

```text
<build>/condor/
├── manifest.json     # read by the CLI
├── profiles/         # raw coverage data
└── report/           # condor-report.json, html/index.html
```

With multi-config generators (Visual Studio, Xcode), each configuration has its own manifest:
`<build>/condor/<Config>/manifest.json`.

## Presets

Use a dedicated preset so MC/DC builds stay separate from your normal builds:

```json title="CMakePresets.json"
{
  "version": 3,
  "configurePresets": [
    {
      "name": "mcdc",
      "generator": "Ninja",
      "binaryDir": "${sourceDir}/build-mcdc",
      "cacheVariables": {
        "CMAKE_BUILD_TYPE": "Debug",
        "CMAKE_C_COMPILER": "clang",
        "CMAKE_CXX_COMPILER": "clang++",
        "CONDOR_ENABLE": "ON"
      }
    }
  ],
  "buildPresets": [
    { "name": "mcdc", "configurePreset": "mcdc", "targets": ["condor"] }
  ]
}
```

```sh
cmake --preset mcdc
cmake --build --preset mcdc
```
