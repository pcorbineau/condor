"""Backend-independent coverage model."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

# A test vector: one value per condition. None = not evaluated (short-circuit).
Vector = tuple  # tuple[Optional[bool], ...]


@dataclass
class Condition:
    index: int
    text: str
    line: int = 0
    col: int = 0

    @property
    def id(self) -> str:
        return f"C{self.index + 1}"


@dataclass
class Decision:
    file: str            # path relative to source dir (posix separators)
    abs_path: str
    line: int
    col: int
    end_line: int
    end_col: int
    conditions: list[Condition]
    text: str = ""
    # executed vector -> (result, set of test names)
    vectors: dict = field(default_factory=dict)
    # Backend-provided coverage per condition (GCC only gives this).
    backend_covered: Optional[list[bool]] = None
    # Whether we know which vectors ran (LLVM) or only flags (GCC).
    has_vectors: bool = True
    reached_tests: set = field(default_factory=set)
    executed: bool = False
    suppressed: Optional[str] = None

    @property
    def key(self):
        return (self.file, self.line, self.col, self.end_line, self.end_col)

    @property
    def id(self) -> str:
        return f"{self.file}:{self.line}:{self.col}"

    def add_vector(self, vec: Vector, result: bool, test: Optional[str]):
        res, tests = self.vectors.get(vec, (result, set()))
        if test:
            tests.add(test)
            self.reached_tests.add(test)
        self.vectors[vec] = (res, tests)
        self.executed = True


@dataclass
class PairRef:
    values: Vector
    result: Optional[bool]
    executed: bool
    tests: list[str]


@dataclass
class Gap:
    condition: Condition
    need: Optional[Vector]          # suggested vector to add (None: unknown)
    expect: Optional[bool]          # expected decision outcome for `need`
    pair_with: Optional[PairRef]
    note: str = ""


@dataclass
class Suggestion:
    values: Vector
    expect: Optional[bool]
    covers: list[str]


@dataclass
class DecisionResult:
    decision: Decision
    covered: list[bool]
    infeasible: dict            # condition index -> reason
    gaps: list[Gap]
    suggestions: list[Suggestion]
    expr_known: bool
    graph: Optional[tuple] = None   # (entry, {cond: (on_true, on_false)})

    @property
    def status(self) -> str:
        d = self.decision
        if d.suppressed is not None:
            return "suppressed"
        if not d.executed:
            return "not_reached"
        if self.missing == 0:
            return "covered"
        return "partial"

    @property
    def measurable(self) -> int:
        return len(self.covered) - len(self.infeasible)

    @property
    def covered_count(self) -> int:
        return sum(1 for i, c in enumerate(self.covered)
                   if c and i not in self.infeasible)

    @property
    def missing(self) -> int:
        return self.measurable - self.covered_count

    @property
    def min_tests(self) -> int:
        return len(self.covered) + 1


@dataclass
class Totals:
    decisions: int = 0
    decisions_covered: int = 0
    conditions: int = 0
    conditions_covered: int = 0
    conditions_infeasible: int = 0
    suppressed: int = 0
    # Files of instrumented targets whose code no test ran.
    files_untested: int = 0
    # Template functions no test instantiated (no code, no coverage data).
    templates_uninstantiated: int = 0

    @property
    def percent(self) -> float:
        if self.conditions == 0:
            return 100.0
        return 100.0 * self.conditions_covered / self.conditions

    def add(self, r: DecisionResult):
        if r.status == "suppressed":
            self.suppressed += 1
            return
        self.decisions += 1
        if r.status == "covered":
            self.decisions_covered += 1
        self.conditions += r.measurable
        self.conditions_covered += r.covered_count
        self.conditions_infeasible += len(r.infeasible)

    def to_json(self) -> dict:
        return {
            "decisions": self.decisions,
            "decisions_covered": self.decisions_covered,
            "conditions": self.conditions,
            "conditions_covered": self.conditions_covered,
            "conditions_infeasible": self.conditions_infeasible,
            "suppressed": self.suppressed,
            "files_untested": self.files_untested,
            "templates_uninstantiated": self.templates_uninstantiated,
            "percent": round(self.percent, 2),
        }


@dataclass
class FileResult:
    path: str
    abs_path: str
    results: list[DecisionResult]
    totals: Totals
    # No test ran any code of this file (e.g. a header nobody includes), so
    # its decisions are unknown.
    untested: bool = False
    # template_bodies.Body of template functions no test instantiated.
    uninstantiated: list = field(default_factory=list)


@dataclass
class Report:
    files: list[FileResult]
    totals: Totals
    threshold: float
    diagnostics: list
    compiler: dict
    backend: str
    source_dir: str
    # Discovered test cases: {test id: Case} (see condor.cases)
    test_cases: dict = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        if (self.totals.files_untested or self.totals.templates_uninstantiated) and self.threshold > 0:
            return False
        return self.totals.percent + 1e-9 >= self.threshold and not any(
            d.level == "error" for d in self.diagnostics)
