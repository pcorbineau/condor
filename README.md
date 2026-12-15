# Condor

**CON**dition **D**ecisi**O**n **R**eporter: MC/DC-driven development for C/C++ with CMake.

Condor runs your tests with compiler MC/DC instrumentation and tells you exactly
which test cases are missing, with the inputs and the expected outcome:

```
src/access.c:13:12  partial  1/4 conditions
     13 |     return length >= 12 || (length >= 8 && has_digit && has_symbol);
  Missing:
    • C2 `length >= 8`: add test with length >= 12=F, length >= 8=T, has_digit=T, has_symbol=T -> true
      (pairs with existing test_access: length >= 12=F, length >= 8=F, has_digit=-, has_symbol=- -> false)
```

Reports come as terminal output, HTML, or JSON (for CI and AI agents).

## Quick start

```cmake
list(APPEND CMAKE_MODULE_PATH path/to/condor/cmake)
include(Condor)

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

- Clang/clang-cl ≥ 18 (recommended) or GCC ≥ 14. MSVC `cl.exe` has no MC/DC support.
- CMake ≥ 3.20, Python ≥ 3.9 (no third-party packages).
- Linux, macOS, Windows.

## Documentation

Full user guide in [`docs/`](docs/), built with [Zensical](https://zensical.org): `zensical serve`.

## License

Apache-2.0
