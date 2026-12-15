# Continuous integration

Use the `condor-check` target as the gate. It fails if coverage is below `THRESHOLD`, if any test fails, or on errors.
Add `json` and `html` to `REPORTS` to get artifacts you can save:

```cmake
condor_setup(THRESHOLD 100 REPORTS terminal json html)
```

## GitHub Actions

```yaml title=".github/workflows/mcdc.yml"
name: mcdc
on: [push, pull_request]
jobs:
  mcdc:
    strategy:
      fail-fast: false
      matrix:
        include:
          - os: ubuntu-24.04
            cc: clang-18
            cxx: clang++-18
          - os: ubuntu-24.04
            cc: gcc-14
            cxx: g++-14
          - os: macos-14
            cc: brew-llvm
          - os: windows-2022
            cc: clang-cl
            cxx: clang-cl
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v4
        with: { fetch-depth: 0 }
      - name: macOS compiler
        if: runner.os == 'macOS'
        run: |
          brew install llvm ninja
          echo "CC=$(brew --prefix llvm)/bin/clang"    >> $GITHUB_ENV
          echo "CXX=$(brew --prefix llvm)/bin/clang++" >> $GITHUB_ENV
      - name: Linux/Windows compiler
        if: runner.os != 'macOS'
        shell: bash
        run: |
          echo "CC=${{ matrix.cc }}"   >> $GITHUB_ENV
          echo "CXX=${{ matrix.cxx }}" >> $GITHUB_ENV
      - uses: ilammy/msvc-dev-cmd@v1
        if: runner.os == 'Windows'
      - name: Configure
        run: cmake -S . -B build-mcdc -G Ninja -DCONDOR_ENABLE=ON
      - name: MC/DC gate
        run: cmake --build build-mcdc --target condor-check
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: mcdc-${{ matrix.os }}-${{ matrix.cc }}
          path: build-mcdc/condor/report/
```

!!! note
    `condor-check` writes the JSON report but not HTML. To publish the HTML report too, add a step
    `cmake --build build-mcdc --target condor-report` (or `condor report --no-run --format html`) with `if: always()`.
    The HTML report is a folder (`html/index.html`, `html/report.css`, `html/files/`). Upload the whole folder.
    The artifact above already does this, because it uploads all of `build-mcdc/condor/report/`.

## Only check what a pull request changes

On an existing code base, start by gating only the lines that each pull request touches:

```sh
cd build-mcdc
condor check --since origin/main --format terminal --format json
```

This needs a full git history (`fetch-depth: 0`) so that `origin/main` can be resolved. If it can't be resolved,
you get `CONDOR_GIT_FAILED`.

## Exit codes in CI

`1` means "write more tests". `2` and `3` mean the setup is broken. See [Diagnostics](../reference/diagnostics.md).
