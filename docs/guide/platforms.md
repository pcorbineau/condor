# Platforms & compilers

| Compiler | Supported | Tested inputs | Per-test attribution | Gap suggestions |
|---|---|---|---|---|
| Clang ≥ 22 (Linux, macOS) | ✅ recommended | ✅ | ✅ | Exact |
| clang-cl ≥ 22 (Windows) | ✅ recommended | ✅ | ✅ | Exact |
| Clang / clang-cl 18–21 | ✅ | ❌ | ✅ | Less specific |
| GCC ≥ 14 (`-fcondition-coverage`) | ✅ | ❌ | ❌ | Less specific |
| Apple Clang | Only if it supports `-fcoverage-mcdc` | Depends on its LLVM version (≥ 22) | ✅ | Exact if tested inputs are available |
| MSVC `cl.exe` | ❌ | | | |

## GCC and Clang 18–21 limitations

GCC and Clang 18–21 only report, for each condition, whether it was shown to affect the outcome on its own, as a true flag and a false flag. They don't
export which input combinations the tests used. As a result, the report has no "Tested inputs" table (`vectors_known: false`), and
its hints are less specific. Condor still computes coverage and suggests tests. The terminal footer says
`tested inputs unknown (GCC)` or `tested inputs not recorded by this compiler (needs Clang >= 22)`. With GCC there's also no
per-test attribution. For the best feedback, use Clang ≥ 22.

## Windows

MSVC `cl.exe` can't produce MC/DC data. Use clang-cl instead:

=== "Visual Studio generator"

    ```bat
    cmake -S . -B build-mcdc -T ClangCL -DCONDOR_ENABLE=ON
    cmake --build build-mcdc --config Debug --target condor
    ```

=== "Ninja"

    ```bat
    cmake -S . -B build-mcdc -G Ninja -DCMAKE_C_COMPILER=clang-cl -DCMAKE_CXX_COMPILER=clang-cl -DCONDOR_ENABLE=ON
    cmake --build build-mcdc --target condor
    ```

Run Ninja builds from a Developer Command Prompt. Visual Studio is a multi-config generator, so the manifest is at
`build-mcdc/condor/<Config>/manifest.json`. Pass that path to the CLI with `--manifest`.

## macOS

Condor checks whether Apple Clang supports `-fcoverage-mcdc`. If it doesn't, configuration fails with a hint to use Homebrew LLVM:

```sh
brew install llvm
cmake -S . -B build-mcdc -DCMAKE_C_COMPILER=$(brew --prefix llvm)/bin/clang \
  -DCMAKE_CXX_COMPILER=$(brew --prefix llvm)/bin/clang++ -DCONDOR_ENABLE=ON
```

The LLVM tools are found next to the compiler, through `xcrun`, or on `PATH`.

## Unsupported compiler messages

By default (`ON_UNSUPPORTED FATAL`), configuration stops with an error that explains how to fix it:

--8<-- "snippets/terminal/cmake-unsupported.html"

With `ON_UNSUPPORTED WARN`, the build continues without instrumentation and the Condor targets exit with code `3`
(`CONDOR_UNSUPPORTED_COMPILER`).
