# Condor

**CONdition DecisiOn Reporter: MC/DC-driven development for C/C++.**

TDD is driven by failing tests. Condor is driven by **MC/DC gaps**. It runs your
`ctest` tests with the compiler's MC/DC instrumentation. For every decision with two or
more conditions, such as `if (a && (b || c))`, it shows which conditions haven't yet
been shown to affect the outcome on their own. It then suggests the **exact test inputs and expected
result** that would close each gap.

## In 30 seconds

```cmake title="CMakeLists.txt"
include(Condor)
condor_setup()
condor_instrument(mylib)
condor_add_test(test_auth)
```

```sh
cmake -S . -B build-mcdc -G Ninja -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ -DCONDOR_ENABLE=ON
cmake --build build-mcdc --target condor
```

```text
src/auth.c:42:7  partial  1/3 conditions
     42 |   if (a && (b || c))
  Tested vectors (2, MC/DC needs at least 4):
     #  a  b  c  -> result  tests
     1  T  F  F  -> false   test_login
     2  T  F  T  -> true    test_login
  Missing:
    • C1 `a`: add test with a=F, b=-, c=- -> false  (pairs with existing test_login: a=T, b=F, c=T -> true)
    • C2 `b`: add test with a=T, b=T, c=- -> true  (pairs with existing test_login: a=T, b=F, c=F -> false)
```

Write the two tests that Condor suggests and run the target again. The decision is now covered.

## Highlights

- **Actionable gaps**: each gap comes with the missing input vector, the expected outcome, and the existing test it pairs with.
- **Made for people and agents**: colored terminal output, a static HTML report, and a stable [JSON report](guide/reports.md#json) for CI and AI coding agents.
- **Plain CMake + ctest**: add a few lines to your project. Normal builds aren't affected.
- **Cross-platform**: Linux, macOS and Windows, with Clang/clang-cl ≥ 18 (recommended) or GCC ≥ 14.
- **CI gate**: `condor-check` fails the build when coverage is below a threshold. `--since origin/main` limits the check to the lines a pull request changed.

See [Why MC/DC: a bug that 100% coverage missed](getting-started/why-mcdc.md) for a real example.

[Install Condor](getting-started/installation.md){ .md-button .md-button--primary }
[Quickstart](getting-started/quickstart.md){ .md-button }
