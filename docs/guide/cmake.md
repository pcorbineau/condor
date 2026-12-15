# CMake API

## Loading the module

```cmake
list(APPEND CMAKE_MODULE_PATH <condor>/cmake)
include(Condor)
# or: find_package(Condor) with -DCondor_DIR=<condor>/cmake
```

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
  [ON_UNSUPPORTED FATAL|WARN])    # default FATAL
```

Call it **after `project()`**. When you configure, Condor runs these checks in order:

1. compiler kind
2. compiler version
3. a compile and link test with the MC/DC flags
4. the coverage tools (`llvm-cov`/`llvm-profdata` or `gcov`)

If a check fails and `ON_UNSUPPORTED` is `FATAL`, CMake stops with an error that explains how to fix it:

```text
CMake Error at cmake/Condor.cmake (message):
  [condor] [CXX] Compiler "MSVC 19.40 (cl.exe)" does not support MC/DC coverage. Supported: Clang/clang-cl >= 18, GCC >= 14.
  Fix: Use clang-cl: cmake -T ClangCL ...   or   cmake -G Ninja -DCMAKE_C_COMPILER=clang-cl -DCMAKE_CXX_COMPILER=clang-cl ...
  Or configure with -DCONDOR_ENABLE=OFF to build without MC/DC.
```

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

```text
include/ringbuf.hpp:16:13  partial  0/2 conditions
     16 |         if (full() && !overwrite_) {
  Tested vectors (1, MC/DC needs at least 3):
     #  full()  C2  -> result  tests
     1  F       -   -> false   test_ringbuf
  Missing:
    • C1 `full()`: add test with full()=T, !overwrite_=T -> true  (pairs with existing test_ringbuf: full()=F, !overwrite_=- -> false)
    • C2 `!overwrite_`: add test with full()=T, !overwrite_=F -> false  (pairs with suggested test: full()=T, !overwrite_=T -> true)
```

The full example is in `examples/header-only`.

## `condor_add_test`

```cmake
condor_add_test(test_target [NAME name] [ARGS ...] [WORKING_DIRECTORY dir])
```

Use this instead of `add_test`. It registers a ctest test with the label `condor`. The test's
coverage profile is recorded separately, so the report can show which test reached each decision.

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
