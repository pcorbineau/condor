# Condor

**CON**dition **D**ecisi**O**n **R**eporter: MC/DC-driven development for C/C++ with CMake.

Condor runs your tests with compiler MC/DC instrumentation and tells you exactly
which test cases are missing, as the condition values and expected outcome.
Reports come as terminal output, HTML, or JSON (for CI and AI agents).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-terminal-dark.png">
  <img alt="Condor terminal output listing the missing MC/DC test cases" src="docs/assets/hero-terminal-light.png" width="760">
</picture>


## Quick start

```cmake
include(FetchContent)
FetchContent_Declare(condor
  GIT_REPOSITORY https://github.com/pcorbineau/condor.git
  GIT_TAG        main          # pin a release tag once available
  GIT_SHALLOW    TRUE)
FetchContent_MakeAvailable(condor)

condor_setup(THRESHOLD 100 REPORTS terminal json html)
condor_instrument(mylib)          # code under test
condor_add_test(test_mylib)       # instead of add_test()
```

```sh
cmake -S . -B build-mcdc -G Ninja -DCMAKE_CXX_COMPILER=clang++ -DCONDOR_ENABLE=ON
cmake --build build-mcdc --target condor        # gaps in the terminal
cmake --build build-mcdc --target condor-check  # CI gate
```

Try it on the included demo: `cd examples/demo && cmake --preset mcdc && cmake --build --preset mcdc`.

## Requirements

- Clang/clang-cl ≥ 18 (≥ 22 recommended) or GCC ≥ 14. MSVC `cl.exe` has no MC/DC support.
- CMake ≥ 3.20, Python ≥ 3.9 (no third-party packages; Pygments optional for richer HTML highlighting).
- Linux, macOS, Windows.

## Documentation

**Documentation: https://pcorbineau.github.io/condor/** (sources in [`docs/`](docs/), built with [Zensical](https://zensical.org)).

## License

MIT
