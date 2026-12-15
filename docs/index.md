---
hide:
  - navigation
  - toc
---

<div class="condor-hero" markdown>

# Condor

<p class="condor-tagline">MC/DC-driven development for C/C++</p>

Condor runs your tests and tells you **exactly which test is missing**: the inputs to use and the expected outcome.

[Get started](getting-started/quickstart.md){ .md-button .md-button--primary }
[Why MC/DC?](getting-started/why-mcdc.md){ .md-button }

</div>

<div class="condor-home" markdown>

![Condor terminal output](assets/hero-terminal.png){ .condor-shot .condor-shot--terminal }

## Three lines of CMake

```cmake
condor_setup()
condor_instrument(mylib)
condor_add_test(test_mylib)
```

```sh
cmake --build build --target condor
```

## Read it in your browser

[![Condor HTML report](assets/hero-html.png){ .condor-shot }](demo/report/files/src_overheat.cpp.html)

<div class="condor-center" markdown>
[Open the live report](demo/report/files/src_overheat.cpp.html){ .md-button .md-button--primary }
[Report overview](demo/report/index.html){ .md-button }
</div>

## Features

<div class="grid cards" markdown>

-   :material-console:{ .lg } **Terminal, HTML, JSON**

    ---

    Colored terminal output, an offline HTML report with decision graphs, and JSON for CI and AI agents.

-   :material-tools:{ .lg } **Clang & GCC**

    ---

    Clang/clang-cl ≥ 18 for exact suggestions. GCC ≥ 14 is also supported.

-   :material-monitor:{ .lg } **Linux, macOS, Windows**

    ---

    Plain CMake and ctest. Normal builds aren't affected.

-   :material-file-code:{ .lg } **Header-only libraries**

    ---

    Templates and inline code are measured where they're compiled.

</div>

</div>
