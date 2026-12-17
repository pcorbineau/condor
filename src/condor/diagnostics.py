"""Diagnostics and exit codes."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Optional

EXIT_OK = 0
EXIT_BELOW_THRESHOLD = 1
EXIT_USAGE = 2
EXIT_UNSUPPORTED = 3

# Diagnostic codes
UNSUPPORTED_COMPILER = "CONDOR_UNSUPPORTED_COMPILER"
TOOL_MISSING = "CONDOR_TOOL_MISSING"
TOOL_FAILED = "CONDOR_TOOL_FAILED"
NO_DATA = "CONDOR_NO_DATA"
NO_MCDC_DATA = "CONDOR_NO_MCDC_DATA"
TEST_NO_PROFILE = "CONDOR_TEST_NO_PROFILE"
TESTS_FAILED = "CONDOR_TESTS_FAILED"
SOURCE_MISSING = "CONDOR_SOURCE_MISSING"
EXPR_UNPARSED = "CONDOR_EXPR_UNPARSED"
SUPPRESSION_NO_REASON = "CONDOR_SUPPRESSION_NO_REASON"
NO_ATTRIBUTION = "CONDOR_NO_TEST_ATTRIBUTION"
GIT_FAILED = "CONDOR_GIT_FAILED"
NO_TEST_CASES = "CONDOR_NO_TEST_CASES"
UNTESTED_FILE = "CONDOR_UNTESTED_FILE"
UNINSTANTIATED_TEMPLATE = "CONDOR_UNINSTANTIATED_TEMPLATE"
TEMPLATES_FALLBACK = "CONDOR_TEMPLATES_FALLBACK"
TEMPLATES_SLOW = "CONDOR_TEMPLATES_SLOW"
EXPR_TOO_MANY_CONDITIONS = "CONDOR_EXPR_TOO_MANY_CONDITIONS"
EXPR_UNSUPPORTED = "CONDOR_EXPR_UNSUPPORTED"


@dataclass
class Diagnostic:
    level: str  # "error" | "warning" | "info"
    code: str
    message: str
    hint: Optional[str] = None
    target: Optional[str] = None
    # [(code, location or None)]: listed one per line, code highlighted.
    items: Optional[list] = None

    def to_json(self) -> dict:
        out = {k: v for k, v in asdict(self).items() if v is not None}
        if self.items is not None:
            out["items"] = [{"code": c, "location": loc} if loc else {"code": c} for c, loc in self.items]
        return out


class Diagnostics(list):
    def error(self, code, message, hint=None, target=None):
        self.append(Diagnostic("error", code, message, hint, target))

    def warning(self, code, message, hint=None, target=None, items=None):
        self.append(Diagnostic("warning", code, message, hint, target, items))

    def info(self, code, message, hint=None, target=None):
        self.append(Diagnostic("info", code, message, hint, target))

    @property
    def has_errors(self) -> bool:
        return any(d.level == "error" for d in self)


class CondorError(Exception):
    """Fatal error: carries an exit code and optional diagnostic."""

    def __init__(self, message: str, exit_code: int = EXIT_USAGE,
                 code: str | None = None, hint: str | None = None):
        super().__init__(message)
        self.exit_code = exit_code
        self.code = code
        self.hint = hint
