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

## 3. Docs and visuals

1. **Light and dark for everything visual.** Every screenshot comes as a
   `-light`/`-dark` pair, shown with `.condor-light`/`.condor-dark`. Every new
   page or report style must work in both themes.
2. **One palette.** Colors are only defined in `palette.css` (`--condor-*`).
   Report CSS, docs CSS and tools reference those variables, never hard-coded colors.
3. **Real output only.** Every output shown in the docs (terminal, HTML, JSON)
   comes from an actual run of a project in `examples/`. Never hand-write or
   edit program output; when a platform can't run here, say so.
4. **Output is a preview, code is copyable.** Program output goes in a terminal
   preview (`tools/docs/terminals.py`). Anything the user may type or paste
   stays in a code block.
5. **Docs follow the code.** A change to the CLI, CMake API, report format or
   diagnostics updates the docs in the same change.

## 4. Code and behavior

1. **No new runtime dependencies.** The tool stays Python standard library only
   and reports work offline. Exception: Pygments for C/C++ highlighting in the
   HTML report, and it stays optional (a built-in highlighter takes over). JavaScript is only for optional extras (like the
   theme toggle); everything must still work without it.
2. **Every feature has an example and a test.** A user-facing feature ships with
   a runnable case in `examples/` and an automated test (unit or end-to-end).
3. **Stable JSON.** Changing the JSON report updates
   `condor-report.schema.json`; breaking changes bump `schema_version`.
4. **Every diagnostic is actionable.** Each error or warning has a `CONDOR_*`
   code, a one-line message and a `hint` saying how to fix it, and is listed in
   the diagnostics reference.
5. **Cross-platform by default.** Use `pathlib`, pass commands as argument lists
   (no shell), never hard-code `/` or Linux-only tools. In CMake, use
   `cmake_path` and generator expressions for per-configuration paths.
