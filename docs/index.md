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

![Condor terminal output](assets/hero-terminal-light.png){ .condor-shot .condor-shot--terminal .condor-light }
![Condor terminal output](assets/hero-terminal-dark.png){ .condor-shot .condor-shot--terminal .condor-dark }

## A few lines of CMake

```cmake
include(FetchContent)
FetchContent_Declare(condor GIT_REPOSITORY https://github.com/pcorbineau/condor.git GIT_TAG main)
FetchContent_MakeAvailable(condor)

condor_setup()
condor_instrument(mylib)
condor_add_test(test_mylib)
```

```sh
cmake --build build --target condor
```

## Read it in your browser

<p class="condor-kicker"><a href="demo/report/files/src_overheat.cpp.html">Live demo: click the report below and explore it ↓</a></p>

[![Condor HTML report](assets/hero-html-light.png){ .condor-shot .condor-light }](demo/report/files/src_overheat.cpp.html)
[![Condor HTML report](assets/hero-html-dark.png){ .condor-shot .condor-dark }](demo/report/files/src_overheat.cpp.html)

## Features

<div class="grid cards" markdown>

-   :material-console:{ .lg } **Terminal, HTML, JSON**

    ---

    Colored terminal output, an offline HTML report with decision graphs, and JSON for CI and AI agents.

-   :material-tools:{ .lg } **Clang & GCC**

    ---

    Clang ≥ 22 for exact suggestions. Clang 18–21 and GCC ≥ 14 are also supported.

-   :material-monitor:{ .lg } **Linux, macOS, Windows**

    ---

    Plain CMake and ctest. Normal builds aren't affected.

-   :material-file-code:{ .lg } **Header-only libraries**

    ---

    Templates and inline code are measured where they're compiled.

</div>

</div>
