"""Command line interface: condor run|report|check|clean|watch."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

from . import __version__, analysis, cases, runner
from . import diagnostics as dg
from .diagnostics import CondorError, Diagnostics
from .manifest import load_manifest
from .reporters import html as html_rep, json_report, terminal

FORMATS = ("terminal", "json", "html")


def _parser():
    p = argparse.ArgumentParser(prog="condor", description="MC/DC-driven development for C/C++.")
    p.add_argument("--version", action="version", version=f"condor {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    def common(sp, run_default=True):
        sp.add_argument("--manifest", help="condor manifest (default: ./condor/manifest.json)")
        sp.add_argument("--format", action="append", choices=FORMATS, dest="formats",
                        help="report format, repeatable (default: terminal)")
        sp.add_argument("--output-dir", help="where json/html reports go (default: <build>/condor/report)")
        sp.add_argument("--html-back-url", metavar="URL",
                        help="add a back link to every HTML page (relative to the report root)")
        sp.add_argument("--html-back-label", default="Back", metavar="TEXT",
                        help="text of the back link (default: Back)")
        sp.add_argument("--threshold", type=float, help="required MC/DC %% (overrides CMake THRESHOLD)")
        sp.add_argument("--since", metavar="GIT_REF", help="only decisions on lines changed since GIT_REF")
        sp.add_argument("--all", action="store_true", help="also list fully covered decisions")
        sp.add_argument("--no-run", action="store_true", help="do not run tests; use existing coverage data")
        sp.add_argument("--no-attribution", action="store_true",
                        help="skip per-test attribution (faster on large suites)")
        sp.add_argument("--color", dest="color", action="store_true", default=None)
        sp.add_argument("--no-color", dest="color", action="store_false")
        sp.add_argument("-v", "--verbose", action="store_true", help="show test output")

    common(sub.add_parser("run", help="run tests and print the MC/DC gaps"))
    common(sub.add_parser("report", help="run tests and write reports"))
    common(sub.add_parser("check", help="like run, but exit 1 if below threshold"))
    w = sub.add_parser("watch", help="rebuild and re-run on source changes")
    common(w)
    w.add_argument("--interval", type=float, default=1.0, help="polling interval in seconds")
    c = sub.add_parser("clean", help="delete coverage data")
    c.add_argument("--manifest")
    return p


def _analyze(m, args, diags):
    if not m.supported:
        raise CondorError(f"MC/DC is not supported by this toolchain:\n  {m.reason}",
                          dg.EXIT_UNSUPPORTED, dg.UNSUPPORTED_COMPILER, m.hint)
    if not args.no_run:
        runner.run_tests(m, diags, verbose=args.verbose)
    if m.backend == "gcc":
        from .backends import gcc as backend
    else:
        from .backends import llvm as backend
    used, templates = set(), []
    decisions = backend.collect(m, diags, attribution=not args.no_attribution, used=used,
                                uninstantiated=templates)
    analysis.apply_suppressions(decisions, diags)
    templates = analysis.unsuppressed_templates(templates, decisions)
    changes = None
    if args.since:
        changes = analysis.changed_lines(m.source_dir, args.since, diags)
        if changes is not None:
            decisions = analysis.filter_since(decisions, changes)
            templates = analysis.filter_templates_since(m, templates, changes)
    untested = analysis.untested_files(m, decisions, used, changes)
    threshold = args.threshold if args.threshold is not None else m.threshold
    test_cases = cases.load(m) if m.backend == "clang" else {}
    return analysis.build_report(m, decisions, diags, threshold, test_cases, untested, templates)


def _emit(report, m, args):
    formats = args.formats or ["terminal"]
    out_dir = Path(args.output_dir) if args.output_dir else m.condor_dir / "report"
    for fmt in dict.fromkeys(formats):
        if fmt == "terminal":
            sys.stdout.write(terminal.render(report, sys.stdout, args.color, args.all))
        elif fmt == "json":
            out_dir.mkdir(parents=True, exist_ok=True)
            path = out_dir / "condor-report.json"
            path.write_text(json_report.render(report, args.all), encoding="utf-8")
            print(f"[condor] JSON report: {path}", file=sys.stderr)
        elif fmt == "html":
            back = (args.html_back_url, args.html_back_label) if args.html_back_url else None
            index = html_rep.write(report, out_dir / "html", back)
            print(f"[condor] HTML report: {index}", file=sys.stderr)


def _snapshot(root: Path):
    exts = {".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp", ".hxx", ".inl", ".txt", ".cmake"}
    snap = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in ("build", "out")]
        for f in filenames:
            p = Path(dirpath) / f
            if p.suffix.lower() in exts or f == "CMakeLists.txt":
                try:
                    snap[str(p)] = p.stat().st_mtime_ns
                except OSError:
                    pass
    return snap


def _watch(m, args):
    build = [os.environ.get("CMAKE_COMMAND", "cmake"), "--build", str(m.binary_dir)]
    if m.config:
        build += ["--config", m.config]
    last = None
    prev_gaps = None
    print(f"[condor] watching {m.source_dir} (Ctrl+C to stop)", file=sys.stderr)
    try:
        while True:
            snap = _snapshot(m.source_dir)
            if snap != last:
                last = snap
                b = subprocess.run(build)
                if b.returncode != 0:
                    print("[condor] build failed; waiting for changes", file=sys.stderr)
                else:
                    diags = Diagnostics()
                    report = _analyze(m, args, diags)
                    _emit(report, m, args)
                    gaps = {(r.decision.id, g.condition.id) for f in report.files
                            for r in f.results for g in r.gaps}
                    if prev_gaps is not None:
                        fixed, new = prev_gaps - gaps, gaps - prev_gaps
                        print(f"[condor] {len(fixed)} gap(s) closed, {len(new)} new", file=sys.stderr)
                    prev_gaps = gaps
            time.sleep(args.interval)
    except KeyboardInterrupt:
        return dg.EXIT_OK


def main(argv=None) -> int:
    args = _parser().parse_args(argv)
    try:
        m = load_manifest(args.manifest)
        if args.command == "clean":
            runner.clean(m)
            print("[condor] coverage data removed", file=sys.stderr)
            return dg.EXIT_OK
        if args.command == "watch":
            return _watch(m, args)
        diags = Diagnostics()
        report = _analyze(m, args, diags)
        _emit(report, m, args)
        if args.command == "check" and not report.passed:
            return dg.EXIT_BELOW_THRESHOLD
        return dg.EXIT_OK
    except CondorError as e:
        print(f"[condor] error: {e}", file=sys.stderr)
        if e.hint:
            print(f"[condor] hint: {e.hint}", file=sys.stderr)
        return e.exit_code
