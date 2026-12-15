# Command line

```sh
condor <command> [options]
# without installing:
PYTHONPATH=<condor>/src python -m condor <command> [options]
```

Run the CLI from the build directory, where it finds `condor/manifest.json` automatically, or pass `--manifest`.

## Commands

| Command | Description |
|---|---|
| `run` | Run the tests and print the gaps |
| `report` | Run the tests and write the reports |
| `check` | Like `run`, but exits with code `1` when coverage is below the threshold |
| `watch` | Check sources for changes, rebuild (`cmake --build`), rerun, and print `N gap(s) closed, M new`. Use `--interval SEC` to set how often it checks (default 1) |
| `clean` | Delete coverage data (accepts `--manifest`) |

## Options

These options apply to `run`, `report`, `check` and `watch`:

| Option | Description |
|---|---|
| `--manifest PATH` | Manifest path (default `./condor/manifest.json`) |
| `--format terminal\|json\|html` | Output format. You can pass it more than once. Default: `terminal` |
| `--output-dir DIR` | Output directory for reports (default `<build>/condor/report`). JSON goes to `condor-report.json`, HTML to `html/index.html` |
| `--threshold PCT` | Required MC/DC percentage. Overrides the CMake `THRESHOLD` |
| `--since GIT_REF` | Only report decisions on lines changed since `GIT_REF`, plus untracked files |
| `--all` | Also list fully covered decisions |
| `--html-back-url URL` | Adds a "← label" button to the top bar of each HTML page. A relative URL is resolved from the report root (the folder with `index.html`). Absolute URLs (`https://…`, `/…`) are used as-is |
| `--html-back-label TEXT` | Label for that button (default `Back`) |
| `--no-run` | Don't run the tests. Reuse the existing coverage data |
| `--no-attribution` | Skip matching coverage to individual tests (faster; no "reached by" information) |
| `--color` / `--no-color` | Turn colors on or off. `NO_COLOR` and `FORCE_COLOR` are also respected |
| `-v`, `--verbose` | Show test output |

## Examples

```sh
condor run                                   # quick feedback
condor run --since origin/main               # only what this branch changed
condor report --format html --format json    # write reports
condor check --threshold 90 --no-color       # CI gate
condor report --no-run --format html         # re-render without rerunning tests
```

## Exit codes

| Code | Meaning |
|---|---|
| `0` | Success |
| `1` | Coverage below the threshold (`check`), or tests failed |
| `2` | Usage or configuration error (for example, no manifest found) |
| `3` | The toolchain doesn't support MC/DC, or a required tool is missing |
