# Platforms & compilers

| Compiler | Supported | Tested inputs | Per-test attribution | Gap suggestions |
|---|---|---|---|---|
| Clang ≥ 18 (Linux, macOS) | ✅ recommended | ✅ | ✅ | Exact |
| clang-cl ≥ 18 (Windows) | ✅ recommended | ✅ | ✅ | Exact |
| GCC ≥ 14 (`-fcondition-coverage`) | ✅ | ❌ | ❌ | Less specific |
| Apple Clang | Only if it supports `-fcoverage-mcdc` | ✅ | ✅ | Exact |
| MSVC `cl.exe` | ❌ | | | |

## GCC limitations

GCC only reports whether each condition was shown to work independently, as a true and a false flag. It doesn't
record which input combinations the tests used. As a result, the report has no truth table (`vectors_known: false`), no
list of tests per input, and less specific hints. For the best feedback, use Clang.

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

```text
[condor] [CXX] Compiler "MSVC 19.40 (cl.exe)" does not support MC/DC coverage. Supported: Clang/clang-cl >= 18, GCC >= 14.
  Fix: Use clang-cl: cmake -T ClangCL ...   or   cmake -G Ninja -DCMAKE_C_COMPILER=clang-cl -DCMAKE_CXX_COMPILER=clang-cl ...
  Or configure with -DCONDOR_ENABLE=OFF to build without MC/DC.
```

With `ON_UNSUPPORTED WARN`, the build continues without instrumentation and the Condor targets exit with code `3`
(`CONDOR_UNSUPPORTED_COMPILER`).
