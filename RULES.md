# Project rules

These rules apply to everyone contributing to condor, humans and AI agents alike.

## 1. Code lives in a file with its own extension

Never embed code of one language as a string inside a file of another language.
Put it in a dedicated file with the proper extension and load it at run time
(or at configure time for CMake).

| Kind of code | Goes in | Loaded by |
|---|---|---|
| CSS | `*.css` (e.g. `src/condor/reporters/assets/report.css`) | `importlib.resources` |
| HTML markup | `*.html` templates (`src/condor/reporters/assets/templates/`) | `importlib.resources` + `string.Template` |
| JSON templates / schemas | `*.json` / `*.json.in` | `file(READ)` + `string(CONFIGURE)` in CMake, `importlib.resources` in Python |
| C/C++ probe sources used by CMake | `cmake/probes/*.c` / `*.cpp` | `file(READ)` in CMake |

Short format strings for terminal output and log messages are fine. A string that
is itself a program, stylesheet, markup or document belongs in its own file.

New asset files must be added to `[tool.setuptools.package-data]` in
`pyproject.toml` so they ship with the package.

## 2. Be concise

- Write concise code, comments, commit messages and descriptions.
- A comment must add value: explain *why*, not *what* the code already says.
- Always favor readability over cleverness.
