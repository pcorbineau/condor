# Installation

The documentation is online at <https://pcorbineau.github.io/condor/>.

## Requirements

| Requirement | Version |
|---|---|
| CMake | ≥ 3.20 |
| Python | ≥ 3.9 (standard library only) |
| Compiler | Clang / clang-cl ≥ 18 (≥ 22 **recommended**) or GCC ≥ 14 |
| Coverage tools | `llvm-cov` + `llvm-profdata` matching your Clang, or `gcov` matching your GCC |

Condor looks for the LLVM tools next to the compiler, then through `xcrun` on macOS, then on
`PATH`. It also checks versioned names such as `llvm-cov-18`.

!!! warning "MSVC (`cl.exe`) is not supported"
    MSVC can't produce MC/DC data. On Windows, use clang-cl instead. See [Platforms](../guide/platforms.md).

## Get Condor

Use any of these options to make the CMake module available.

=== "Clone"

    ```sh
    git clone https://github.com/pcorbineau/condor /path/to/condor
    ```

    ```cmake title="CMakeLists.txt"
    list(APPEND CMAKE_MODULE_PATH /path/to/condor/cmake)
    include(Condor)
    ```

=== "find_package"

    ```cmake title="CMakeLists.txt"
    find_package(Condor REQUIRED)
    ```

    ```sh
    cmake -S . -B build-mcdc -DCondor_DIR=/path/to/condor/cmake -DCONDOR_ENABLE=ON
    ```

=== "FetchContent"

    ```cmake title="CMakeLists.txt"
    include(FetchContent)
    FetchContent_Declare(condor GIT_REPOSITORY https://github.com/pcorbineau/condor GIT_TAG main)
    FetchContent_MakeAvailable(condor)
    list(APPEND CMAKE_MODULE_PATH ${condor_SOURCE_DIR}/cmake)
    include(Condor)
    ```

## Command-line tool (optional)

The CMake targets (`condor`, `condor-report`, ...) work on their own. To call the CLI directly,
for example for `watch` or `--since`, install it with pip:

```sh
pip install /path/to/condor      # package name: condor-mcdc
condor --version
```

You can also run it without installing:

```sh
PYTHONPATH=/path/to/condor/src python -m condor --help
```

The CMake targets also run Condor from the checkout like this. Installing with pip includes [Pygments](https://pygments.org) for HTML syntax highlighting.
Without it, Condor uses a simpler built-in highlighter. To get the richer highlighting when running from a checkout, run `pip install pygments`.

## Install a supported compiler

=== "Linux"

    ```sh
    # Debian/Ubuntu: Clang 18+ and the matching LLVM tools
    sudo apt install clang-18 llvm-18
    # or GCC 14+
    sudo apt install gcc-14 g++-14
    ```

=== "macOS"

    Some versions of Apple Clang lack `-fcoverage-mcdc`. Condor checks this when you configure. If your version doesn't support it, use Homebrew LLVM:

    ```sh
    brew install llvm
    cmake -S . -B build-mcdc -DCMAKE_C_COMPILER=$(brew --prefix llvm)/bin/clang \
          -DCMAKE_CXX_COMPILER=$(brew --prefix llvm)/bin/clang++ -DCONDOR_ENABLE=ON
    ```

=== "Windows"

    Install the "C++ Clang tools for Windows" component of Visual Studio 2022, or LLVM from llvm.org. Then:

    ```bat
    cmake -S . -B build-mcdc -T ClangCL -DCONDOR_ENABLE=ON
    :: or
    cmake -S . -B build-mcdc -G Ninja -DCMAKE_C_COMPILER=clang-cl -DCMAKE_CXX_COMPILER=clang-cl -DCONDOR_ENABLE=ON
    ```
